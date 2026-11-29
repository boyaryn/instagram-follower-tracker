"""The web backend (design D4): Firefox's Instagram cookies, sent the way Firefox sends the Instagram web app's requests.

Requests go through curl_cffi impersonating Firefox, so the TLS handshake and HTTP/2 framing are Firefox's, and
each request carries exactly the headers Firefox sent for that kind of request, in Firefox's order (recorded from a
HAR, spike/findings.md). The three requests are plain GETs that follow no redirects, sleep never and retry never:
every call makes exactly one HTTP request, and whatever Instagram answers is either mapped to a domain result or
classified by `classify()`. Nothing ever logs in.

The saved session is a pickled dict of cookie names to values. That is the format earlier versions of igft wrote,
so a session file saved by them still loads.
"""

from __future__ import annotations

import pickle
import platform
import re
import secrets
from collections.abc import Mapping
from typing import Any, Protocol
from urllib.parse import urlparse

from curl_cffi import CurlOpt
from curl_cffi import requests as curl_requests

from igft import sessionfile
from igft.config import Settings
from igft.domain import (
    Backend,
    BlockSignal,
    FetchError,
    FollowerPage,
    FollowerRecord,
    ProfileInfo,
    ProfileNotFound,
    SessionMissing,
    SignalKind,
)
from igft.safety.waits import parse_stated_wait

BASE_URL = "https://www.instagram.com"
COOKIE_DOMAIN = ".instagram.com"
WEB_APP_ID = "936619743392459"  # X-IG-App-ID of the Instagram web app
ASBD_ID = "359341"  # X-ASBD-ID the web app sent (HAR, 2026-11-29)
PAGE_SIZE = 12  # what the web app asks for
FIREFOX_VERSION = "158.0"  # the user agent's version; the user's Firefox in the HAR
IMPERSONATE = "firefox155"  # the newest Firefox TLS/HTTP-2 profile curl_cffi 0.17 has
SUPPORTED_GROUPS = "X25519MLKEM768:X25519:P-256:P-384:P-521"  # Firefox 158's TLS supported groups, in its order
ACCEPT_LANGUAGE = "en-US,en;q=0.9"
ACCEPT_ENCODING = "gzip, deflate, br, zstd"
REQUEST_TIMEOUT_S = 30
_PROFILE_ID = re.compile(r'"profile_id":"(\d+)"')
_USERNAME = re.compile(r"[A-Za-z0-9._]{1,30}")
_CHALLENGE_PATH = re.compile(r"/(challenge|checkpoint|auth_platform)")
_BODY_EXCERPT = 500
_SESSION_ID_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"


def default_user_agent() -> str:
    """A desktop Firefox user agent for this OS, e.g. `X11; Ubuntu; Linux x86_64` on Ubuntu."""
    system = platform.system()
    if system == "Darwin":
        os_part = "Macintosh; Intel Mac OS X 10.15"
    elif system == "Windows":
        os_part = "Windows NT 10.0; Win64; x64"
    else:
        try:
            distribution = platform.freedesktop_os_release().get("ID")
        except OSError:
            distribution = None
        os_part = f"X11; {'Ubuntu; ' if distribution == 'ubuntu' else ''}Linux {platform.machine()}"
    return f"Mozilla/5.0 ({os_part}; rv:{FIREFOX_VERSION}) Gecko/20100101 Firefox/{FIREFOX_VERSION}"


# The headers of each kind of request, in the order Firefox sent them (HAR, 2026-11-29). `Cookie` is a
# placeholder for the cookie jar's header, which curl adds at that position. Firefox's `Host`, `Connection` and
# `Alt-Used` are left out: they belong to HTTP/1.1 and HTTP/3, and curl sends `:authority` over HTTP/2 instead.


def page_headers(user_agent: str, accept_language: str = ACCEPT_LANGUAGE) -> dict[str, str]:
    """A top-level page load typed into the address bar (the home page, a profile page)."""
    return {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": accept_language,
        "Accept-Encoding": ACCEPT_ENCODING,
        "Cookie": "",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Priority": "u=0, i",
        "TE": "trailers",
    }


def api_headers(
    user_agent: str,
    *,
    csrftoken: str,
    www_claim: str,
    web_session_id: str,
    referer: str,
    accept_language: str = ACCEPT_LANGUAGE,
) -> dict[str, str]:
    """A same-origin fetch from the web app, as for the followers popup."""
    return {
        "User-Agent": user_agent,
        "Accept": "*/*",
        "Accept-Language": accept_language,
        "Accept-Encoding": ACCEPT_ENCODING,
        "X-CSRFToken": csrftoken,
        "X-IG-App-ID": WEB_APP_ID,
        "X-ASBD-ID": ASBD_ID,
        "X-IG-WWW-Claim": www_claim,
        "X-Web-Session-ID": web_session_id,
        "X-IG-Max-Touch-Points": "0",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": referer,
        "Cookie": "",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
        "TE": "trailers",
    }


def new_web_session_id() -> str:
    """An `X-Web-Session-ID` like the web app's: 20 characters in three dash-separated groups of 6."""
    return ":".join("".join(secrets.choice(_SESSION_ID_ALPHABET) for _ in range(6)) for _ in range(3))


class HttpResponse(Protocol):
    """The part of an HTTP response this module reads (curl_cffi's, or a test double's)."""

    status_code: int
    reason: str
    headers: Mapping[str, str]
    text: str

    def json(self) -> Any: ...


class HttpSession(Protocol):
    """The part of curl_cffi's `Session` this module uses."""

    cookies: Any

    def get(self, url: str, **kwargs: Any) -> HttpResponse: ...


def new_http_session() -> HttpSession:
    """A curl_cffi session that looks like Firefox at the TLS and HTTP/2 level and adds no headers of its own."""
    return curl_requests.Session(
        impersonate=IMPERSONATE,
        default_headers=False,
        timeout=REQUEST_TIMEOUT_S,
        allow_redirects=False,
        retry=0,
        # The firefox155 profile also offers two finite-field groups (ffdhe2048, ffdhe3072) that Firefox 158 does
        # not; with this list the JA3 and JA4 match Firefox 158's (tls.browserleaks.com, 2026-11-29).
        curl_options={CurlOpt.SSL_EC_CURVES: SUPPORTED_GROUPS},
    )


def describe(response: HttpResponse) -> str:
    """The raw message kept for a response: status, any redirect target, and a JSON body's start."""
    text = f"HTTP {response.status_code} {response.reason or ''}".rstrip()
    location = response.headers.get("location")
    if location:
        text += f" redirect to {location}"
    if (response.headers.get("content-type") or "").startswith("application/json") and response.text:
        text += f": {response.text[:_BODY_EXCERPT]}"
    return text


def _redirects_to_home_page(response: HttpResponse) -> bool:
    """True for a redirect whose target is Instagram's home page, relative or on instagram.com."""
    location = response.headers.get("location") or ""
    if not 300 <= response.status_code < 400 or not location:
        return False
    target = urlparse(location)
    host = (target.hostname or "").lower()
    on_instagram = host in ("", "instagram.com") or host.endswith(".instagram.com")
    return on_instagram and target.path in ("", "/")


def classify(response: HttpResponse, *, follower_page: bool = False) -> BlockSignal | FetchError:
    """Map a response that is not a success to a block signal, or to a `FetchError` with its raw message.

    Challenge or checkpoint first, then `feedback_required` (an action block), then a rejected session, then, for
    a follower-page request only, a redirect to the home page (the follower list withheld from the account), then
    a rate limit (HTTP 429 or a "please wait" message). Anything else is a `FetchError`: it is never guessed to be
    a block, and it is never retried.
    """
    raw = describe(response)
    lowered = raw.lower()
    path = urlparse(response.headers.get("location") or "").path.lower()
    withheld_list = False
    if "challenge_required" in lowered or "checkpoint_required" in lowered or _CHALLENGE_PATH.match(path):
        kind = SignalKind.CHALLENGE
    elif "feedback_required" in lowered:
        kind = SignalKind.ACTION_BLOCK
    elif "login_required" in lowered or "require_login" in lowered or path.startswith("/accounts/login"):
        kind = SignalKind.SESSION_REJECTED
    elif follower_page and _redirects_to_home_page(response):
        kind = SignalKind.RATE_LIMIT
        withheld_list = True
    elif response.status_code == 429 or "please wait a few minutes" in lowered:
        kind = SignalKind.RATE_LIMIT
    else:
        return FetchError(raw)
    return BlockSignal(kind, raw, parse_stated_wait(raw), withheld_list=withheld_list)


def _json(response: HttpResponse, *, follower_page: bool = False) -> dict[str, Any]:
    """The JSON object of a successful response, or the error for anything else (including `status` not `ok`)."""
    if response.status_code != 200:
        raise classify(response, follower_page=follower_page)
    try:
        data = response.json()
    except ValueError:
        raise FetchError(f"{describe(response)}: the body is not JSON") from None
    if not isinstance(data, dict):
        raise FetchError(f"{describe(response)}: the body is not a JSON object")
    if data.get("status", "ok") != "ok":
        raise classify(response, follower_page=follower_page)
    return data


# The logged-in account in the home page's HTML. The page embeds the viewer's own user object; its
# `username` sits next to the viewer's id (the `ds_user_id` cookie). Both orders of the two keys are accepted.
def _viewer_username(html: str, viewer_id: str) -> str | None:
    """The username of the account with the id `viewer_id`, if the page names exactly one."""
    if not viewer_id.isdigit():
        return None
    near = rf'"(?:id|pk|pk_id|user_id)":"?{viewer_id}"?[^{{}}]{{0,400}}?"username":"([A-Za-z0-9._]{{1,30}})"'
    before = rf'"username":"([A-Za-z0-9._]{{1,30}})"[^{{}}]{{0,400}}?"(?:id|pk|pk_id|user_id)":"?{viewer_id}"?[,}}]'
    found = set(re.findall(near, html)) | set(re.findall(before, html))
    return found.pop() if len(found) == 1 else None


def _follower(entry: Any) -> FollowerRecord:
    try:
        pk, username = int(entry["pk"]), str(entry["username"])
    except (KeyError, TypeError, ValueError):
        raise FetchError("a follower entry has no usable pk and username") from None

    def flag(name: str) -> bool | None:
        value = entry.get(name)
        return value if isinstance(value, bool) else None

    full_name = entry.get("full_name")
    return FollowerRecord(
        pk=pk,
        username=username,
        full_name=full_name if isinstance(full_name, str) and full_name else None,
        is_private=flag("is_private"),
        is_verified=flag("is_verified"),
    )


def _cookies_from_session_file(data: bytes) -> dict[str, str]:
    cookies = pickle.loads(data)  # noqa: S301 - the file is the user's own, 0600, written by this tool
    if not isinstance(cookies, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in cookies.items()):
        raise ValueError("not a dict of cookie names to values")
    return cookies


class WebFetcher:
    """The web backend: the Instagram web app's requests, as Firefox sends them."""

    backend = Backend.WEB

    def __init__(
        self,
        cookies: Mapping[str, str],
        user_agent: str | None = None,
        *,
        accept_language: str | None = None,
        http: HttpSession | None = None,
    ) -> None:
        if not cookies.get("csrftoken"):
            raise SessionMissing(Backend.WEB, "The session has no csrftoken cookie.")
        self._user_agent = user_agent or default_user_agent()
        self._accept_language = accept_language or ACCEPT_LANGUAGE
        self._http = http if http is not None else new_http_session()
        for name, value in cookies.items():
            self._http.cookies.set(name, value, domain=COOKIE_DOMAIN, path="/")
        self._www_claim = "0"  # what the web app sends until Instagram gives it a claim
        self._web_session_id = new_web_session_id()

    @classmethod
    def from_cookies(cls, cookies: dict[str, str], user_agent: str | None = None, **kwargs: Any) -> WebFetcher:
        return cls(cookies, user_agent, **kwargs)

    @classmethod
    def from_settings(cls, settings: Settings, **kwargs: Any) -> WebFetcher:
        path = settings.session_path
        try:
            cookies = _cookies_from_session_file(sessionfile.read(path))
        except Exception:
            raise SessionMissing(Backend.WEB, f"The saved Instagram session at {path} cannot be read.") from None
        return cls(cookies, settings.user_agent, accept_language=settings.accept_language, **kwargs)

    def cookies(self) -> dict[str, str]:
        """The session's current cookies, including any Instagram has updated since it was loaded."""
        return {cookie.name: cookie.value for cookie in self._http.cookies.jar if cookie.value is not None}

    def session_bytes(self) -> bytes:
        """The session in the session-file format, for `sessionfile.write_atomic`."""
        return pickle.dumps(self.cookies())

    @property
    def _csrftoken(self) -> str:
        return self.cookies()["csrftoken"]

    def _get(self, url: str, headers: dict[str, str], *, params: dict[str, str] | None = None) -> HttpResponse:
        """One GET, with exactly `headers` in their order. The jar's cookies go where `Cookie` is listed."""
        sent = {name: value for name, value in headers.items() if name != "Cookie"}
        order = ",".join(name.lower() for name in headers)
        try:
            response = self._http.get(
                url,
                params=params,
                headers=sent,
                allow_redirects=False,
                accept_encoding=ACCEPT_ENCODING,
                # One `Cookie` header with all cookies, as Firefox sends it. curl_cffi splits them over HTTP/2 by default.
                extra_fp={"header_order": order, "split_cookies": False},
            )
        except curl_requests.exceptions.RequestException as exc:
            raise FetchError(f"{type(exc).__name__}: {exc}") from exc
        claim = response.headers.get("x-ig-set-www-claim")
        if claim:
            self._www_claim = claim
        return response

    def _page_headers(self) -> dict[str, str]:
        return page_headers(self._user_agent, self._accept_language)

    def get_profile(self, username: str) -> ProfileInfo:
        if not _USERNAME.fullmatch(username):
            raise ProfileNotFound(username)
        name = username.lower()
        response = self._get(f"{BASE_URL}/{name}/", self._page_headers())
        if response.status_code == 404:
            raise ProfileNotFound(username)
        if response.status_code != 200:
            raise classify(response)
        ids = set(_PROFILE_ID.findall(response.text))
        if len(ids) != 1:
            found = f"{len(ids)} different profile_id values" if ids else "no profile_id"
            raise FetchError(f"The profile page of {name} has {found}, so the account ID cannot be read.")
        return ProfileInfo(pk=int(ids.pop()), username=name)

    def fetch_followers_page(self, user_id: int, cursor: str | None, *, username: str) -> FollowerPage:
        params = {"count": str(PAGE_SIZE)}
        if cursor is not None:
            params["max_id"] = cursor
        params["search_surface"] = "follow_list_page"
        headers = api_headers(
            self._user_agent,
            csrftoken=self._csrftoken,
            www_claim=self._www_claim,
            web_session_id=self._web_session_id,
            referer=f"{BASE_URL}/{username}/",
            accept_language=self._accept_language,
        )
        response = self._get(f"{BASE_URL}/api/v1/friendships/{int(user_id)}/followers/", headers, params=params)
        data = _json(response, follower_page=True)
        users = data.get("users")
        if not isinstance(users, list):
            raise FetchError(f"{describe(response)}: the response has no list of users")
        next_cursor = data.get("next_max_id")
        has_more = data.get("has_more") is not False and next_cursor not in (None, "")
        return FollowerPage(
            followers=tuple(_follower(entry) for entry in users),
            next_cursor=str(next_cursor) if has_more else None,
        )

    def check_session(self) -> str:
        """Load the home page, as Firefox does on opening instagram.com, and read the logged-in account from it."""
        response = self._get(f"{BASE_URL}/", self._page_headers())
        if response.status_code != 200:
            raise classify(response)
        username = _viewer_username(response.text, self.cookies().get("ds_user_id", ""))
        if username is None:
            # Not a block signal: a logged-out home page and a page whose layout changed look the same here.
            raise FetchError(f"{describe(response)}: the home page names no logged-in account")
        return username
