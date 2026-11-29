# Error handling and resilience

```mermaid
flowchart TD
    A[HTTP request] --> V{Pydantic valid?}
    V -- no --> F422[FastAPI validation response]
    V -- yes --> E[Runtime or direct agent execution]
    E --> X{Exception class}
    X -- ValueError/KeyError/RuntimeError in /tasks --> E400[HTTP 400 task_not_completed]
    X -- other in /tasks --> E500[HTTP 500 generic task failure]
    X -- agent missing --> E404[HTTP 404]
    X -- disabled --> E403[HTTP 403]
    X -- no factory/init failure --> E503[HTTP 503]
    X -- direct execution failure --> E500A[HTTP 500 generic agent failure]
    E --> S[Success JSON]
```

The application has local exception translation but no centralized handler or structured error taxonomy. `POST /tasks` maps capability/tool availability failures to 400 and all other failures to 500 (`app/routes/runtime.py:60-78`). The direct agent route maps lookup, disabled, missing factory/initialization, and execution failures to 404/403/503/500 (`app/routes/agent.py:20-63`).

There are no explicit retries. Search uses a one-request budget and cache, while LangChain uses `recursion_limit=6`; neither is a retry/rollback mechanism (`app/engine/runtime.py:37-54`, `app/routes/agent.py:44-59`). YAML and SQLite writes are independent, and agent execution can fail after metadata is persisted. File writes are not transactional. Git stage/commit are operating-system mutations with no compensating action.

Primary resilience concerns: external LLM/search availability, partial catalog persistence, shared mutable search state, and absence of request timeouts around model calls.
