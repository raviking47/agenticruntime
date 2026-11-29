# External and operating-system integrations

| Integration | Use | Evidence | Failure behavior |
|---|---|---|---|
| Groq via `ChatGroq` | planner structured output, agent model, summary model | `app/agents/llm.py:3-20`, `app/engine/agent_creator.py:18-24`, `app/engine/runtime.py:97-104` | propagates to route-level 500 or task error mapping; no retry |
| LangChain | tool wrappers and agent construction/invocation | `app/templates/tool_template.py:4,29-35`, `app/templates/agent_template.py:4,17-33` | exceptions propagate; recursion limit 6 |
| DuckDuckGo HTTP API | public web search | `app/templates/builtin_tools.py:177-218` | `httpx` timeout 15s and `raise_for_status`; no retry |
| Local Git subprocess | status/log/diff/stage/commit tools | `app/templates/builtin_tools.py:82-164` | timeout 15s; nonzero return raises `RuntimeError` |
| Local filesystem | `files/` read/write and repository listing | `app/templates/builtin_tools.py:31-79` | path and type checks raise Python exceptions |

```mermaid
flowchart LR
    Agent[LangChain agent] --> Groq[Groq ChatGroq]
    Agent --> DDG[https://api.duckduckgo.com]
    Agent --> FS[files/ and repository filesystem]
    Agent --> Subprocess[git subprocess]
    Planner[AgentCreator] --> Groq
    Summary[research/file special path] --> Groq
```

No webhook receiver, background job, message broker, object storage, outbound retry policy, or deployment service was found. The configured `git.commit` tool can mutate the local repository when explicitly selected; `git.push`, reset, and remote deletion are not implemented as tools.
