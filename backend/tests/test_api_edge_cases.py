"""Edge cases for the API: sign-in token expiry, page limits, hostile input.

Adds to test_auth.py and test_api_limits.py. Those check that a token can be
too old and that the page size has a cap; this file checks the edges around
them: a token a minute inside or outside its lifetime, a token no one signed
with the current secret, offsets too big for the database, and filter values
that look like SQL.
"""
import time

import pytest
from itsdangerous import URLSafeSerializer
from itsdangerous.timed import TimestampSigner

from app import auth
from app.api.routes.resources import MAX_OFFSET
from app.config import settings

PASSWORD = "test-password"
ATTACK = "'; DROP TABLE resources; --"


def _payload(**over):
    base = {
        "link": "https://example.com/lesson",
        "title": "Example Lesson",
        "description": "A lesson for testing",
        "subject": "Math",
        "grade_band": "3-5",
        "resource_type": "lesson plan",
        "cost": "free",
        "source_site": "Example",
        "udl_principles": ["representation"],
    }
    base.update(over)
    return base


def _add(client, n, **over):
    """Create n distinct resources; returns their ids."""
    ids = []
    for i in range(n):
        body = _payload(link=f"https://edge{i}-{over.get('subject', 'Math')}.com", title=f"Edge item {i:03d}", **over)
        resp = client.post("/api/resources", json=body)
        assert resp.status_code == 201, resp.text
        ids.append(resp.json()["id"])
    return ids


def _token_aged(monkeypatch, seconds):
    """A real, correctly signed token whose signed time is `seconds` ago."""
    with monkeypatch.context() as m:
        m.setattr(TimestampSigner, "get_timestamp", lambda self: int(time.time()) - seconds)
        return auth.issue_cookie_value()


@pytest.fixture
def gated(client, monkeypatch):
    monkeypatch.setattr(settings, "admin_password", PASSWORD)
    return client


# --- auth token expiry -------------------------------------------------------


def test_token_a_minute_inside_its_lifetime_is_accepted(monkeypatch, gated):
    assert auth._cookie_is_valid(_token_aged(monkeypatch, auth.SESSION_MAX_AGE - 60)) is True


def test_token_a_minute_past_its_lifetime_is_refused(monkeypatch, gated):
    assert auth._cookie_is_valid(_token_aged(monkeypatch, auth.SESSION_MAX_AGE + 60)) is False


@pytest.mark.parametrize("method, path", [("get", "/api/resources"), ("post", "/api/resources"), ("get", "/api/stats")])
def test_expired_token_is_refused_on_read_and_write_routes(monkeypatch, gated, method, path):
    gated.cookies.set(auth.COOKIE_NAME, _token_aged(monkeypatch, auth.SESSION_MAX_AGE + 60))
    kwargs = {"json": _payload()} if method == "post" else {}
    resp = getattr(gated, method)(path, **kwargs)
    assert resp.status_code == 401
    assert resp.json() == {"detail": "Authentication required"}


@pytest.mark.parametrize("path", ["/api/health", "/api/auth-status"])
def test_open_paths_still_answer_with_an_expired_token(monkeypatch, gated, path):
    gated.cookies.set(auth.COOKIE_NAME, _token_aged(monkeypatch, auth.SESSION_MAX_AGE + 60))
    assert gated.get(path).status_code == 200


def test_signing_in_again_replaces_an_expired_token(monkeypatch, gated):
    assert gated.post("/api/login", json={"password": PASSWORD}).status_code == 200
    assert gated.get("/api/resources").status_code == 200
    # Age the real cookie in the client's own jar, as a browser holding an old one would.
    stale = _token_aged(monkeypatch, auth.SESSION_MAX_AGE + 60)
    jar = [c for c in gated.cookies.jar if c.name == auth.COOKIE_NAME]
    assert len(jar) == 1
    jar[0].value = stale
    assert gated.get("/api/resources").status_code == 401
    assert gated.post("/api/login", json={"password": PASSWORD}).status_code == 200
    assert gated.get("/api/resources").status_code == 200


def test_logout_ends_the_session(gated):
    assert gated.post("/api/login", json={"password": PASSWORD}).status_code == 200
    assert gated.get("/api/resources").status_code == 200
    out = gated.post("/api/logout")
    assert "Max-Age=0" in out.headers["set-cookie"]
    assert gated.get("/api/resources").status_code == 401


def test_changing_the_session_secret_signs_everyone_out(monkeypatch, gated):
    monkeypatch.setattr(settings, "admin_session_secret", "first-secret")
    token = auth.issue_cookie_value()
    assert auth._cookie_is_valid(token) is True
    monkeypatch.setattr(settings, "admin_session_secret", "second-secret")
    assert auth._cookie_is_valid(token) is False


def test_token_signed_without_a_timestamp_is_refused(gated):
    # The format used before tokens carried a signed time. It must not slip through.
    secret = settings.admin_session_secret or settings.admin_password
    legacy = URLSafeSerializer(secret, salt="almanac-auth").dumps({"ok": True})
    assert auth._cookie_is_valid(legacy) is False


def test_token_that_does_not_say_ok_is_refused(gated):
    token = auth._serializer().dumps({"ok": False})
    assert auth._cookie_is_valid(token) is False
    assert auth._cookie_is_valid(auth._serializer().dumps({})) is False


@pytest.mark.parametrize("junk", ["", "garbage", "a.b.c", "....", "x" * 4000, "ünïcode-tøken", "💥"])
def test_junk_cookie_values_are_refused_without_crashing(gated, junk):
    assert auth._cookie_is_valid(junk) is False
    assert auth._cookie_is_valid(None) is False


@pytest.mark.parametrize("junk", ["garbage", "a.b.c", "x" * 4000])
def test_junk_cookie_gets_401_from_the_api(gated, junk):
    gated.cookies.set(auth.COOKIE_NAME, junk)
    assert gated.get("/api/resources").status_code == 401


# --- pagination limits -------------------------------------------------------


@pytest.mark.parametrize("limit", [1, 200])
def test_limit_boundaries_that_are_allowed(client, limit):
    assert client.get("/api/resources", params={"limit": limit}).status_code == 200


@pytest.mark.parametrize("limit", [-1, 0, 201, 10_000])
def test_limit_boundaries_that_are_refused(client, limit):
    assert client.get("/api/resources", params={"limit": limit}).status_code == 422


@pytest.mark.parametrize("name", ["limit", "offset"])
@pytest.mark.parametrize("value", ["abc", "1.5", "", "1e3", "--1"])
def test_page_values_that_are_not_whole_numbers_are_refused(client, name, value):
    assert client.get("/api/resources", params={name: value}).status_code == 422


def test_default_page_is_sixty_items_and_total_counts_the_rest(client):
    _add(client, 61)
    body = client.get("/api/resources").json()
    assert len(body["items"]) == 60
    assert body["total"] == 61


def test_limit_one_returns_one_item_but_total_counts_all(client):
    _add(client, 3)
    body = client.get("/api/resources", params={"limit": 1}).json()
    assert len(body["items"]) == 1
    assert body["total"] == 3


def test_offset_equal_to_total_is_empty_and_one_before_it_is_the_last_item(client):
    _add(client, 3)
    at_end = client.get("/api/resources", params={"offset": 3}).json()
    assert at_end["items"] == [] and at_end["total"] == 3
    last = client.get("/api/resources", params={"offset": 2, "limit": 5}).json()
    assert len(last["items"]) == 1


def test_total_follows_the_filter_not_the_page(client):
    _add(client, 3, subject="Math")
    _add(client, 2, subject="Science")
    first = client.get("/api/resources", params={"subject": "Math", "limit": 2}).json()
    second = client.get("/api/resources", params={"subject": "Math", "limit": 2, "offset": 2}).json()
    assert first["total"] == second["total"] == 3
    assert (len(first["items"]), len(second["items"])) == (2, 1)
    assert {i["subject"] for i in first["items"] + second["items"]} == {"Math"}


def test_title_sort_stays_in_order_across_pages(client):
    # "title_asc" is the real key; the default (newest first) would give the reverse.
    _add(client, 5)
    titles = []
    for offset in (0, 2, 4):
        page = client.get("/api/resources", params={"sort": "title_asc", "limit": 2, "offset": offset}).json()
        titles += [i["title"] for i in page["items"]]
    assert titles == sorted(titles) and len(titles) == 5


def test_search_pages_obey_limit_and_offset(client):
    _add(client, 4)
    page = client.get("/api/resources", params={"q": "edge", "limit": 3}).json()
    assert len(page["items"]) == 3 and page["total"] == 4
    past = client.get("/api/resources", params={"q": "edge", "offset": 50}).json()
    assert past["items"] == [] and past["total"] == 4


def test_offset_at_the_cap_is_allowed(client):
    resp = client.get("/api/resources", params={"offset": MAX_OFFSET})
    assert resp.status_code == 200
    assert resp.json()["items"] == []


@pytest.mark.parametrize("offset", [MAX_OFFSET + 1, 2**31, 2**63 - 1, 2**63, 10**30])
def test_offset_over_the_cap_is_refused_not_a_crash(client, offset):
    # 2**63 and up used to raise OverflowError inside SQLite and come back as a 500.
    assert client.get("/api/resources", params={"offset": offset}).status_code == 422
    assert client.get("/api/resources", params={"offset": offset, "q": "edge"}).status_code == 422


# --- query sanitization ------------------------------------------------------

FILTERS = [
    "subject", "grade_band", "resource_type", "scope", "publisher", "granularity",
    "cost", "source_site", "udl", "tag", "standard", "audience", "credit_type",
]
FILTER_ATTACKS = [ATTACK, "x' OR '1'='1", "%", "_", "Ma%", "x\x00y"]


@pytest.mark.parametrize("name", FILTERS)
def test_attack_text_in_a_filter_matches_nothing_and_harms_nothing(client, name):
    _add(client, 2)
    for attack in FILTER_ATTACKS:
        resp = client.get("/api/resources", params={name: attack})
        assert resp.status_code == 200, (name, attack)
        assert resp.json()["total"] == 0, (name, attack)
    assert client.get("/api/resources").json()["total"] == 2


@pytest.mark.parametrize("sort", [ATTACK, "bogus", "TITLE; --", "title desc"])
def test_unknown_sort_falls_back_to_the_default_order(client, sort):
    _add(client, 3)
    default = [i["id"] for i in client.get("/api/resources").json()["items"]]
    resp = client.get("/api/resources", params={"sort": sort})
    assert resp.status_code == 200
    assert [i["id"] for i in resp.json()["items"]] == default
    assert client.get("/api/resources").json()["total"] == 3


@pytest.mark.parametrize("name", ["age", "duration_min", "duration_max"])
@pytest.mark.parametrize("value", ["x", "1;DROP", "1.5", ATTACK])
def test_number_filters_refuse_text(client, name, value):
    assert client.get("/api/resources", params={name: value}).status_code == 422


def test_ids_filter_ignores_bad_entries_and_keeps_good_ones(client):
    first, second, _third = _add(client, 3)
    got = lambda ids: sorted(i["id"] for i in client.get("/api/resources", params={"ids": ids}).json()["items"])
    assert got(f"{first},abc,{second}") == sorted([first, second])
    assert got(f"{first};DROP TABLE resources") == []
    assert got("abc,,;") == []
    assert len(client.get("/api/resources", params={"ids": ""}).json()["items"]) == 3


def test_ids_too_big_for_the_database_match_nothing_instead_of_crashing(client):
    # int("9" * 40) used to reach SQLite and raise OverflowError (a 500).
    keep, *_ = _add(client, 2)
    huge = "9" * 40
    assert client.get("/api/resources", params={"ids": huge}).json()["total"] == 0
    mixed = client.get("/api/resources", params={"ids": f"{keep},{huge},-{huge}"}).json()
    assert [i["id"] for i in mixed["items"]] == [keep]


@pytest.mark.parametrize(
    "text",
    ["a" * 10_000, "word " * 3_000, "🍎 مرحبا 数学", "\t\n\r", "fractions\r\nlesson", "<script>alert(1)</script>", "\\", "(" * 500],
)
def test_odd_search_text_never_errors(client, text):
    _add(client, 1)
    resp = client.get("/api/resources", params={"q": text})
    assert resp.status_code == 200, repr(text[:30])
    assert isinstance(resp.json()["items"], list)


# --- numbers too big for the database ----------------------------------------
# SQLite integers stop at 2**63 - 1. A bigger id or number used to raise
# OverflowError inside the driver and come back as a 500.

INT64_MAX = 2**63 - 1
INT64_MIN = -(2**63)
TOO_BIG = [str(INT64_MAX + 1), str(INT64_MIN - 1), str(10**30), "-" + str(10**30)]
ID_ROUTES = [
    ("get", "/api/resources/{}"),
    ("put", "/api/resources/{}"),
    ("delete", "/api/resources/{}"),
    ("post", "/api/resources/{}/visit"),
]


def _call(client, method, path, **kw):
    if method == "put":
        kw["json"] = {"title": "Changed"}
    return getattr(client, method)(path, **kw)


@pytest.mark.parametrize("method, path", ID_ROUTES)
@pytest.mark.parametrize("rid", TOO_BIG)
def test_resource_id_too_big_for_the_database_is_refused_not_a_crash(client, method, path, rid):
    _add(client, 1)
    assert _call(client, method, path.format(rid)).status_code == 422
    assert client.get("/api/resources").json()["total"] == 1


@pytest.mark.parametrize("method, path", ID_ROUTES)
@pytest.mark.parametrize("rid", [str(INT64_MAX), str(INT64_MIN), "0", "-1"])
def test_resource_id_at_the_database_limits_is_a_plain_not_found(client, method, path, rid):
    _add(client, 1)
    assert _call(client, method, path.format(rid)).status_code == 404


@pytest.mark.parametrize("path", ["/api/resources", "/api/udl-coverage"])
@pytest.mark.parametrize("name", ["age", "duration_min", "duration_max"])
@pytest.mark.parametrize("value", TOO_BIG)
def test_number_filter_too_big_for_the_database_is_refused_not_a_crash(client, path, name, value):
    assert client.get(path, params={name: value}).status_code == 422


@pytest.mark.parametrize("path", ["/api/resources", "/api/udl-coverage"])
@pytest.mark.parametrize("name", ["age", "duration_min", "duration_max"])
@pytest.mark.parametrize("value", [str(INT64_MAX), str(INT64_MIN), "0", "-1"])
def test_number_filter_at_the_database_limits_still_answers(client, path, name, value):
    _add(client, 2)
    assert client.get(path, params={name: value}).status_code == 200


# --- the other routes that take the same filters -------------------------------

COVERAGE_FILTERS = [
    "subject", "grade_band", "tag", "audience", "cost", "scope",
    "resource_type", "granularity", "standard",
]


@pytest.mark.parametrize("name", COVERAGE_FILTERS)
def test_attack_text_in_a_coverage_filter_matches_nothing_and_harms_nothing(client, name):
    _add(client, 2)
    for attack in FILTER_ATTACKS:
        resp = client.get("/api/udl-coverage", params={name: attack})
        assert resp.status_code == 200, (name, attack)
        assert resp.json()["total"] == 0, (name, attack)
    assert client.get("/api/resources").json()["total"] == 2


@pytest.mark.parametrize(
    "text", [ATTACK, "a" * 10_000, "(" * 500, '"', "*", "NEAR(", "-", "🍎 مرحبا 数学", "<script>alert(1)</script>"]
)
def test_odd_search_text_never_errors_on_coverage(client, text):
    _add(client, 1)
    resp = client.get("/api/udl-coverage", params={"q": text})
    assert resp.status_code == 200, repr(text[:30])
    assert resp.json()["total"] >= 0


def test_coverage_ids_filter_ignores_bad_entries_and_huge_ids(client):
    keep, *_ = _add(client, 2)
    assert client.get("/api/udl-coverage", params={"ids": f"{keep},abc,{'9' * 40}"}).json()["total"] == 1
    assert client.get("/api/udl-coverage", params={"ids": f"{keep};DROP TABLE resources"}).json()["total"] == 0


@pytest.mark.parametrize("name", ["subject", "tag", "cost", "audience"])
def test_attack_text_in_a_random_filter_finds_nothing_and_harms_nothing(client, name):
    _add(client, 2)
    for attack in FILTER_ATTACKS:
        assert client.get("/api/resources/random", params={name: attack}).status_code == 404, (name, attack)
    assert client.get("/api/resources").json()["total"] == 2
