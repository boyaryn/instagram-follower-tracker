# Design

## Context

See proposal.md. The earlier changes kept the names to avoid a migration and a config break. The user has since asked to drop them, accepting the one-time upgrade steps below.

## Goals / Non-Goals

**Goals:**
- No code, setting, file name, stored value or test fixture says `instaloader`, except the migration that renames the stored value, the old-name check in a test, and the throwaway spike scripts that really use the library.
- An existing install gets from the old state to the new one with a short, safe list of steps, and fails loudly, not silently, if a step is missed.

**Non-Goals:**
- Reading the old setting names, environment variables or session file name as a fallback. A fallback would keep the old name in the code and hide the change; the steps below are short.
- Editing archived changes.

## Decisions

**D1. Names.** Settings `session_path` and `user_agent`; environment variables follow (`IGFT_SESSION_PATH`, `IGFT_USER_AGENT`); default session file `instagram.session`; backend value `web` (`Backend.WEB`); module `igft.fetchers.web_adapter`, class `WebFetcher`; fixtures under `tests/fixtures/web/`.

**D2. Migration 0002 rewrites the stored value.** `scans.backend` and `session_checks.backend` carry check constraints that allow only the old value. `0002` drops each constraint, updates the rows, and creates the constraint again with the new value. It touches nothing else, so tags and marks are safe, and it has a working downgrade that does the same in reverse (unlike `0001`, which guards the user's columns). It uses frozen copies of the allowed values, as `0001` does.

**D3. A missed `igft db upgrade` must not look like a bug.** Without the migration, the first scan would fail on the check constraint with a database error. `instagram_command` therefore compares the database revision with the packaged head (`migrate.is_current`) before taking the lock, and raises `CommandRefused` (exit code 3) with "run `igft db upgrade`". It runs before any request. The session import builds its fetcher first but still passes through `instagram_command`, so it is covered too.

**D4. A missed settings or session-file step is already loud.** An old setting name in the config file is rejected as unknown, and the error lists the valid names. A missing session file stops every command before any request with the existing "No saved Instagram session at <path>" message. The one quiet case is an old environment variable (`IGFT_INSTALOADER_*`): unknown environment variables are not inspected, so it is ignored. The upgrade steps tell the user to look for it; the effect is a default user agent or a missing session, never a wrong request.

## Risks / Trade-offs

- **[Old environment variable ignored]** See D4. Accepted: igft does not read other `IGFT_*` variables either.
- **[Session file under the old name]** Moving it makes no Instagram request. Re-importing works too but costs one request.
- **[Downgrade]** `0002` can be reversed, but the older code would then be needed to match; nothing in this repo targets it.

## Migration Plan

For an existing install, in this order:

1. Update the code and run `uv sync`.
2. `uv run igft db upgrade`. It applies `0002` and prints the new revision. No Instagram request.
3. Move the session file: `mv <data dir>/igft/sessions/instaloader.session <data dir>/igft/sessions/instagram.session` (on Ubuntu `~/.local/share/igft/sessions/`; with `XDG_DATA_HOME` set, under that). If `session_path` is set in the config file, rename that setting instead and leave the file where it is.
4. In the config file, rename `instaloader_session_path` to `session_path` and `instaloader_user_agent` to `user_agent` if either is set. Rename `IGFT_INSTALOADER_SESSION_PATH` and `IGFT_INSTALOADER_USER_AGENT` in the environment if set.
5. `uv run igft session check` (one request) to confirm.

## Open Questions

None.
