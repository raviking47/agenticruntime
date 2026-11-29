# Code execution flow

## Startup and initialization

```mermaid
sequenceDiagram
    participant Uvicorn
    participant Main as app.main import
    participant Store as RuntimeStore
    participant Reg as Tool/Agent registries
    participant Model as get_model
    participant Restore as TemplateCreateEngine
    Uvicorn->>Main: import app
    Main->>Main: load_dotenv + logging + FastAPI
    Main->>Model: get_model()
    Model-->>Main: cached ChatGroq
    Main->>Store: RuntimeStore() + CREATE TABLE IF NOT EXISTS
    Main->>Reg: register built-in tools
    Reg->>Store: save_tool + YAML catalog writes
    Main->>Restore: register templates
    Restore->>Store: restore_tools()
    Restore->>Store: restore_agents()
    Main->>Main: construct WorkflowEngine/AgentRuntime and include routers
```

Evidence: `app/main.py:34-132`, `app/agents/llm.py:7-20`, `app/runtime_store.py:9-46`.

## Critical task call chain

```mermaid
sequenceDiagram
    participant HTTP as execute_task
    participant RT as AgentRuntime.execute
    participant WF as WorkflowEngine.prepare
    participant Plan as AgentCreator.plan
    participant LLM as AgentCreator.planner
    participant TE as TemplateCreateEngine
    participant AR as AgentRegistry
    participant LA as AgentTemplate/create_agent
    HTTP->>RT: execute(task)
    RT->>WF: prepare(task)
    WF->>Plan: plan(requirement)
    Plan->>LLM: ainvoke(system + human)
    LLM-->>Plan: AgentSpec
    WF->>TE: create_tool(request) when needed
    WF->>TE: create_agent(spec, tools)
    TE->>AR: find/reuse or register definition
    TE-->>RT: definition
    RT->>LA: factory()
    LA-->>RT: runnable agent
    RT->>LA: ainvoke(messages, recursion_limit=6)
    LA-->>RT: messages
    RT-->>HTTP: agent/version/result
```

## Branches, async behavior, and cleanup

The planner and all agent/tool invocations are async. Normal execution sets a single search budget and restores it in `finally` (`app/engine/runtime.py:37-54`). The direct route does the same only for its `ainvoke` branch (`app/routes/agent.py:44-59`). LangChain recursion is capped at six. There is no application shutdown hook, explicit connection pool, job queue, retry loop, or rollback. SQLite connections are scoped by context managers and close after each operation (`app/runtime_store.py:14-17,51-66`).

The `web_search` cache is never invalidated, and concurrent requests share `_search_budget`; this can cause cross-request interference (`app/templates/builtin_tools.py:15-28,182-196`).
