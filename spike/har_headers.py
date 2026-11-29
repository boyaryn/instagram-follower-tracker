"""Throwaway spike: print the exact requests and headers Firefox sends to Instagram, from a HAR file.

Makes no requests. igft's requests are to copy these: header order, header values, HTTP version and the request
the web app uses to learn who is logged in (the candidate for `session check`).

Record the HAR in Firefox on the Ubuntu host, logged in as the research account:

1. In `about:config`, check that `devtools.netmonitor.har.includeResponseBodies` is true.
2. Open a new tab, press F12 and select the Network panel. In its settings (gear icon) tick "Persist Logs";
   leave "Disable Cache" unticked, so the requests are the ones a normal visit sends.
3. Load https://www.instagram.com/, wait until the feed has loaded.
4. Open a small target's profile, then its followers popup, and scroll the popup two pages, slowly.
5. Right-click any request in the Network panel, "Save All As HAR", save to spike/output/.

Then, with the research account's username (used only to find and hide it; it is never printed):

    uv run python spike/har_headers.py spike/output/<file>.har --viewer <research_account_username>

Paste the output back. It prints no cookies, tokens, claims, device ids, user ids or usernames: header values
are shown only for a fixed list of harmless headers, every other value is replaced by its length and shape.
Delete the HAR afterwards: it holds the session cookies.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

HOST = "www.instagram.com"
FOLLOWERS_PATH = re.compile(r"^/api/v1/friendships/\d+/followers/$")

# Header values printed as they are. Everything else is redacted to its shape.
SHOWN_HEADERS = {
    "host", "user-agent", "accept", "accept-language", "accept-encoding", "connection", "upgrade-insecure-requests",
    "sec-fetch-dest", "sec-fetch-mode", "sec-fetch-site", "sec-fetch-user", "sec-gpc", "dnt", "priority", "te",
    "pragma", "cache-control", "alt-used", "origin", "content-type", "content-length", "x-asbd-id", "x-ig-app-id",
    "x-requested-with", "x-instagram-ajax", "x-bloks-version-id", "x-fb-friendly-name", "x-root-field-name",
}
# Query and form parameters printed as they are (endpoint identifiers and paging, nothing personal).
SHOWN_PARAMS = {
    "count", "search_surface", "max_id", "query_hash", "doc_id", "query_id", "fb_api_req_friendly_name",
    "fb_api_caller_class", "server_timestamps", "__a", "__d",
}
# First path segments that are Instagram routes, not usernames.
ROUTES = {
    "api", "graphql", "ajax", "accounts", "static", "explore", "direct", "reels", "reel", "p", "stories", "web",
    "data", "logging", "logging_client_events", "qp", "sync", "challenge", "auth_platform", "oauth", "bz",
    "btmanifest", "async", "ig_sso_users", "emails", "legal", "privacy", "about", "developer", "nux", "push",
    "rsrc.php", "favicon.ico", "manifest.json", "sw.js", "x", "web_profile_info", "your_activity",
}


def shape(value: str) -> str:
    """A redacted value: its length and what kind of characters it has, plus the `hmac.` prefix of a claim."""
    if value in ("", "0"):
        return repr(value)
    kind = "digits" if value.isdigit() else "text"
    prefix = " prefix='hmac.'" if value.startswith("hmac.") else ""
    return f"<redacted: {len(value)} chars, {kind}{prefix}>"


def norm_path(path: str) -> str:
    """The path with usernames and numeric ids replaced, so a profile or user is never printed."""
    parts = path.split("/")
    out = []
    for i, part in enumerate(parts):
        if part.isdigit() and len(part) >= 4:
            out.append("<id>")
        elif i == 1 and part and part not in ROUTES:
            out.append("<username>")
        elif i == 2 and parts[1] == "stories" and part:
            out.append("<username>")
        else:
            out.append(part)
    return "/".join(out)


def show_header(name: str, value: str) -> str:
    lowered = name.lower()
    if lowered == "referer":
        url = urlsplit(value)
        return f"{url.scheme}://{url.netloc}{norm_path(url.path)}" + ("?<query>" if url.query else "")
    if lowered in SHOWN_HEADERS:
        return value
    return shape(value)


def show_params(pairs: list[tuple[str, str]]) -> str:
    return "&".join(f"{k}={v if k in SHOWN_PARAMS else shape(v)}" for k, v in pairs)


def body_text(content: dict) -> str | None:
    text = content.get("text")
    if text is None:
        return None
    if content.get("encoding") == "base64":
        return base64.b64decode(text).decode("utf-8", errors="replace")
    return text


def json_key_path(data, viewer: str, path: str = "$") -> str | None:
    """The first key path in `data` whose value is `viewer` under a key named `username`."""
    if isinstance(data, dict):
        for key, value in data.items():
            if key == "username" and isinstance(value, str) and value.lower() == viewer:
                return f"{path}.{key}"
            found = json_key_path(value, viewer, f"{path}.{key}")
            if found:
                return found
    elif isinstance(data, list):
        for i, value in enumerate(data[:50]):
            found = json_key_path(value, viewer, f"{path}[{i}]")
            if found:
                return found
    return None


def post_pairs(request: dict) -> list[tuple[str, str]]:
    post = request.get("postData") or {}
    if post.get("params"):
        return [(p["name"], p.get("value", "")) for p in post["params"]]
    text = post.get("text") or ""
    return parse_qsl(text, keep_blank_values=True) if "=" in text and not text.lstrip().startswith("{") else []


def print_entry(title: str, entry: dict) -> None:
    request, response = entry["request"], entry["response"]
    url = urlsplit(request["url"])
    query = parse_qsl(url.query, keep_blank_values=True)
    print(f"--- {title}")
    print(f"{request['method']} {norm_path(url.path)}{'?' + show_params(query) if query else ''} {request.get('httpVersion', '?')}")
    print("request headers, in the order sent:")
    for header in request["headers"]:
        print(f"  {header['name']}: {show_header(header['name'], header['value'])}")
    form = post_pairs(request)
    if form:
        print(f"form body: {show_params(form)}")
    print(f"response: {response['status']} {response.get('statusText', '')}, "
          f"{response.get('content', {}).get('mimeType', '?')}, {response.get('content', {}).get('size', '?')} bytes")
    cookies = sorted({h["value"].split("=", 1)[0].strip() for h in response["headers"] if h["name"].lower() == "set-cookie"})
    if cookies:
        print(f"  sets cookies: {', '.join(cookies)}")
    for header in response["headers"]:
        lowered = header["name"].lower()
        if lowered.startswith("x-ig-set") or lowered == "location":
            value = norm_path(urlsplit(header["value"]).path) if lowered == "location" else shape(header["value"])
            print(f"  {header['name']}: {value}")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("har", type=Path, help="HAR file saved from Firefox's Network panel")
    parser.add_argument("--viewer", required=True, help="the research account's username (never printed)")
    args = parser.parse_args()
    viewer = args.viewer.lower().lstrip("@")

    log = json.loads(args.har.read_text(encoding="utf-8"))["log"]
    browser = log.get("browser") or log.get("creator") or {}
    print(f"HAR from {browser.get('name', '?')} {browser.get('version', '?')}\n")

    entries = sorted(
        (e for e in log["entries"] if urlsplit(e["request"]["url"]).hostname == HOST),
        key=lambda e: e["startedDateTime"],
    )
    if not entries:
        sys.exit(f"No requests to {HOST} in this HAR.")

    endpoints: Counter[str] = Counter()
    documents, followers, candidates, no_body = [], [], [], 0
    for entry in entries:
        request = entry["request"]
        path = urlsplit(request["url"]).path
        if path.startswith("/static/"):
            continue
        headers = {h["name"].lower(): h["value"] for h in request["headers"]}
        friendly = dict(post_pairs(request)).get("fb_api_req_friendly_name")
        endpoints[f"{request['method']} {norm_path(path)}{f' ({friendly})' if friendly else ''}"] += 1
        if headers.get("sec-fetch-dest") == "document":
            documents.append(entry)
        if FOLLOWERS_PATH.match(path):
            followers.append(entry)
        text = body_text(entry["response"].get("content", {}))
        if text is None:
            no_body += 1
            continue
        if f'"username":"{viewer}"' not in text.lower().replace(" ", ""):
            continue
        where = "in the HTML"
        try:
            where = json_key_path(json.loads(text), viewer) or "in the body"
        except ValueError:
            pass
        candidates.append((entry, where, friendly))

    print("Requests to www.instagram.com (static files left out), in order of first use:")
    for endpoint, n in endpoints.items():
        print(f"  {n:>3} x {endpoint}")
    print()

    for i, entry in enumerate(documents, 1):
        print_entry(f"page load {i}", entry)
    for i, entry in enumerate(followers[:3], 1):
        print_entry(f"followers request {i}", entry)
    if len(followers) > 3:
        print(f"({len(followers) - 3} more followers requests left out)\n")

    print("Requests whose answer names the research account (candidates for `session check`):")
    if not candidates:
        print("  none found\n")
    shown = set()
    for entry, where, friendly in candidates:
        request = entry["request"]
        key = (request["method"], norm_path(urlsplit(request["url"]).path), friendly)
        if key in shown:
            continue
        shown.add(key)
        print_entry(f"names the account {where}{f' ({friendly})' if friendly else ''}", entry)

    if no_body:
        print(f"{no_body} request(s) had no response body in the HAR. If no candidate was found, check that "
              "devtools.netmonitor.har.includeResponseBodies is true in about:config, then save the HAR again.")
    print(f"Delete {args.har} when done: it contains your session cookies.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
