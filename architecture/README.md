# Dynamic Agent Engine Architecture

This directory is a source-grounded architecture reference for commit `845b72e2b3932f347b223670ab2d992a1955f093`. It describes the FastAPI application, dynamic agent workflow, persistence, file/Git tools, and external LLM/search integrations found in the repository.

## Reading order

1. [System overview](system-overview.md)
2. [Repository structure](repository-structure.md)
3. [API architecture](api-architecture.md)
4. [Data flow](data-flow.md)
5. [Code execution flow](code-execution-flow.md)
6. [Database architecture](database-architecture.md)
7. [External integrations](external-integrations.md)
8. [Error handling](error-handling.md)
9. [Security review](security-review.md)
10. [Improvement plan](improvement-plan.md)

## Evidence and limitations

- Verified facts are based on Python/YAML source and the committed tree. Line references point to the working-tree files inspected during analysis; the worktree is dirty in `app/capabilities.yaml` and `app/registry.yaml`.
- There are no tests, dependency manifest, container/orchestrator files, or deployment files in the repository. Runtime versions and production topology are therefore unresolved.
- `app/.env` was inspected only to confirm configuration shape; its credential value is intentionally not reproduced.
- The repository has no explicit authentication, authorization middleware, rate limiter, queue, background worker, graceful-shutdown hook, or transaction spanning multiple stores.

## Diagram index

The Markdown documents contain Mermaid diagrams for system topology, module dependencies, API flows, data lineage, execution sequences, the SQLite schema, external calls, and failure paths. An interactive architecture overview is also available at [dynamic-agent-engine-overview.html](dynamic-agent-engine-overview.html).
