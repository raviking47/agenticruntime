# Database architecture

The only database is a local SQLite file at `app/runtime.db`, initialized by `RuntimeStore`. It stores reconstruction metadata, not serialized Python functions or agent executables.

```mermaid
erDiagram
    RUNTIME_TOOLS {
        TEXT name PK
        TEXT description
        TEXT capabilities_json
        TEXT template
        TEXT function_key
        TEXT arguments_json
    }
    RUNTIME_AGENTS {
        TEXT name PK
        TEXT version
        TEXT description
        TEXT instructions
        TEXT capabilities_json
        TEXT template
        TEXT work_key
    }
```

There is no declared foreign key between the tables. `runtime_agents.capabilities` contains tool names by convention, but SQLite does not enforce that relationship. The schema is created with `CREATE TABLE IF NOT EXISTS` and upgraded only for a missing `work_key` column (`app/runtime_store.py:19-46`). Saves use per-operation connections and SQLite upserts (`app/runtime_store.py:48-86`). Reads deserialize JSON columns (`app/runtime_store.py:88-106`).

The YAML catalog is a separate metadata store rather than a database relation. `YamlRegistry._write()` rewrites the complete YAML file on every registration (`app/registry_store.py:35-56`). There is no transaction spanning YAML and SQLite, so partial persistence is possible if one write succeeds and the next fails.

No database-backed request data, user identity, sessions, cache table, queue, or audit log was found.
