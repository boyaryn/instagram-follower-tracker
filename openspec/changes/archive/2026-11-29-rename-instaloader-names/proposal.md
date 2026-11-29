# Proposal

## Why

igft stopped using the instaloader library in `impersonate-firefox-requests`, but its name is still in two setting names, their environment variables, the default session file name, the adapter module and class, and a value stored in the database. Each is a name the user sees or edits, and each says something false about how igft works.

## What Changes

- The settings `instaloader_session_path` and `instaloader_user_agent` become `session_path` and `user_agent` (environment variables `IGFT_SESSION_PATH` and `IGFT_USER_AGENT`). The old names are rejected like any unknown setting, and the error lists the valid ones.
- The default session file is `instagram.session` in the same directory, not `instaloader.session`. A session saved under the old name is not found until it is moved or re-imported.
- The backend value stored with scans and session checks becomes `web`. A new migration rewrites existing rows.
- Commands that talk to Instagram refuse to run, before any request, while the database has not been upgraded to the newest revision, and say to run `igft db upgrade`.
- The adapter module and class, and the test fixtures, lose the name too. This is internal.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `follower-records`: new requirement that Instagram commands stop on an out-of-date schema.

## Impact

- Code: `src/igft/config.py`, `src/igft/domain.py`, `src/igft/fetchers/` (module renamed), `src/igft/cli/`, a new migration `0002`, `src/igft/db/migrate.py`.
- Tests: renamed adapter tests and fixtures, new migration, config and CLI tests.
- Docs: `README.md`, `config.example.toml`.
- **Upgrade steps for an existing install** (design.md, Migration Plan): run `igft db upgrade`; move the session file; rename any of the two settings or their environment variables if set.
- Supersedes the decision in `impersonate-firefox-requests` and `reword-stale-instaloader-mentions` to keep these names.
