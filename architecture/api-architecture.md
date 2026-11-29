# API architecture

## Cross-cutting behavior

FastAPI and Pydantic perform request parsing/validation. No custom middleware, authentication, authorization dependency, rate limiter, request ID, or global exception handler is registered in `app/main.py:41-132`. Errors are mapped locally by each route.

### Request processing contract

```text
TCP/ASGI request
  → FastAPI route matching
  → Pydantic body validation, when a body model exists
  → route handler
  → in-memory registries / engine orchestration
  → optional LLM, filesystem, Git, HTTP, YAML, or SQLite side effect
  → JSON serialization
  → HTTP response
```

There is no evidence of a reverse proxy, authentication gateway, transaction boundary, or background hand-off in this repository. All `/tasks` and `/agents/{agent_name}/run` work remains attached to the request coroutine.

## Endpoint inventory

| Method/path | Request | Success response | Main implementation |
|---|---|---|---|
| `GET /health` | none | `{"status":"ok"}` | `app/routes/runtime.py:28-30` |
| `GET /tools` | none | `{"tools": [...]}` | `app/routes/runtime.py:32-34` |
| `GET /agents` | none | agent metadata list | `app/routes/runtime.py:36-47` |
| `GET /registry` | none | YAML catalog snapshot | `app/routes/runtime.py:50-52` |
| `GET /capabilities` | none | capability YAML object | `app/routes/runtime.py:54-56` |
| `POST /tasks` | `TaskRequest.task`: string, 1–10,000 chars | runtime result `{agent,version,result}` | `app/routes/runtime.py:15-17,58-78` |
| `POST /agents/{agent_name}/run` | `AgentRequest.message`: non-empty string | `{agent,version,result}` | `app/routes/agent.py:13-65` |

## Task request lifecycle

```mermaid
sequenceDiagram
    participant Client
    participant FastAPI as POST /tasks
    participant Runtime as AgentRuntime.execute
    participant Workflow as WorkflowEngine.prepare
    participant Planner as AgentCreator.plan
    participant LLM as Groq ChatGroq
    participant Factory as TemplateCreateEngine
    participant Agent as LangChain agent
    participant Store as YAML/SQLite/files/external APIs
    Client->>FastAPI: POST task
    FastAPI->>FastAPI: Pydantic validate 1..10000 chars
    FastAPI->>Runtime: execute(task)
    Runtime->>Workflow: prepare(task)
    Workflow->>Planner: plan(task)
    Planner->>LLM: structured AgentSpec
    LLM-->>Planner: tools/work_key/instructions
    Workflow->>Factory: create missing tools + agent
    Factory->>Store: persist catalog/runtime metadata
    Factory-->>Runtime: AgentDefinition
    alt denied Git operation
        Runtime->>Store: git_change_summary()
        Runtime-->>FastAPI: safe read-only result
    else web search + file output
        Runtime->>Store: web_search → LLM summary → write_file
        Runtime-->>FastAPI: file/content result
    else normal agent
        Runtime->>Agent: ainvoke(messages, recursion_limit=6)
        Agent->>Store: registered tools / LLM
        Agent-->>Runtime: final message
        Runtime-->>FastAPI: agent/version/result
    end
    FastAPI-->>Client: JSON or mapped HTTP error
```

## Endpoint-specific flows

### `GET /health`

Purpose: liveness response. Trigger: HTTP GET. Path: FastAPI router → `health()` → literal object. Data: no input or persistence. Failure handling: no local failure path. Source: `app/routes/runtime.py:28-30`.

### `GET /tools`

Purpose: expose registered tool metadata. Path: router → `list_tools()` → `ToolRegistry.describe()`. Data: in-memory tools and capability lists. Source: `app/routes/runtime.py:32-34`, `app/tools/tool_registry.py:55-63`.

### `GET /agents`

Purpose: list in-memory agent definitions without factories. Path: router → `agent_registry.list()` → projection of name/version/description/capabilities. Source: `app/routes/runtime.py:36-47`, `app/registry.py:40-42`.

### `GET /registry`

Purpose: expose the YAML catalog. Path: router → `YamlRegistry.snapshot()` → `_read()` → `registry.yaml`. Source: `app/routes/runtime.py:50-52`, `app/registry_store.py:13-33,58-59`.

### `GET /capabilities`

Purpose: expose configured capability policy. Path: router → `CapabilityRegistry.describe()` → in-memory YAML data. Source: `app/routes/runtime.py:54-56`, `app/capability_registry.py:9-13,40-41`.

### `POST /tasks`

Purpose: plan/reuse/create an agent and execute a task. Trigger: valid `TaskRequest`. Path and branches are shown above. Failure handling: `ValueError`, `KeyError`, and `RuntimeError` become 400; all other exceptions become 500 (`app/routes/runtime.py:60-78`). No rollback is performed if metadata persistence succeeds before later execution fails.

### `POST /agents/{agent_name}/run`

Purpose: execute an already registered agent. Path: router → `AgentRegistry.get_agent()` → enabled/factory checks → factory → either `run()` or `ainvoke(... recursion_limit=6)` → final message. 404/403/503/500 mapping is in `app/routes/agent.py:20-63`; search budget is set/reset only around the `ainvoke` branch (`app/routes/agent.py:44-59`).

## Complete API data contract

| Endpoint | Data entering | Transformations | Data read | Data written | Data leaving |
|---|---|---|---|---|---|
| `GET /health` | none | none | none | none | literal status object |
| `GET /tools` | none | registry projection | in-memory `ToolRegistry` | none | tool names, descriptions, capabilities |
| `GET /agents` | none | definition projection | in-memory `AgentRegistry` | none | name, version, description, capabilities |
| `GET /registry` | none | YAML normalization to `{tools, agents}` | `app/registry.yaml` | none | catalog metadata |
| `GET /capabilities` | none | YAML loaded at startup | `app/capabilities.yaml` in memory | none | full configured policy |
| `POST /tasks` | `task` string | `str → AgentSpec → tools → AgentDefinition → result` | LLM, registries, templates, optional tools | YAML/SQLite; possibly files/Git | agent, version, result |
| `POST /agents/{name}/run` | path name + `message` | name lookup → factory → agent result | in-memory definition, optional tools/LLM | possibly files/Git through tools | agent, version, result |

## `/tasks` workflow as an ordered execution contract

1. `TaskRequest` rejects empty or overlong task text before `AgentRuntime` runs (`app/routes/runtime.py:15-17`).
2. `AgentCreator.plan()` sends the task, available tool descriptions, and capability policy to the structured-output Groq model (`app/engine/agent_creator.py:20-72`).
3. `WorkflowEngine.prepare()` checks requested tool templates. A denied capability fails before tool creation; a missing approved template is created and added to the tool registry (`app/engine/workflow.py:12-31`).
4. `TemplateCreateEngine.create_agent()` normalizes the work key, reuses/upgrades an existing role, or registers a new `AgentDefinition` with a process-local factory (`app/engine/template_create_engine.py:92-165`).
5. Registry writes update both `registry.yaml` and `runtime.db`; these writes are independent (`app/tools/tool_registry.py:20-38`, `app/registry.py:11-26`).
6. `AgentRuntime` selects one of three execution paths: denied Git read-only response, deterministic research/file flow, or normal LangChain `ainvoke()` (`app/engine/runtime.py:15-54`).
7. The final message/result is projected into `{agent, version, result}` and serialized by FastAPI (`app/engine/runtime.py:56-64`, `app/routes/runtime.py:58-61`).

### `/tasks` failure and consistency behavior

| Failure point | Observed result | Side-effect concern |
|---|---|---|
| body validation | FastAPI validation error | no application side effect |
| planner/tool policy | route maps `ValueError`, `KeyError`, `RuntimeError` to HTTP 400 | no rollback required unless an earlier template was already persisted |
| YAML/SQLite registration | exception propagates | the other store may already have changed |
| model/search/tool invocation | route maps generic exception to HTTP 500 | agent/catalog metadata may remain persisted; file/Git effects are not rolled back |
| final response serialization | framework-level failure | underlying tool side effects already happened |

### API architecture findings

- The API exposes internal operational metadata and capability policy directly; this is useful for debugging but should be protected or separated from public routes.
- `/tasks` combines planning, dynamic registration, persistence, and execution in one synchronous request lifecycle. A production version should define request timeouts, idempotency, audit events, and authorization boundaries.
- There are no explicit response models for success/error bodies, so the externally stable contract is weaker than the route code suggests.
