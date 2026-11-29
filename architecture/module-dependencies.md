# Module dependencies

The application has a mostly layered dependency direction: routes call engine/registry abstractions; engines call registries/templates; templates call external libraries and process/filesystem primitives. The notable violation is that `TemplateCreateEngine` imports `default_agent_registry` from `registry_instance` and silently falls back to it when no registry is passed (`app/engine/template_create_engine.py:10,22-29`).

```mermaid
graph LR
    Routes --> Runtime[AgentRuntime]
    Runtime --> Workflow[WorkflowEngine]
    Workflow --> Planner[AgentCreator]
    Workflow --> Factory[TemplateCreateEngine]
    Planner --> ToolRegistry
    Factory --> ToolRegistry
    Factory --> AgentRegistry
    ToolRegistry --> YamlRegistry
    AgentRegistry --> YamlRegistry
    ToolRegistry --> RuntimeStore
    AgentRegistry --> RuntimeStore
    Factory --> AgentTemplate
    Factory --> ToolTemplate
    AgentTemplate --> LangChain
    ToolTemplate --> LangChain
    Builtins[Built-in tools] --> Filesystem
    Builtins --> DuckDuckGo
    Builtins --> Git
```

There is no proven import cycle in the current files. The more practical risks are shared mutable state, file writes from request execution, and duplicated concerns between the direct-agent route and `AgentRuntime`.
