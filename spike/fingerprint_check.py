"""Throwaway spike: show what igft's HTTP layer looks like on the wire, without touching Instagram.

Sends igft's follower-page request (same session, same headers and order, dummy cookies) to public TLS/HTTP-2
echo services and prints the fingerprints they see. Then open the same URLs in Firefox and compare:

    uv run python spike/fingerprint_check.py
    # in Firefox: https://tls.browserleaks.com/json  and  https://tls.peet.ws/api/all

- tls.browserleaks.com: JA4 (TLS) and the Akamai HTTP/2 fingerprint. Compare these first.
- tls.peet.ws (may be down; skipped if so): also the request headers in the order sent.

No Instagram request is made, and the cookie values and token are dummies.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from igft.domain import FetchError  # noqa: E402
from igft.fetchers import web_adapter as adapter  # noqa: E402


def main() -> int:
    http = adapter.new_http_session()
    fetcher = adapter.WebFetcher.from_cookies(
        {"sessionid": "dummy", "csrftoken": "dummy", "ds_user_id": "1"}, http=http
    )
    headers = adapter.api_headers(
        fetcher._user_agent,
        csrftoken="dummy",
        www_claim="0",
        web_session_id=adapter.new_web_session_id(),
        referer="https://www.instagram.com/example/",
    )
    for name, value in list(http.cookies.items()):
        for domain in ("tls.browserleaks.com", "tls.peet.ws"):
            http.cookies.set(name, value, domain=domain, path="/")

    data = fetcher._get("https://tls.browserleaks.com/json", headers).json()
    print("tls.browserleaks.com")
    print(f"  JA4:        {data.get('ja4')}")
    print(f"  Akamai h2:  {data.get('akamai_text')}")
    print(f"  JA3 (n):    {data.get('ja3n_hash')}")

    try:
        http.timeout = 10
        data = fetcher._get("https://tls.peet.ws/api/all", headers).json()
    except FetchError as exc:
        print(f"\ntls.peet.ws unavailable ({exc}); header order not shown.")
    else:
        print("\ntls.peet.ws: request headers as sent over HTTP/2")
        for line in data["http2"]["sent_frames"][-1]["headers"]:
            print(f"  {line}")
    print(f"\nimpersonating: {adapter.IMPERSONATE}; user agent: {fetcher._user_agent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
