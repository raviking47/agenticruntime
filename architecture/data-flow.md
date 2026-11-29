# Data flow architecture

## End-to-end task data flow

```mermaid
flowchart LR
    P[Client task string] --> V[Pydantic TaskRequest validation]
    V --> Plan[AgentCreator.plan]
    Plan --> Spec[AgentSpec: work_key, tools, requests]
    Spec --> Policy[CapabilityRegistry denied check]
    Policy --> ToolCheck[ToolRegistry.get_many]
    ToolCheck --> Create[Approved ToolTemplate.create]
    Create --> ToolMeta[ToolRegistry metadata]
    ToolMeta --> Y[(registry.yaml)]
    ToolMeta --> DB[(runtime.db)]
    Spec --> Agent[AgentDefinition + factory]
    Agent --> Y
    Agent --> DB
    Agent --> Exec[LangChain or special runtime path]
    Exec --> Files[files/ workspace]
    Exec --> Search[DuckDuckGo response]
    Exec --> Git[Git stdout/stderr]
    Exec --> LLM[LLM messages]
    Exec --> Out[JSON result]
```

## Data movement by lifecycle stage

| Stage | Input shape | Owner | Transformation | Destination / output |
|---|---|---|---|---|
| HTTP ingress | JSON `{task}` or `{message}` | FastAPI/Pydantic | length/non-empty validation | Python string in route coroutine |
| Planning | task string + tool descriptions + policy YAML | `AgentCreator` | structured LLM response | `AgentSpec` |
| Capability resolution | `AgentSpec.tool_names` and `tool_requests` | `WorkflowEngine` | deny check, template lookup, unknown-tool rejection | list of registered LangChain tools |
| Tool registration | tool object + capability/template metadata | `ToolRegistry` | name/capability indexing | process memory + YAML catalog + SQLite row |
| Agent registration | selected tools + role instructions | `TemplateCreateEngine` / `AgentRegistry` | reuse, upgrade, or create factory | `AgentDefinition` in memory + YAML/SQLite metadata |
| Execution | task/message + agent definition | `AgentRuntime` or direct route | special branch or LangChain message loop | final message/result |
| Tool side effect | filename/content, query, Git args | built-in tool functions | path/policy checks and external operation | `files/`, DuckDuckGo response/cache, or Git output |
| HTTP egress | result object | FastAPI | JSON serialization | client response |

## Authoritative state versus derived state

```mermaid
flowchart TB
    subgraph Process[Process memory]
        TR[ToolRegistry: executable tools]
        AR[AgentRegistry: factories/definitions]
        CR[CapabilityRegistry: loaded policy]
        Cache[Search cache + budget globals]
    end
    subgraph Durable[Local durable files]
        Y[registry.yaml: catalog projection]
        DB[(runtime.db: reconstruction metadata)]
        WS[files/: user/task file contents]
    end
    subgraph External[External/OS data]
        LLM[Groq model input/output]
        DDG[DuckDuckGo JSON]
        GIT[Git stdout/status and repository state]
    end
    TR -->|metadata| Y
    TR -->|template/function metadata| DB
    AR -->|agent metadata| Y
    AR -->|instructions/work key| DB
    DB -->|restore records| TR
    DB -->|restore records| AR
    CR -->|prompt/policy decisions| Process
    Cache -->|cached search result| Process
    Process -->|task/prompt| LLM
    Process -->|query| DDG
    Process -->|read/write/status/commit| GIT
    Process -->|read/write| WS
```

`runtime.db` is the durable reconstruction source for template-backed runtime objects, but executable factories are not stored there. `registry.yaml` is a catalog projection written independently. `files/` is the only observed durable store for task-created content. No request, user, session, or audit record is persisted.

## Transformations and ownership

- HTTP payloads are validated by Pydantic, then passed as plain strings (`app/routes/runtime.py:15-17,58-61`).
- The planner transforms task text plus tool descriptions and capability policy into `AgentSpec` (`app/engine/agent_creator.py:20-72`).
- Tool requests become `StructuredTool` objects from approved Python functions; no generated code is executed (`app/engine/template_create_engine.py:45-68`, `app/templates/tool_template.py:29-35`).
- Agent metadata is stored in memory, YAML, and SQLite; executable factories remain process-local and are reconstructed from templates (`app/registry.py:16-26`, `app/runtime_store.py:48-106`, `app/engine/template_create_engine.py:167-193`).
- File writes are constrained below `files/` by `_safe_path`; repository listing is constrained below the repository root (`app/templates/builtin_tools.py:31-79`).
- Search results are cached in a process-global dictionary and limited by a process-global budget token (`app/templates/builtin_tools.py:15-28,177-218`).

## Special research/file flow

```mermaid
sequenceDiagram
    participant T as Task
    participant R as AgentRuntime
    participant D as DuckDuckGo API
    participant M as Groq model
    participant F as write_file
    participant W as files/
    T->>R: task mentioning .txt/.md/.json output
    R->>D: web_search(query)
    D-->>R: JSON results
    R->>M: summarize exact result with source URLs
    M-->>R: content
    R->>F: write_file(filename, content)
    F->>W: UTF-8 write
    R-->>T: JSON encoded file/content
```

## Normal agent tool-loop movement

```mermaid
sequenceDiagram
    participant C as Client
    participant API as POST /tasks
    participant A as LangChain agent
    participant M as Groq model
    participant T as Registered tool
    participant S as Local/external store
    C->>API: task string
    API->>A: messages=[user task]
    loop up to recursion_limit=6
        A->>M: tool-selection/model message
        M-->>A: final response or tool call
        opt tool call
            A->>T: validated tool arguments
            T->>S: read/write/HTTP/Git operation
            S-->>T: tool output or exception
            T-->>A: tool result
        end
    end
    A-->>API: final message
    API-->>C: `{agent, version, result}`
```

The tool loop is inferred from `AgentTemplate.create()` constructing a LangChain agent and `AgentRuntime.execute()` invoking it with messages and a recursion limit (`app/templates/agent_template.py:17-33`, `app/engine/runtime.py:34-64`). The repository does not expose a custom event schema for intermediate tool calls.

## Error and sensitive-data paths

Errors are raised as Python exceptions and generally become generic HTTP 400/500 responses. LLM prompts include the complete task, tool descriptions, and capability YAML; search results are included in a second LLM prompt (`app/engine/runtime.py:97-104`). The API returns final agent content, which may contain task-derived or tool-derived data. Logging records agent names, message lengths, and exception details but not request bodies (`app/routes/agent.py:19-22,34-37,60-63`).

## Data integrity and leakage findings

- YAML and SQLite are updated in separate operations; there is no atomic commit across them.
- Agent capabilities are stored as a JSON list of tool names in SQLite, but no foreign key validates that every name still exists.
- The search cache is process-wide and unbounded; cached results can outlive the request and may be returned to later requests with the same normalized query.
- Search results and the full task are passed into LLM prompts. There is no redaction, tenant boundary, or prompt-injection filtering.
- File path containment is enforced with resolved paths, but file contents are not size-limited by application code.
