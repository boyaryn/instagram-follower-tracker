# Tasks

## 1. Record Firefox's requests

- [x] 1.1 Add `spike/har_headers.py`, which prints a HAR's Instagram requests with header order and redacted values; verify on a synthetic HAR that it prints no cookies, tokens, claims or usernames.
- [x] 1.2 The user records a HAR in Firefox 158 on the Ubuntu host and runs the script; verify its output is saved as "Observed in Firefox 158.0.1" in `spike/findings.md`.

## 2. Replace the HTTP layer (D1, D2, D3, D5, D6)

- [x] 2.1 Replace instaloader with curl_cffi in `pyproject.toml` and `uv.lock`, and remove the dev dependency `responses`; verify `uv sync` succeeds.
- [x] 2.2 Rewrite `src/igft/fetchers/instaloader_adapter.py` on a curl_cffi session with the HAR's header sets, header order, one `Cookie` header, claim and CSRF handling, and the pickled-dict session file; verify `uv run python spike/fingerprint_check.py` prints a Firefox-style JA4 and Akamai fingerprint and one `cookie:` line.
- [x] 2.3 Add `FakeHttpSession` and `FakeHttpResponse` to `tests/fakes.py`, and rewrite `tests/test_instaloader_adapter.py` and `tests/test_cli_session_import.py` on them, including the header sets and order, a rotated token, the claim, old session files and the classify cases; verify `uv run pytest` passes.
- [x] 2.4 Add the `accept_language` setting to `src/igft/config.py`, `config.example.toml` and `README.md`; verify `tests/test_example_config.py` passes.

## 3. Session check from the home page (D4)

- [x] 3.1 Replace the legacy session-check query with `GET /` and read the account name beside the `ds_user_id`; verify the adapter tests for a named account, a logged-out page, another account's id and two names.
- [x] 3.2 Run `uv run python spike/har_viewer_probe.py <har> --viewer <account>` on the HAR; verify it prints `igft's rule finds the account: YES and it is the --viewer account`. Result on the user's HAR (2026-11-29): YES, with the name in `xdt_viewer.user.username` just before `id`; a test uses that structure.

## 4. Docs and checks

- [x] 4.1 Update the README's presentation, user-agent and "If Instagram changes its site" paragraphs, and the findings; verify `uv run pytest tests/test_readme_commands.py tests/test_readme_sql.py` passes.
- [x] 4.2 Run `openspec validate impersonate-firefox-requests --strict`; verify it reports the change valid.
- [x] 4.3 Compare igft's TLS and HTTP/2 fingerprint with Firefox's at `tls.browserleaks.com/json`; verify the JA4, JA3 and Akamai values are the same as Firefox's, or note the differences in `spike/findings.md`. (The JA3 differed by two TLS groups until `SUPPORTED_GROUPS` was set; now all equal.)
- [x] 4.4 After the action block has lifted and Firefox opens a followers list, run `igft session check` once, then a scan with `IGFT_PAGE_CAP=5` (not testable offline); verify both succeed. Result (user, Ubuntu, 2026-11-29): `session check` named the account; `igft resume` with `IGFT_PAGE_CAP=5` fetched 5 pages with no block signal.
