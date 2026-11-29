"""Throwaway spike: check offline that igft can read the logged-in account's name from Instagram's home page.

`igft session check` and `session import` load `GET /` and read the account's username from the HTML, next to
the account's numeric id (the `ds_user_id` cookie). That page's structure was never seen, so this checks the
rule against the home page saved in your HAR. It makes no requests.

    uv run python spike/har_viewer_probe.py spike/output/<file>.har --viewer <research_account_username>

It prints whether igft's rule finds the account (yes/no, never the name or id), and, for each place the
username appears in the HTML, the names of the JSON keys around it, with every value replaced by its shape.
Paste the output back. Delete the HAR afterwards: it holds the session cookies.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from igft.fetchers.web_adapter import _viewer_username  # noqa: E402

CONTEXT = 160


def body_text(content: dict) -> str | None:
    text = content.get("text")
    if text is None:
        return None
    if content.get("encoding") == "base64":
        import base64

        return base64.b64decode(text).decode("utf-8", errors="replace")
    return text


def shape_of(snippet: str, secrets: list[str]) -> str:
    """The snippet with each secret and every quoted value or number replaced by its shape; key names stay."""
    for secret in secrets:
        snippet = re.sub(re.escape(secret), "<VIEWER>", snippet, flags=re.IGNORECASE)
    snippet = re.sub(r'(?<=:)"((?:[^"\\]|\\.)*)"', lambda m: f'"<{len(m.group(1))} chars>"' if m.group(1) != "<VIEWER>" else '"<VIEWER>"', snippet)
    snippet = re.sub(r"(?<=:)\d+", "<digits>", snippet)
    return snippet


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("har", type=Path)
    parser.add_argument("--viewer", required=True, help="the research account's username (never printed)")
    args = parser.parse_args()
    viewer = args.viewer.lower().lstrip("@")

    entries = json.loads(args.har.read_text(encoding="utf-8"))["log"]["entries"]
    homes = [
        e
        for e in entries
        if urlsplit(e["request"]["url"]).hostname == "www.instagram.com"
        and urlsplit(e["request"]["url"]).path == "/"
        and e["request"]["method"] == "GET"
    ]
    if not homes:
        sys.exit("No GET https://www.instagram.com/ in this HAR.")
    home = homes[0]
    html = body_text(home["response"].get("content", {}))
    if html is None:
        sys.exit("The HAR has no response body for the home page; set devtools.netmonitor.har.includeResponseBodies "
                 "to true in about:config and save the HAR again.")

    cookie_header = next((h["value"] for h in home["request"]["headers"] if h["name"].lower() == "cookie"), "")
    cookies = dict(part.strip().split("=", 1) for part in cookie_header.split(";") if "=" in part)
    viewer_id = cookies.get("ds_user_id", "")
    print(f"home page: {len(html)} characters, ds_user_id cookie present: {bool(viewer_id)}")

    found = _viewer_username(html, viewer_id)
    print(f"igft's rule finds the account: {'YES' if found else 'NO'}"
          f"{' and it is the --viewer account' if found and found.lower() == viewer else ''}"
          f"{' BUT IT IS A DIFFERENT NAME' if found and found.lower() != viewer else ''}")

    spots = [m.start() for m in re.finditer(re.escape(f'"{viewer}"'), html, flags=re.IGNORECASE)]
    print(f"the username appears {len(spots)} time(s) in the HTML")
    secrets = [viewer, viewer_id] if viewer_id else [viewer]
    for n, pos in enumerate(spots[:6], 1):
        around = html[max(0, pos - CONTEXT): pos + len(viewer) + 2 + CONTEXT]
        print(f"\n--- occurrence {n}\n{shape_of(around, secrets)}")
    if len(spots) > 6:
        print(f"\n({len(spots) - 6} more left out)")
    print(f"\nDelete {args.har} when done: it contains your session cookies.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
