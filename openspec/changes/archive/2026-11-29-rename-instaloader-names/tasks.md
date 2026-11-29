# Tasks

## 1. Rename (D1)

- [x] 1.1 Rename the settings, environment variables, default session file, backend value, adapter module and class, and test fixtures directory; verify `grep -rni instaloader src tests README.md config.example.toml openspec/specs openspec/config.yaml` lists only migration `0001` and the migration `0002` text and its tests.
- [x] 1.2 Add a config test that the two old setting names are rejected with the valid names listed, and that the new environment variables are read; verify `uv run pytest tests/test_config.py` passes.

## 2. Migration (D2)

- [x] 2.1 Add migration `0002` that rewrites `instaloader` to `web` in `scans` and `session_checks` and replaces their check constraints, with a downgrade; verify tests that old rows are rewritten and tags and marks survive, that the old value is then invalid, that the downgrade reverses it, and that the schema has no drift from the metadata (`uv run pytest tests/test_migrations.py`).

## 3. Refuse on an out-of-date schema (D3)

- [x] 3.1 Add `migrate.head_revision` and `migrate.is_current`, and the check in `instagram_command`; verify a CLI test that `target add`, `session check` and `scan` on a schema at `0001` exit 3 with the upgrade instruction and make no request, and that `is_current` is false until the last migration has run.

## 4. Docs and checks

- [x] 4.1 Update `README.md` and `config.example.toml`, and remove the note about historical names; verify `uv run pytest tests/test_example_config.py tests/test_readme_commands.py tests/test_readme_sql.py` passes.
- [x] 4.2 Run `openspec validate rename-instaloader-names --strict` and `uv run pytest`; verify both pass.
- [x] 4.3 On the Ubuntu host, follow the Migration Plan and run `igft session check` (not testable offline); verify it names the research account. Result (user, Ubuntu, 2026-11-29): the check went well.
