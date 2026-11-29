# System overview

## Conclusion

The system is a single-process FastAPI service that dynamically plans and executes LangChain agents. Startup creates in-memory registries, persists catalog/runtime metadata to YAML and SQLite, and restores template-backed agents. The main business path is `POST /tasks`; the direct agent path is `POST /agents/{agent_name}/run`.

```mermaid
flowchart LR
    C[Client] --> API[FastAPI app]
    API --> R[Runtime routes]
    R --> RT[AgentRuntime]
    RT --> WF[WorkflowEngine]
    WF --> AC[AgentCreator]
    AC --> G[Groq ChatGroq]
    WF --> TE[TemplateCreateEngine]
    TE --> TR[ToolRegistry]
    TE --> AR[AgentRegistry]
    TR --> Y[YAML registry.yaml]
    AR --> Y
    TR --> S[(SQLite runtime.db)]
    AR --> S
    RT --> LA[LangChain agent]
    LA --> F[File tools under files/]
    LA --> G
    LA --> W[DuckDuckGo HTTP API]
    LA --> Git[Local Git subprocess]
```

## Major boundaries

| Boundary | Responsibility | Evidence |
|---|---|---|
| HTTP | Routes, Pydantic input validation, HTTP error mapping | `app/routes/runtime.py:15-78`, `app/routes/agent.py:13-65` |
| Composition root | Reads `.env`, creates shared model/registries/engines, includes routers | `app/main.py:34-132` |
| Planning | Converts task text into `AgentSpec` using structured LLM output | `app/engine/agent_creator.py:18-72` |
| Capability/tool boundary | Exposes only registered tools and rejects unknown names | `app/tools/tool_registry.py:13-66`, `app/engine/workflow.py:12-31` |
| Dynamic construction | Creates/restores approved template-backed tools and agents | `app/engine/template_create_engine.py:17-193` |
| Execution | Runs normal LangChain agents and two explicit special paths | `app/engine/runtime.py:11-115` |
| Persistence | YAML catalog plus SQLite reconstruction manifest | `app/registry_store.py:9-59`, `app/runtime_store.py:9-106` |

## Architectural assessment

The design has a clear composition root and explicit tool registry, but it is not a multi-service architecture. The strongest coupling is between routes and global state (`agent_registry` in `app/routes/agent.py:6`), `TemplateCreateEngine` and the default global registry (`app/engine/template_create_engine.py:10,27`), and both execution paths and global search state (`app/templates/builtin_tools.py:15-28`).

No circular import was proven by the static import graph, although the global registry import from the template engine is a dependency inversion violation. `register_agents()` is currently a no-op (`app/agents/register.py:3-5`); `BaseAgent` is an extension interface with no production subclass (`app/agents/base.py:6-17`).
