# Design

## Context

The adapter in `src/igft/fetchers/instaloader_adapter.py` sent its three requests through instaloader's `requests` session. See proposal.md for the incident, and `spike/findings.md` ("Observed in Firefox 158.0.1") for the recorded requests this change copies. The earlier design is D4 of `2026-10-04-add-follower-tracker-cli`; this change replaces its HTTP layer, header sets and session check, and leaves the rest (one call is one request, no redirects followed, no retries, no hidden waits, `classify()`) as it was.

## Goals / Non-Goals

**Goals:**
- Requests that match Firefox's at the TLS, HTTP/2 and header levels.
- No change to request safety, the database, the CLI or the saved session's format.

**Non-Goals:**
- Making igft undetectable: Instagram also judges behaviour (rhythm, volume, missing page assets). Pacing, caps and cooldowns stay as they are.
- Volume budgets across runs, and limits on probing with session commands, which the user postponed.
- Renaming the adapter module, the `instaloader` backend value or the `instaloader_*` settings; they are stored or configured, and renaming them needs a migration. (Done later by `rename-instaloader-names`.)

## Decisions

**D1. curl_cffi with a Firefox impersonation profile, headers set explicitly.** The session is `curl_cffi.requests.Session(impersonate="firefox155", default_headers=False, retry=0, allow_redirects=False)`. curl_cffi 0.17 has Firefox profiles up to 155, not Firefox 158, so the TLS and HTTP/2 fingerprint is that of an older Firefox than the user agent claims. Against the user's Firefox 158 the profile differed only by two extra TLS groups (ffdhe2048 and ffdhe3072); `SUPPORTED_GROUPS` removes them, and then JA3, JA4 and the HTTP/2 fingerprint equal Firefox 158's (`spike/findings.md`). A later Firefox may differ again. The pinned range is `>=0.17.0,<0.18`. Alternatives: staying on `requests` (its TLS fingerprint is Python's); driving the real Firefox (heavy, detectable by page scripts, hard to test).

**D2. Header sets copied from the HAR, in Firefox's order.** `page_headers()` and `api_headers()` return dicts in the order Firefox sent them, with `Cookie` as a placeholder at its position. `_get` passes the other headers, an `extra_fp={"header_order": ..., "split_cookies": False}` that fixes the order including where curl puts the cookies, and `accept_encoding` set to Firefox's (`gzip, deflate, br, zstd`). `Host`, `Connection` and `Alt-Used` are not sent (HTTP/1.1 and HTTP/3 headers; the HTTP/2 `:authority` stands in). `TE: trailers` is sent on every request: the HAR lacks it on 9 of 83 requests with no pattern, but an echo server saw it on all 48 `fetch()` calls Firefox made (`spike/findings.md`), so the gaps are in the HAR's recording. The `Referer` of a followers request is `https://www.instagram.com/<username>/`; the HAR showed the profile without a `/followers/` suffix.

**D3. Per-session values.** `X-IG-WWW-Claim` starts at `0` and is replaced by any `x-ig-set-www-claim` response header; `X-Web-Session-ID` is a random 3x6 character string made once per run (the HAR showed 20 characters; how the web app derives it is not known); `X-CSRFToken` is read from the cookie jar on each request, since Instagram may rotate it; `X-ASBD-ID` is a constant from the HAR. Cookies Instagram sets (`rur`, a rotated `csrftoken`) land in the jar, and `session_bytes()` writes the jar, so `session import` saves the session as it stands after its check.

**D4. The session check loads the home page.** The home page `GET /` is the only page-load request in the HAR whose response names the logged-in account; the other candidates are `POST /api/graphql` calls with page tokens (`fb_dtsg`, `lsd`, `__dyn`, ...) that must not be copied. The username is the one `username` value in the HTML that sits next to the account's id (the `ds_user_id` cookie), in either key order. A page that does not give exactly one name is a `FetchError`, not a block signal: a logged-out page and a changed page layout look the same, and a wrong guess at a block would set a 24 h cooldown. The login redirect, challenge and action-block responses are classified as before. The regular expression is a guess until `spike/har_viewer_probe.py` has been run on the user's HAR (see Open Questions).

**D5. The session file keeps its format.** It is a pickled dict of cookie names to values, as instaloader wrote it; `from_settings` accepts only a dict of strings and reports anything else as a missing session. Existing files load unchanged.

**D6. The HTTP layer is injectable.** `InstaloaderFetcher(cookies, user_agent, accept_language=, http=)` takes the session, so tests use `FakeHttpSession` (`tests/fakes.py`) and check the exact headers, order and parameters of each call. `classify()`, `describe()` and `_json()` read a small `HttpResponse` protocol, so they work on curl_cffi's responses and on test doubles.

## Risks / Trade-offs

- **[The account name's place in the home page is unconfirmed]** If the rule finds no name, `session check` and `session import` fail with "the home page names no logged-in account" and the request is recorded as a failed check. Mitigation: `spike/har_viewer_probe.py` tests the rule offline against the user's HAR before any live request, and prints the structure around the name if it does not match.
- **[Imitation is partial]** curl_cffi's newest Firefox profile is 155, `X-ASBD-ID` and the header sets may go stale with web app releases, and the HAR was one browsing session. Mitigation: the README tells the user how to compare igft's requests with Firefox's again, with `spike/har_headers.py`; `spike/fingerprint_check.py` shows igft's JA4 and HTTP/2 fingerprint for comparison with Firefox's.
- **[Behaviour is still visible]** An even request rhythm, no page assets, and no other browsing remain. This change lowers the risk of being recognised as a script; it does not remove it.
- **[`X-Web-Session-ID` is invented]** Its real derivation is not known. It is stable within a run and random between runs.

## Migration Plan

`uv sync`. No database migration and no new session import: the saved session file loads as it is. While a cooldown from the earlier block is active, `session import` and `session check` still run (they are never refused), but each failed attempt records a new cooldown, so wait until Firefox opens a followers list and run `igft session check` once.

## Open Questions

- Does `GET /` give the account name where igft's rule expects it? To be answered by `spike/har_viewer_probe.py` on the user's HAR, and then by one live `session check`.
- Is the action block lifted for the changed client? Only a live run can show it.
