# Improvement plan

## Highest value

1. Add authentication and authorization dependencies to every non-health route; make Git mutation permissions explicit and independent of task-text heuristics.
2. Replace module globals (`_search_cache`, `_search_budget`) with request-scoped state and a bounded, thread-safe cache. Add timeouts/cancellation around LLM calls.
3. Introduce a single persistence abstraction or transaction/outbox strategy so YAML catalog and SQLite runtime metadata cannot diverge. Prefer SQLite as the source of truth and derive/read-only catalog views.
4. Remove the `default_agent_registry` fallback from `TemplateCreateEngine`; require injected dependencies and make route/global state injectable for tests.

## Reliability and maintainability

5. Add tests for every route, planner validation, missing-template behavior, restore mismatch, path traversal, denied Git tasks, special research/file flow, and persistence failure.
6. Add a dependency manifest and pinned runtime versions; add CI with lint/type checking and tests.
7. Add structured error types, a global exception handler, correlation IDs, and safe operational logging.
8. Add graceful shutdown/resource lifecycle handling and define concurrency behavior for registry/catalog writes.
9. Split built-in tools by capability (filesystem, Git, search) and expose a typed policy service rather than a large mixed module.

## Product/API evolution

10. Document OpenAPI response schemas explicitly, paginate or protect catalog endpoints, and version the API.
11. Add audit records for agent creation, tool selection, file writes, and Git mutations.
12. Decide whether `BaseAgent` is a supported extension API; otherwise remove or test it. Remove dead helpers only after confirming external consumers.

## Unresolved questions

- Which ASGI server and deployment topology run this app? No deployment configuration is present.
- Is `registry.yaml` intended to be user-editable durable state or only a catalog projection?
- Are dynamic agents expected to survive process restarts across code/template changes? Restore currently fails on function-key mismatch but has no migration policy.
- What identities/tenants are allowed to read or write workspace files and commit Git changes?
