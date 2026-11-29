# Repository structure and module responsibilities

```text
.
├── README.md
├── app/
│   ├── main.py                     # composition root and FastAPI app
│   ├── routes/agent.py             # direct registered-agent execution route
│   ├── routes/runtime.py           # health, catalog, capability, task routes
│   ├── agents/                     # agent model, LLM factory, extension hook
│   ├── engine/                     # planning, workflow, construction, execution
│   ├── templates/                   # approved tool/agent blueprints and functions
│   ├── tools/tool_registry.py      # in-memory tool registry and metadata persistence
│   ├── registry.py                  # in-memory agent registry
│   ├── registry_instance.py         # process-global registry/catalog/store objects
│   ├── registry_store.py            # YAML catalog adapter
│   ├── runtime_store.py             # SQLite runtime manifest adapter
│   ├── capability_registry.py      # YAML capability policy reader
│   ├── registry.yaml                # tool/agent catalog
│   ├── capabilities.yaml            # capability policy
│   ├── runtime.db                   # SQLite runtime state (ignored)
│   └── .env                         # local LLM configuration (ignored)
├── files/                           # workspace for file tools (ignored)
└── .venv/                           # local environment (ignored)
```

## Dependency graph

```mermaid
graph TD
    main[app.main] --> routes[routes]
    main --> engines[engine]
    main --> registries[registry + tool_registry]
    main --> templates[templates]
    routes --> registries
    routes --> builtin[templates.builtin_tools]
    engine_runtime[engine.runtime] --> workflow[engine.workflow]
    workflow --> creator[engine.agent_creator]
    workflow --> creator_engine[engine.template_create_engine]
    creator_engine --> agent_model[agents.models]
    creator_engine --> templates
    creator_engine --> registries
    registries --> yaml[registry_store]
    registries --> sqlite[runtime_store]
    creator --> schemas[engine.schemas]
    creator --> tool_registry[tools.tool_registry]
    llm[agents.llm] --> groq[langchain_groq]
    templates --> langchain[LangChain]
```

## Implemented versus unused/incomplete

- Implemented: all declared HTTP routes, dynamic tool/agent planning, template creation/restoration, YAML/SQLite persistence, file operations, local Git tools, DuckDuckGo search, and direct agent execution.
- Present but currently unused in the normal path: `BaseAgent.run`, `register_agents()` implementation hook, `RuntimeStore.execution_manifest()`, `AgentRegistry.find_work_agent()`, `CapabilityRegistry.allowed_capabilities()`, and `AgentRegistry.get` alias.
- Configuration mismatch: `capabilities.yaml` lists `git.push` as allowed, but no `git_push` tool or implementation is registered; the planner explicitly denies push in its prompt (`app/engine/agent_creator.py:47-50`).
- No tests or package/deployment manifest were found.
