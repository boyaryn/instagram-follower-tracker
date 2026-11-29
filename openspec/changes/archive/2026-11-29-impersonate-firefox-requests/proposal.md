# Proposal

## Why

After a few scans that fetched a few thousand followers, Instagram answered every request from the research account with `feedback_required` ("Try Again Later", `spam: true`), and for two weeks `session import` got the same answer. Throughout that time the same account opened follower lists in Firefox without trouble, so what Instagram objected to was igft's client, not the account. igft's requests differed from Firefox's in several ways: the session check was a legacy query the web app never sends, with `authority` and `scheme` headers no browser sends; the connection was a Python client's, not Firefox's; and the follower requests lacked headers the web app sends (`X-ASBD-ID`, `X-IG-WWW-Claim`, `X-Web-Session-ID`) while using a `Referer` Firefox does not.

## What Changes

- Every Instagram request goes out the way Firefox sends it: a Firefox TLS and HTTP/2 connection, and for each kind of request the headers, and header order, that Firefox sent for it in a recorded HAR.
- `session check` and `session import` load the home page, as Firefox does on opening instagram.com, and read the account's name from it, instead of sending a legacy query.
- The web app's per-session headers are kept consistent within a run: the claim Instagram hands out is sent back, and the CSRF token follows the cookie when Instagram rotates it. Cookies Instagram updates are saved with the session.
- A new `accept_language` setting lets the user match their Firefox's `Accept-Language`.
- The scraping library instaloader is no longer used. Saved sessions keep working.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `instagram-access`: new requirement that requests are presented as Firefox's, and the session check requirement names the request it makes.

## Impact

- Code: the adapter in `src/igft/fetchers/instaloader_adapter.py` (new HTTP layer, headers, session check, saved cookies), `src/igft/config.py` (`accept_language`).
- Tests: the adapter and session-import tests run on a fake HTTP session instead of the `responses` library, with new checks of header sets and order.
- Dependencies: curl_cffi added; instaloader and (dev) responses removed.
- Docs: `README.md`, `config.example.toml`, `spike/findings.md`; new spike scripts `har_headers.py`, `har_viewer_probe.py`, `fingerprint_check.py`.
- No database change. Existing session files load unchanged. The `instaloader` backend value and setting names stay for now; `rename-instaloader-names` renames them.
- Risks, each covered in design.md: where the account name sits in the home page is not yet confirmed; curl_cffi has no Firefox 158 profile; this lowers the risk of being recognised but does not remove it.
