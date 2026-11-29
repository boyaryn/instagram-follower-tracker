import dataclasses
import json
import pickle
import platform
import re
from datetime import timedelta
from pathlib import Path

import pytest
from curl_cffi.requests.exceptions import ConnectTimeout

from fakes import FakeHttpResponse, FakeHttpSession
from igft import sessionfile
from igft.config import load_settings
from igft.domain import (
    BlockSignal,
    FetchError,
    FollowerPage,
    ProfileInfo,
    ProfileNotFound,
    SessionMissing,
    SignalKind,
)
from igft.fetchers.web_adapter import (
    ACCEPT_ENCODING,
    IMPERSONATE,
    WebFetcher,
    classify,
    default_user_agent,
    new_http_session,
)

FIXTURES = Path(__file__).parent / "fixtures" / "web"
UA = "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:1.0) Gecko/20100101 Firefox/1.0"
COOKIES = {"sessionid": "sid", "csrftoken": "tok", "ds_user_id": "1000000"}
TARGET_ID = 1000000
PROFILE_URL = r"https://www\.instagram\.com/alice/"
HOME_URL = r"https://www\.instagram\.com/"
FOLLOWERS_URL = rf"https://www\.instagram\.com/api/v1/friendships/{TARGET_ID}/followers/"
JSON = "application/json; charset=utf-8"


def recorded(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())[0]["exchanges"][0]


def fixture_response(name, body=None):
    """A response with a fixture's status, content type and (unless replaced) body."""
    exchange = recorded(name)
    content = exchange["body"] if body is None else body
    return FakeHttpResponse(
        exchange["status"], content if isinstance(content, str) else json.dumps(content), exchange["content_type"]
    )


def profile_html(*ids):
    return "<html><script>" + "".join(f'{{"profile_id":"{i}"}}' for i in ids) + "</script></html>"


def home_html(username="lab_account", viewer_id="1000000"):
    return f'<html><script>{{"viewer":{{"id":"{viewer_id}","is_private":false,"username":"{username}"}}}}</script></html>'


@pytest.fixture
def http():
    return FakeHttpSession()


@pytest.fixture
def fetcher(http):
    return WebFetcher.from_cookies(COOKIES, UA, http=http)


def headers_of(call):
    return dict(call["headers"])


def header_names(call):
    """The headers in the order they go out: the `header_order` curl is given, lower-cased. It includes `cookie`,
    which curl fills in from the cookie jar, so it is not among the headers passed in."""
    return call["kwargs"]["extra_fp"]["header_order"].split(",")


# --- construction ---------------------------------------------------------------


def test_the_default_user_agent_on_ubuntu_is_a_desktop_firefox(monkeypatch):
    set_platform(monkeypatch, "Linux", release={"ID": "ubuntu"})

    agent = default_user_agent()

    assert "X11; Ubuntu; Linux x86_64" in agent
    assert re.fullmatch(r"Mozilla/5\.0 \(.*; rv:(\d+)\.0\) Gecko/20100101 Firefox/\1\.0", agent)


def set_platform(monkeypatch, system, machine="x86_64", release=None):
    monkeypatch.setattr(platform, "system", lambda: system)
    monkeypatch.setattr(platform, "machine", lambda: machine)

    def freedesktop_os_release():
        if release is None:
            raise OSError("no os-release")
        return release

    monkeypatch.setattr(platform, "freedesktop_os_release", freedesktop_os_release)


@pytest.mark.parametrize(
    ("system", "machine", "release", "expected"),
    [
        ("Linux", "aarch64", {"ID": "fedora"}, "(X11; Linux aarch64;"),
        ("Linux", "x86_64", None, "(X11; Linux x86_64;"),
        ("Darwin", "arm64", None, "(Macintosh; Intel Mac OS X 10.15;"),
        ("Windows", "AMD64", None, "(Windows NT 10.0; Win64; x64;"),
    ],
)
def test_the_default_user_agent_follows_the_platform(monkeypatch, system, machine, release, expected):
    set_platform(monkeypatch, system, machine, release)

    assert expected in default_user_agent()


def settings_for(tmp_path, **changes):
    config = tmp_path / "config.toml"
    config.write_text("")
    base = load_settings(config, env={})
    return dataclasses.replace(base, session_path=tmp_path / "sessions" / "instagram.session", **changes)


def test_the_configured_user_agent_is_sent_and_the_default_used_otherwise(tmp_path, monkeypatch):
    set_platform(monkeypatch, "Linux", release={"ID": "ubuntu"})
    sessionfile.write_atomic(settings_for(tmp_path).session_path, pickle.dumps(COOKIES))
    configured = settings_for(tmp_path, user_agent="Configured/1.0")
    default = settings_for(tmp_path, user_agent=None)
    for settings, check in ((configured, lambda ua: ua == "Configured/1.0"), (default, lambda ua: "X11; Ubuntu; Linux x86_64" in ua)):
        http = FakeHttpSession()
        http.add(HOME_URL, FakeHttpResponse(200, home_html(), "text/html"))
        WebFetcher.from_settings(settings, http=http).check_session()
        assert check(headers_of(http.calls[0])["User-Agent"])


def test_the_configured_accept_language_is_sent(tmp_path):
    settings = settings_for(tmp_path, accept_language="uk-UA,uk;q=0.9")
    sessionfile.write_atomic(settings.session_path, pickle.dumps(COOKIES))
    http = FakeHttpSession()
    http.add(HOME_URL, FakeHttpResponse(200, home_html(), "text/html"))

    WebFetcher.from_settings(settings, http=http).check_session()

    assert headers_of(http.calls[0])["Accept-Language"] == "uk-UA,uk;q=0.9"


def test_the_real_session_impersonates_firefox_adds_no_headers_and_never_retries_or_redirects():
    session = new_http_session()

    assert session.impersonate == IMPERSONATE and IMPERSONATE.startswith("firefox")
    assert session.default_headers is False
    assert session.allow_redirects is False
    assert session.retry.count == 0


def test_the_real_session_offers_the_tls_groups_firefox_158_offers():
    from curl_cffi import CurlOpt

    session = new_http_session()

    assert session.curl_options[CurlOpt.SSL_EC_CURVES] == "X25519MLKEM768:X25519:P-256:P-384:P-521"


def test_no_request_sleeps(fetcher, http, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("must not be called")

    monkeypatch.setattr("time.sleep", forbidden)
    http.add(PROFILE_URL, FakeHttpResponse(200, profile_html(TARGET_ID), "text/html"))
    http.add(FOLLOWERS_URL, fixture_response("followers_page_1"))
    http.add(HOME_URL, FakeHttpResponse(200, home_html(), "text/html"))

    fetcher.get_profile("alice")
    fetcher.fetch_followers_page(TARGET_ID, None, username="alice")
    fetcher.check_session()


def test_a_cookie_set_without_a_csrftoken_cannot_build_a_fetcher(http):
    with pytest.raises(SessionMissing):
        WebFetcher.from_cookies({"sessionid": "sid"}, UA, http=http)


def test_the_saved_session_round_trips_through_the_session_file(tmp_path, fetcher):
    settings = settings_for(tmp_path, user_agent=UA)
    sessionfile.write_atomic(settings.session_path, fetcher.session_bytes())

    restored = WebFetcher.from_settings(settings, http=FakeHttpSession())

    assert restored.cookies() == COOKIES
    assert restored._csrftoken == "tok"


def test_the_session_file_is_a_pickled_dict_of_cookies_as_the_earlier_version_wrote_it(tmp_path):
    settings = settings_for(tmp_path)
    sessionfile.write_atomic(settings.session_path, pickle.dumps(COOKIES))

    assert WebFetcher.from_settings(settings, http=FakeHttpSession()).cookies() == COOKIES


@pytest.mark.parametrize("data", [b"not a pickle", pickle.dumps(["sessionid"]), pickle.dumps({"sessionid": 5})])
def test_an_unreadable_session_file_is_session_missing(tmp_path, data):
    settings = settings_for(tmp_path)
    sessionfile.write_atomic(settings.session_path, data)

    with pytest.raises(SessionMissing) as caught:
        WebFetcher.from_settings(settings, http=FakeHttpSession())

    assert "igft session import" in caught.value.message


def test_cookies_updated_by_instagram_are_what_is_saved(fetcher, http):
    http.add(FOLLOWERS_URL, FakeHttpResponse(200, json.dumps({"status": "ok", "users": []}), JSON, set_cookies={"csrftoken": "rotated", "rur": "R"}))

    fetcher.fetch_followers_page(TARGET_ID, None, username="alice")

    assert pickle.loads(fetcher.session_bytes()) == {**COOKIES, "csrftoken": "rotated", "rur": "R"}


# --- get_profile ----------------------------------------------------------------


def test_get_profile_reads_the_id_from_the_page_with_one_request_like_a_page_load(fetcher, http):
    http.add(PROFILE_URL, FakeHttpResponse(200, profile_html(TARGET_ID, TARGET_ID), "text/html"))

    profile = fetcher.get_profile("alice")

    assert profile == ProfileInfo(pk=TARGET_ID, username="alice")
    assert len(http.calls) == 1
    call = http.calls[0]
    assert call["url"] == "https://www.instagram.com/alice/"
    assert header_names(call) == [
        name.lower()
        for name in [
            "User-Agent", "Accept", "Accept-Language", "Accept-Encoding", "Cookie", "Upgrade-Insecure-Requests",
            "Sec-Fetch-Dest", "Sec-Fetch-Mode", "Sec-Fetch-Site", "Sec-Fetch-User", "Priority", "TE",
        ]
    ]
    headers = headers_of(call)
    assert headers["User-Agent"] == UA
    assert headers["Accept-Encoding"] == ACCEPT_ENCODING == "gzip, deflate, br, zstd"
    assert headers["Sec-Fetch-Dest"] == "document" and headers["Priority"] == "u=0, i"
    for absent in ("X-CSRFToken", "Referer", "Origin", "X-IG-App-ID", "X-Requested-With", "X-IG-WWW-Claim"):
        assert absent not in headers
    assert call["cookies"]["sessionid"] == "sid"


def test_every_request_is_sent_in_firefoxs_header_order_and_without_redirects(fetcher, http):
    http.add(PROFILE_URL, FakeHttpResponse(200, profile_html(TARGET_ID), "text/html"))
    fetcher.get_profile("alice")

    kwargs = http.calls[0]["kwargs"]

    assert kwargs["allow_redirects"] is False
    assert kwargs["accept_encoding"] == ACCEPT_ENCODING
    assert kwargs["extra_fp"]["header_order"] == ",".join(name.lower() for name in header_names(http.calls[0]))
    assert "cookie" in kwargs["extra_fp"]["header_order"].split(",")
    assert kwargs["extra_fp"]["split_cookies"] is False  # one Cookie header, as Firefox sends it
    assert "Cookie" not in kwargs["headers"]  # the cookie jar supplies it, at its place in the order


def test_get_profile_lowercases_the_username_it_requests_and_returns(fetcher, http):
    http.add(PROFILE_URL, FakeHttpResponse(200, profile_html(TARGET_ID), "text/html"))

    assert fetcher.get_profile("Alice").username == "alice"
    assert http.calls[0]["url"] == "https://www.instagram.com/alice/"


@pytest.mark.parametrize("username", ["", "../etc", "a b", "alice/followers", "x" * 31, "a?b=1"])
def test_a_username_that_cannot_exist_is_not_found_without_a_request(fetcher, http, username):
    with pytest.raises(ProfileNotFound):
        fetcher.get_profile(username)

    assert http.calls == []


def test_a_404_is_profile_not_found(fetcher, http):
    http.add(PROFILE_URL, FakeHttpResponse(404, "<html>not available</html>", "text/html"))

    with pytest.raises(ProfileNotFound):
        fetcher.get_profile("alice")

    assert len(http.calls) == 1


@pytest.mark.parametrize(
    ("html", "expected"),
    [(profile_html(), "no profile_id"), (profile_html(1000001, 1000002), "2 different profile_id")],
)
def test_a_page_without_exactly_one_profile_id_is_a_fetch_error(fetcher, http, html, expected):
    http.add(PROFILE_URL, FakeHttpResponse(200, html, "text/html"))

    with pytest.raises(FetchError) as caught:
        fetcher.get_profile("alice")

    assert expected in caught.value.raw_message
    assert len(http.calls) == 1


# --- fetch_followers_page -------------------------------------------------------


def test_the_first_page_is_requested_like_firefox_and_mapped(fetcher, http):
    http.add(FOLLOWERS_URL, fixture_response("followers_page_1"))

    page = fetcher.fetch_followers_page(TARGET_ID, None, username="alice")

    assert len(http.calls) == 1
    call = http.calls[0]
    assert call["url"] == f"https://www.instagram.com/api/v1/friendships/{TARGET_ID}/followers/"
    assert call["params"] == {"count": "12", "search_surface": "follow_list_page"}
    assert header_names(call) == [
        name.lower()
        for name in [
            "User-Agent", "Accept", "Accept-Language", "Accept-Encoding", "X-CSRFToken", "X-IG-App-ID", "X-ASBD-ID",
            "X-IG-WWW-Claim", "X-Web-Session-ID", "X-IG-Max-Touch-Points", "X-Requested-With", "Referer", "Cookie",
            "Sec-Fetch-Dest", "Sec-Fetch-Mode", "Sec-Fetch-Site", "TE",
        ]
    ]
    headers = headers_of(call)
    assert headers["X-CSRFToken"] == "tok"
    assert headers["X-IG-App-ID"] == "936619743392459"
    assert headers["X-ASBD-ID"] == "359341"
    assert headers["X-IG-WWW-Claim"] == "0"
    assert headers["X-IG-Max-Touch-Points"] == "0"
    assert re.fullmatch(r"[a-z0-9]{6}:[a-z0-9]{6}:[a-z0-9]{6}", headers["X-Web-Session-ID"])
    assert headers["Referer"] == "https://www.instagram.com/alice/"
    assert headers["Sec-Fetch-Site"] == "same-origin"
    assert "Origin" not in headers
    assert len(page.followers) == 12
    assert page.next_cursor == recorded("followers_page_1")["body"]["next_max_id"]
    first = page.followers[0]
    assert (first.pk, first.is_private, first.is_verified) == (1000001, True, False)


def test_a_later_page_sends_the_cursor_and_returns_the_next_one_unchanged(fetcher, http):
    http.add(FOLLOWERS_URL, fixture_response("followers_page_2"))

    page = fetcher.fetch_followers_page(TARGET_ID, "an opaque+cursor/1", username="alice")

    assert http.calls[0]["params"] == {
        "count": "12",
        "max_id": "an opaque+cursor/1",
        "search_surface": "follow_list_page",
    }
    assert page.next_cursor == recorded("followers_page_2")["body"]["next_max_id"]
    assert len(http.calls) == 1


def test_a_garbled_cursor_is_sent_as_given_and_the_answer_mapped(fetcher, http):
    http.add(FOLLOWERS_URL, fixture_response("garbled_cursor"))

    page = fetcher.fetch_followers_page(TARGET_ID, "!!garbled!!", username="alice")

    assert http.calls[0]["params"]["max_id"] == "!!garbled!!"
    assert len(page.followers) == 12


def test_the_csrf_token_sent_follows_a_rotated_cookie(fetcher, http):
    http.add(FOLLOWERS_URL, FakeHttpResponse(200, json.dumps({"status": "ok", "users": []}), JSON, set_cookies={"csrftoken": "rotated"}))
    http.add(FOLLOWERS_URL, FakeHttpResponse(200, json.dumps({"status": "ok", "users": []}), JSON))

    fetcher.fetch_followers_page(TARGET_ID, None, username="alice")
    fetcher.fetch_followers_page(TARGET_ID, "c", username="alice")

    assert [headers_of(call)["X-CSRFToken"] for call in http.calls] == ["tok", "rotated"]


def test_the_www_claim_instagram_sends_is_sent_back_on_later_requests(fetcher, http):
    http.add(FOLLOWERS_URL, FakeHttpResponse(200, json.dumps({"status": "ok", "users": []}), JSON, headers={"x-ig-set-www-claim": "hmac.AAA"}))
    http.add(FOLLOWERS_URL, FakeHttpResponse(200, json.dumps({"status": "ok", "users": []}), JSON))

    fetcher.fetch_followers_page(TARGET_ID, None, username="alice")
    fetcher.fetch_followers_page(TARGET_ID, "c", username="alice")

    assert [headers_of(call)["X-IG-WWW-Claim"] for call in http.calls] == ["0", "hmac.AAA"]


def test_the_web_session_id_stays_the_same_within_a_run_and_differs_between_runs(http):
    first = WebFetcher.from_cookies(COOKIES, UA, http=http)
    second = WebFetcher.from_cookies(COOKIES, UA, http=FakeHttpSession())
    for _ in range(2):
        http.add(FOLLOWERS_URL, FakeHttpResponse(200, json.dumps({"status": "ok", "users": []}), JSON))

    first.fetch_followers_page(TARGET_ID, None, username="alice")
    first.fetch_followers_page(TARGET_ID, "c", username="alice")

    ids = {headers_of(call)["X-Web-Session-ID"] for call in http.calls}
    assert len(ids) == 1 and first._web_session_id != second._web_session_id


def test_no_picture_url_reaches_the_records(fetcher, http):
    http.add(FOLLOWERS_URL, fixture_response("followers_page_1"))

    page = fetcher.fetch_followers_page(TARGET_ID, None, username="alice")

    text = repr(page)
    assert "profile_pic" not in text and "http" not in text
    assert {field.name for field in dataclasses.fields(page.followers[0])} == {
        "pk",
        "username",
        "full_name",
        "is_private",
        "is_verified",
    }


def test_an_empty_list_for_a_private_unfollowed_profile_is_an_empty_page_not_an_error(fetcher, http):
    http.add(FOLLOWERS_URL, fixture_response("followers_private_unfollowed"))

    assert fetcher.fetch_followers_page(TARGET_ID, None, username="alice") == FollowerPage((), None)
    assert len(http.calls) == 1


def test_the_last_page_has_its_followers_and_no_cursor(fetcher, http):
    body = recorded("followers_last_page")["body"]
    assert "next_max_id" not in body
    http.add(FOLLOWERS_URL, fixture_response("followers_last_page"))

    page = fetcher.fetch_followers_page(TARGET_ID, "c", username="alice")

    assert [f.pk for f in page.followers] == [int(u["pk"]) for u in body["users"]]
    assert len(page.followers) == 5
    assert page.next_cursor is None


def served_list(http, **extra):
    http.add(FOLLOWERS_URL, FakeHttpResponse(200, json.dumps({"status": "ok", "users": [], **extra}), JSON))


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        ({"has_more": False, "next_max_id": "99"}, None),
        ({"has_more": True}, None),
        ({"has_more": True, "next_max_id": "99"}, "99"),
        ({"next_max_id": "99"}, "99"),
        ({"has_more": True, "next_max_id": ""}, None),
    ],
)
def test_the_cursor_is_next_max_id_only_while_the_list_goes_on(fetcher, http, extra, expected):
    served_list(http, **extra)

    assert fetcher.fetch_followers_page(TARGET_ID, None, username="alice").next_cursor == expected


def serve_users(http, users):
    http.add(FOLLOWERS_URL, FakeHttpResponse(200, json.dumps({"status": "ok", "users": users, "has_more": False}), JSON))


def test_fields_a_follower_entry_lacks_are_none(fetcher, http):
    serve_users(http, [{"pk": "7", "username": "bob"}])

    (follower,) = fetcher.fetch_followers_page(TARGET_ID, None, username="alice").followers

    assert (follower.pk, follower.username) == (7, "bob")
    assert (follower.full_name, follower.is_private, follower.is_verified) == (None, None, None)


@pytest.mark.parametrize("full_name", ["", None, 5])
def test_an_empty_or_unusable_full_name_is_none(fetcher, http, full_name):
    serve_users(http, [{"pk": "7", "username": "bob", "full_name": full_name}])

    (follower,) = fetcher.fetch_followers_page(TARGET_ID, None, username="alice").followers

    assert follower.full_name is None


@pytest.mark.parametrize("entry", [{"username": "bob"}, {"pk": "x", "username": "bob"}, {"pk": "7"}, "bob"])
def test_a_follower_entry_without_a_usable_pk_and_username_is_a_fetch_error(fetcher, http, entry):
    serve_users(http, [entry])

    with pytest.raises(FetchError):
        fetcher.fetch_followers_page(TARGET_ID, None, username="alice")


def test_a_response_without_a_users_list_is_a_fetch_error(fetcher, http):
    http.add(FOLLOWERS_URL, FakeHttpResponse(200, json.dumps({"status": "ok"}), JSON))

    with pytest.raises(FetchError):
        fetcher.fetch_followers_page(TARGET_ID, None, username="alice")


# --- check_session --------------------------------------------------------------


def test_the_session_check_loads_the_home_page_like_firefox_and_names_the_account(fetcher, http):
    http.add(HOME_URL, FakeHttpResponse(200, home_html("lab_account"), "text/html; charset=utf-8"))

    username = fetcher.check_session()

    assert username == "lab_account"
    assert len(http.calls) == 1
    call = http.calls[0]
    assert call["url"] == "https://www.instagram.com/"
    assert call["params"] == {}
    assert headers_of(call)["Sec-Fetch-Dest"] == "document"
    assert headers_of(call)["User-Agent"] == UA
    assert "X-CSRFToken" not in headers_of(call)
    assert call["cookies"]["sessionid"] == "sid"


@pytest.mark.parametrize(
    "html",
    [
        "<html>log in to Instagram</html>",
        home_html("someone_else", viewer_id="2000000"),
        home_html("a") + home_html("b"),
    ],
    ids=["a logged-out page", "another account's id", "two different names for the account"],
)
def test_a_home_page_that_names_no_single_logged_in_account_is_a_fetch_error(fetcher, http, html):
    http.add(HOME_URL, FakeHttpResponse(200, html, "text/html"))

    with pytest.raises(FetchError) as caught:
        fetcher.check_session()

    assert not isinstance(caught.value, BlockSignal)
    assert "names no logged-in account" in caught.value.raw_message
    assert len(http.calls) == 1


def test_a_session_check_without_a_ds_user_id_cookie_is_a_fetch_error(http):
    fetcher = WebFetcher.from_cookies({"sessionid": "sid", "csrftoken": "tok"}, UA, http=http)
    http.add(HOME_URL, FakeHttpResponse(200, home_html(), "text/html"))

    with pytest.raises(FetchError):
        fetcher.check_session()


def test_the_account_is_read_from_the_home_pages_xdt_viewer_object(fetcher, http):
    """The structure seen in the real home page (HAR, 2026-11-29): username before id, another user object earlier."""
    html = (
        '<script>{"a":{"should_show_public_contacts":false,"username":"lab_account","is_supervised_user":false,'
        '"guardian_id":null},"xdt_viewer":{"user":{"username":"lab_account","id":"1000000",'
        '"profile_pic_url":"https:\\/\\/example.invalid\\/x.jpg?stp=dst-jpg"}}}</script>'
    )
    http.add(HOME_URL, FakeHttpResponse(200, html, "text/html; charset=utf-8"))

    assert fetcher.check_session() == "lab_account"


def test_the_username_may_come_before_the_id_in_the_page(fetcher, http):
    html = '<script>{"username":"lab_account","pk":"1000000","x":1}</script>'
    http.add(HOME_URL, FakeHttpResponse(200, html, "text/html"))

    assert fetcher.check_session() == "lab_account"


# --- classify() -----------------------------------------------------------------

CALLS = {
    "get_profile": (PROFILE_URL, lambda f: f.get_profile("alice")),
    "fetch_followers_page": (FOLLOWERS_URL, lambda f: f.fetch_followers_page(TARGET_ID, None, username="alice")),
    "check_session": (HOME_URL, lambda f: f.check_session()),
}

RESPONSES = {
    "429 without a body (the profile fixture)": (429, {}, "<body>", "text/plain", SignalKind.RATE_LIMIT),
    "429 with a stated wait": (
        429,
        {},
        json.dumps({"message": "Please wait 2 hours before trying again.", "status": "fail"}),
        JSON,
        SignalKind.RATE_LIMIT,
    ),
    "please wait a few minutes": (
        400,
        {},
        json.dumps({"message": "Please wait a few minutes before you try again.", "status": "fail"}),
        JSON,
        SignalKind.RATE_LIMIT,
    ),
    "challenge_required": (
        400,
        {},
        json.dumps({"message": "challenge_required", "challenge": {"url": "https://www.instagram.com/challenge/"}}),
        JSON,
        SignalKind.CHALLENGE,
    ),
    "checkpoint_required": (
        400,
        {},
        json.dumps({"message": "checkpoint_required", "status": "fail"}),
        JSON,
        SignalKind.CHALLENGE,
    ),
    "redirect to a challenge page": (
        302,
        {"Location": "https://www.instagram.com/challenge/action/abc/"},
        "",
        "text/html",
        SignalKind.CHALLENGE,
    ),
    "redirect to a checkpoint page": (
        302,
        {"Location": "https://www.instagram.com/checkpoint/1/"},
        "",
        "text/html",
        SignalKind.CHALLENGE,
    ),
    "redirect to the verification page": (
        302,
        {"Location": "https://www.instagram.com/auth_platform/?apc=abc"},
        "",
        "text/html",
        SignalKind.CHALLENGE,
    ),
    "feedback_required (the one a blocked account got)": (
        400,
        {},
        json.dumps(
            {
                "message": "feedback_required",
                "spam": True,
                "feedback_title": "Try Again Later",
                "feedback_url": "",
                "feedback_action": "report_problem",
                "status": "fail",
            }
        ),
        JSON,
        SignalKind.ACTION_BLOCK,
    ),
    "login_required": (
        400,
        {},
        json.dumps({"message": "login_required", "require_login": True, "status": "fail"}),
        JSON,
        SignalKind.SESSION_REJECTED,
    ),
    "redirect to the login page": (
        302,
        {"Location": "https://www.instagram.com/accounts/login/?next=/alice/"},
        "",
        "text/html",
        SignalKind.SESSION_REJECTED,
    ),
}
NOT_BLOCKS = {
    "a redirect elsewhere": (302, {"Location": "https://www.instagram.com/somewhere/"}, "", "text/html", "redirect to"),
    "a server error": (500, {}, "<html>oops</html>", "text/html", "HTTP 500"),
    "a forbidden page": (403, {}, "<html>forbidden</html>", "text/html", "HTTP 403"),
    "an unknown JSON failure": (
        400,
        {},
        json.dumps({"message": "something new", "status": "fail"}),
        JSON,
        "something new",
    ),
}
API_CALLS = ["fetch_followers_page"]


def serve(http, call, status, headers, body, content_type):
    http.add(CALLS[call][0], FakeHttpResponse(status, body, content_type, headers))


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("case", RESPONSES)
def test_a_block_response_is_classified_on_every_request_and_never_retried(fetcher, http, call, case):
    status, headers, body, content_type, kind = RESPONSES[case]
    serve(http, call, status, headers, body, content_type)

    with pytest.raises(BlockSignal) as caught:
        CALLS[call][1](fetcher)

    assert caught.value.kind is kind
    assert len(http.calls) == 1
    assert str(status) in caught.value.raw_message


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("case", NOT_BLOCKS)
def test_anything_else_is_a_fetch_error_with_the_raw_message_and_is_never_retried(fetcher, http, call, case):
    status, headers, body, content_type, expected = NOT_BLOCKS[case]
    serve(http, call, status, headers, body, content_type)

    with pytest.raises(FetchError) as caught:
        CALLS[call][1](fetcher)

    assert not isinstance(caught.value, BlockSignal)
    assert expected in caught.value.raw_message
    assert len(http.calls) == 1


@pytest.mark.parametrize("call", API_CALLS)
def test_a_200_with_status_fail_is_classified_too(fetcher, http, call):
    serve(http, call, 200, {}, json.dumps({"message": "feedback_required", "status": "fail"}), JSON)

    with pytest.raises(BlockSignal) as caught:
        CALLS[call][1](fetcher)

    assert caught.value.kind is SignalKind.ACTION_BLOCK
    assert len(http.calls) == 1


@pytest.mark.parametrize(
    ("body", "content_type", "expected"),
    [("<html>hello</html>", "text/html", "not JSON"), ("[1, 2]", JSON, "not a JSON object")],
)
@pytest.mark.parametrize("call", API_CALLS)
def test_a_200_that_is_not_a_json_object_is_a_fetch_error(fetcher, http, call, body, content_type, expected):
    serve(http, call, 200, {}, body, content_type)

    with pytest.raises(FetchError) as caught:
        CALLS[call][1](fetcher)

    assert expected in caught.value.raw_message
    assert len(http.calls) == 1


@pytest.mark.parametrize("call", CALLS)
def test_a_network_error_is_a_fetch_error_and_is_never_retried(fetcher, http, call):
    http.add(CALLS[call][0], ConnectTimeout("timed out"))

    with pytest.raises(FetchError) as caught:
        CALLS[call][1](fetcher)

    assert "ConnectTimeout" in caught.value.raw_message
    assert len(http.calls) == 1


def test_a_stated_wait_is_kept_on_the_signal():
    signal = classify(FakeHttpResponse(429, json.dumps({"message": "Please wait 2 hours.", "status": "fail"})))

    assert isinstance(signal, BlockSignal)
    assert signal.stated_wait == timedelta(hours=2)


def test_a_signal_without_a_stated_wait_has_none():
    signal = classify(FakeHttpResponse(429, "", "text/plain"))

    assert isinstance(signal, BlockSignal) and signal.stated_wait is None
    assert signal.raw_message == "HTTP 429 Too Many Requests"


def test_a_login_redirect_with_a_challenge_in_its_query_is_still_a_rejected_session():
    response = FakeHttpResponse(302, "", "text/html", {"Location": "https://www.instagram.com/accounts/login/?next=/challenge/"})

    assert classify(response).kind is SignalKind.SESSION_REJECTED


def test_a_login_redirect_with_the_verification_page_in_its_query_is_still_a_rejected_session():
    response = FakeHttpResponse(302, "", "text/html", {"Location": "https://www.instagram.com/accounts/login/?next=/auth_platform/"})

    assert classify(response).kind is SignalKind.SESSION_REJECTED


HOME_REDIRECTS = {
    "the absolute home page": "https://www.instagram.com/",
    "a relative home page": "/",
    "the home page with a query": "https://www.instagram.com/?x=1",
}


@pytest.mark.parametrize("location", HOME_REDIRECTS.values(), ids=HOME_REDIRECTS.keys())
def test_a_redirect_to_the_home_page_on_a_follower_request_is_a_withheld_list(fetcher, http, location):
    serve(http, "fetch_followers_page", 302, {"Location": location}, "", "text/html")

    with pytest.raises(BlockSignal) as caught:
        fetcher.fetch_followers_page(TARGET_ID, None, username="alice")

    assert caught.value.kind is SignalKind.RATE_LIMIT
    assert caught.value.withheld_list is True
    assert "302" in caught.value.raw_message and location in caught.value.raw_message
    assert len(http.calls) == 1


@pytest.mark.parametrize("call", ["get_profile", "check_session"])
def test_a_redirect_to_the_home_page_on_another_request_is_a_fetch_error(fetcher, http, call):
    serve(http, call, 302, {"Location": "https://www.instagram.com/"}, "", "text/html")

    with pytest.raises(FetchError) as caught:
        CALLS[call][1](fetcher)

    assert not isinstance(caught.value, BlockSignal)
    assert len(http.calls) == 1


@pytest.mark.parametrize(
    "headers",
    [
        {"Location": "http://192.168.0.1/"},
        {"Location": "https://example.com/"},
        {"Location": "https://www.instagram.com/explore/"},
        {},
    ],
    ids=["a captive portal", "another site", "another Instagram page", "no Location"],
)
def test_a_follower_request_redirect_that_is_not_the_home_page_is_a_fetch_error(fetcher, http, headers):
    serve(http, "fetch_followers_page", 302, headers, "", "text/html")

    with pytest.raises(FetchError) as caught:
        fetcher.fetch_followers_page(TARGET_ID, None, username="alice")

    assert not isinstance(caught.value, BlockSignal)
    assert len(http.calls) == 1


def test_only_a_withheld_list_signal_carries_the_flag(fetcher, http):
    serve(http, "fetch_followers_page", 429, {}, "", "text/plain")

    with pytest.raises(BlockSignal) as caught:
        fetcher.fetch_followers_page(TARGET_ID, None, username="alice")

    assert caught.value.withheld_list is False
