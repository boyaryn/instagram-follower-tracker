# Proposal

## Why

`impersonate-firefox-requests` removed the instaloader library, but the README, several docstrings, the project context in `openspec/config.yaml` and the spike instructions still describe igft as built on it. Two of the leftovers are more than wording: the test that checks offline commands never load the fetcher libraries still names instaloader, so it can no longer fail if `curl_cffi` is loaded by mistake; and the old spike scripts fail with plain `uv run` because they relied on instaloader to bring in `requests`.

## What Changes

- User-facing text and code comments say what igft now uses (a Firefox-impersonating web client) instead of instaloader. Where "instaloader" is still a name the user sees or configures (the `instaloader_session_path` and `instaloader_user_agent` settings, the `instaloader.session` file name, the `instaloader` backend value), it stays, and the README says why.
- The offline-commands test guards `curl_cffi` instead of `instaloader`.
- The spike instructions say to run the old instaloader-based scripts with `uv run --with instaloader==4.15.3`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No behaviour changes.

## Impact

- Docs and comments: `README.md`, `openspec/config.yaml`, docstrings in `src/igft/sessionfile.py`, `src/igft/fetchers/__init__.py`, `src/igft/cli/fetcher.py`, `tests/conftest.py`, the three instaloader-based spike scripts and `spike/findings.md` ("How to run" only; the measured history is left as it was).
- Tests: `tests/test_cli_offline.py`.
- No code behaviour, database, configuration or dependency changes. Archived changes keep their original wording.
