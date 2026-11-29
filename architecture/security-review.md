# Security review

## Verified controls

- Tool selection is limited to registered names; unknown names raise `KeyError` (`app/tools/tool_registry.py:40-53`).
- Missing tools must come from registered approved templates (`app/engine/template_create_engine.py:45-68`).
- File reads/writes are constrained below `files/`; repository listing and Git paths are constrained below the repository root (`app/templates/builtin_tools.py:31-79,143-156`).
- The agent prompt forbids arbitrary shell commands and remote Git operations (`app/templates/agent_template.py:21-31`).
- LLM output is structured as `AgentSpec`, and the tool registry revalidates selected names (`app/engine/agent_creator.py:18-24`, `app/engine/workflow.py:27-31`).

## Gaps and leakage risks

- No authentication or authorization protects task execution, catalog, capability, or agent routes.
- `git_stage` and `git_commit` are local state-changing operations exposed through the same dynamic agent mechanism (`app/templates/builtin_tools.py:142-164`). The capability policy is prompt/heuristic-driven, not a hard authorization layer for every tool invocation.
- `CapabilityRegistry.denied_operation_requested()` uses substring heuristics over task text (`app/capability_registry.py:32-37`); it is not a reliable policy parser.
- `GET /capabilities` exposes the full policy object, and `GET /registry` exposes catalog metadata. Agent results and research summaries may contain user/task or external content.
- LLM prompts contain the task and search results. No redaction, tenant isolation, content filtering, or prompt-injection defense is implemented.
- `app/.env` is ignored by Git, but local secret handling/rotation is outside the application. Documentation must never print its values.
- No request size/rate limit beyond the 10,000-character task field; no outbound domain allowlist beyond the hard-coded DuckDuckGo URL.

## Priority

The most urgent control is route authentication plus server-side authorization for state-changing tools. Next are isolated per-request execution state, secret-safe logging, and explicit tool policy enforcement independent of the LLM prompt.
