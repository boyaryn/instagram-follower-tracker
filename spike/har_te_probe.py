"""Throwaway spike: find out when Firefox sends `TE: trailers` and when it leaves it out, from a HAR file.

Makes no requests. Use the HAR you already recorded (the same one as for har_headers.py), or a new one made the
same way (see har_headers.py): home page, a profile, its followers popup scrolled two pages.

    uv run python spike/har_te_probe.py spike/output/<file>.har

For every request it records whether `TE` was present, and what else was true of that request: the HTTP version,
the method, the request kind (Sec-Fetch-Dest and -Mode), whether Firefox had to open a new connection for it
(from the HAR's connect and TLS timings), and its place in the order. It then prints how `TE` splits along each of
those. Paths are shown without usernames or ids; no cookies, tokens or header values are printed.
Delete the HAR afterwards: it holds the session cookies.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from har_headers import HOST, norm_path  # noqa: E402


def header(entry: dict, name: str) -> str | None:
    for h in entry["request"]["headers"]:
        if h["name"].lower() == name:
            return h["value"]
    return None


def new_connection(entry: dict) -> str:
    """'new' when the HAR shows a TCP/TLS handshake for this request, 'reused' when it shows none, '?' if unknown."""
    timings = entry.get("timings") or {}
    connect, ssl = timings.get("connect"), timings.get("ssl")
    if connect is None and ssl is None:
        return "?"
    return "new" if (connect or 0) > 0 or (ssl or 0) > 0 else "reused"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("har", type=Path)
    args = parser.parse_args()

    log = json.loads(args.har.read_text(encoding="utf-8"))["log"]
    entries = sorted(log["entries"], key=lambda e: e["startedDateTime"])
    ours = [e for e in entries if urlsplit(e["request"]["url"]).hostname == HOST]
    if not ours:
        sys.exit(f"No requests to {HOST} in this HAR.")
    browser = log.get("browser") or log.get("creator") or {}
    first = datetime.fromisoformat(ours[0]["startedDateTime"].replace("Z", "+00:00"))

    rows = []
    for i, e in enumerate(ours, 1):
        request = e["request"]
        url = urlsplit(request["url"])
        started = datetime.fromisoformat(e["startedDateTime"].replace("Z", "+00:00"))
        rows.append(
            {
                "n": i,
                "t": (started - first).total_seconds(),
                "http": request.get("httpVersion", "?"),
                "method": request["method"],
                "dest": header(e, "sec-fetch-dest") or "-",
                "mode": header(e, "sec-fetch-mode") or "-",
                "site": header(e, "sec-fetch-site") or "-",
                "conn": new_connection(e),
                "te": header(e, "te") is not None,
                "priority": header(e, "priority") or "-",
                "path": norm_path(url.path),
            }
        )

    print(f"HAR from {browser.get('name', '?')} {browser.get('version', '?')}: {len(rows)} requests to {HOST}\n")
    with_te = sum(r["te"] for r in rows)
    print(f"TE present on {with_te} of {len(rows)} requests; absent on {len(rows) - with_te}.\n")

    print("How TE splits (present / absent):")
    for label, key in (
        ("HTTP version", "http"),
        ("method", "method"),
        ("Sec-Fetch-Dest", "dest"),
        ("Sec-Fetch-Mode", "mode"),
        ("Sec-Fetch-Site", "site"),
        ("connection", "conn"),
        ("Priority", "priority"),
    ):
        groups: dict[str, Counter] = defaultdict(Counter)
        for r in rows:
            groups[r[key]]["present" if r["te"] else "absent"] += 1
        parts = ", ".join(f"{value}: {c['present']}/{c['absent']}" for value, c in sorted(groups.items()))
        print(f"  {label:<15} {parts}")
    print()

    print("Requests without TE, with the request before and after each:")
    shown: set[int] = set()
    for i, r in enumerate(rows):
        if not r["te"]:
            shown.update(j for j in (i - 1, i, i + 1) if 0 <= j < len(rows))
    print(f"  {'#':>3} {'t(s)':>6} {'TE':<3} {'http':<7} {'method':<5} {'dest':<9} {'mode':<11} {'conn':<6} path")
    previous = None
    for i in sorted(shown):
        if previous is not None and i != previous + 1:
            print("  ...")
        r = rows[i]
        print(
            f"  {r['n']:>3} {r['t']:>6.1f} {'yes' if r['te'] else 'NO':<3} {r['http']:<7} {r['method']:<5} "
            f"{r['dest']:<9} {r['mode']:<11} {r['conn']:<6} {r['path']}"
        )
        previous = i
    print(f"\nDelete {args.har} when done: it contains your session cookies.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
