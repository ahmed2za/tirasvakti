from fastapi.testclient import TestClient

from tests.api.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, MakeClient


def login(client: TestClient, password: str = ADMIN_PASSWORD, ip: str = "testclient") -> int:
    response = client.post("/api/admin/login", json={"email": ADMIN_EMAIL, "password": password})
    return response.status_code


def test_login_sets_a_strict_cookie_and_me_works(client: TestClient) -> None:
    assert client.get("/api/admin/me").json()["error"] == "unauthorized"
    response = client.post(
        "/api/admin/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 204
    cookie = response.headers["set-cookie"].lower()
    for flag in ("httponly", "samesite=strict", "path=/api/admin", "secure", "max-age=604800"):
        assert flag in cookie
    client.cookies.set("tv_session", response.cookies["tv_session"])
    me = client.get("/api/admin/me")
    assert me.json() == {"email": ADMIN_EMAIL}


def test_wrong_password_is_401(client: TestClient) -> None:
    response = client.post(
        "/api/admin/login", json={"email": ADMIN_EMAIL, "password": "nope nope nope"}
    )
    assert (response.status_code, response.json()["error"]) == (401, "invalid_credentials")


def test_logout_clears_cookie_and_session(client: TestClient) -> None:
    token = client.post(
        "/api/admin/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    ).cookies["tv_session"]
    client.cookies.set("tv_session", token)
    out = client.post("/api/admin/logout", json={})
    assert out.status_code == 204
    assert 'tv_session=""' in out.headers["set-cookie"]
    client.cookies.set("tv_session", token)  # replaying the old cookie must not work
    me = client.get("/api/admin/me")
    assert me.status_code == 401


def test_sixth_failure_from_one_ip_is_blocked(make_client: MakeClient) -> None:
    client = make_client(trusted_proxies=frozenset({"testclient"}))
    attacker = {"x-forwarded-for": "6.6.6.6"}
    for _ in range(5):
        r = client.post(
            "/api/admin/login",
            json={"email": ADMIN_EMAIL, "password": "guess guess"},
            headers=attacker,
        )
        assert r.status_code == 401
    blocked = client.post(
        "/api/admin/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        headers=attacker,
    )
    assert (blocked.status_code, blocked.json()["error"]) == (429, "rate_limited")
    owner = client.post(
        "/api/admin/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        headers={"x-forwarded-for": "10.0.0.7"},
    )
    assert owner.status_code == 204


def test_successful_logins_do_not_count(client: TestClient) -> None:
    for _ in range(8):
        assert login(client) == 204


def test_admin_changes_must_be_json(client: TestClient) -> None:
    response = client.post(
        "/api/admin/login", data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert (response.status_code, response.json()["error"]) == (415, "unsupported_media_type")


def test_insecure_cookie_only_when_configured(make_client: MakeClient) -> None:
    client = make_client(cookie_secure=False)
    response = client.post(
        "/api/admin/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert "secure" not in response.headers["set-cookie"].lower()


def test_parallel_failures_cannot_pass_the_limit(make_client: MakeClient) -> None:
    from concurrent.futures import ThreadPoolExecutor

    client = make_client()
    body = {"email": ADMIN_EMAIL, "password": "guess guess"}
    with ThreadPoolExecutor(max_workers=12) as pool:
        codes = list(
            pool.map(lambda _: client.post("/api/admin/login", json=body).status_code, range(12))
        )
    assert codes.count(401) == 5
    assert codes.count(429) == 7


def test_auth_answers_are_not_cached(client: TestClient) -> None:
    response = client.post(
        "/api/admin/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert response.headers["cache-control"] == "no-store"


def get_token(client: TestClient, password: str = ADMIN_PASSWORD) -> tuple[int, dict[str, str]]:
    response = client.post("/api/admin/tokens", json={"email": ADMIN_EMAIL, "password": password})
    return response.status_code, response.json()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_tokens_returns_token_that_works_as_bearer(client: TestClient) -> None:
    status, body = get_token(client)
    assert status == 200
    assert "tv_session" not in client.cookies
    token = body["token"]
    me = client.get("/api/admin/me", headers=bearer(token))
    assert me.json() == {"email": ADMIN_EMAIL}


def test_tokens_wrong_password_401_invalid_credentials(client: TestClient) -> None:
    status, body = get_token(client, "nope nope nope")
    assert (status, body["error"]) == (401, "invalid_credentials")


def test_tokens_rate_limited_shares_login_limit(client: TestClient) -> None:
    for _ in range(5):
        assert login(client, "guess guess") == 401
    status, body = get_token(client)
    assert (status, body["error"]) == (429, "rate_limited")


def test_bearer_wins_over_cookie(client: TestClient) -> None:
    cookie = client.post(
        "/api/admin/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    ).cookies["tv_session"]
    client.cookies.set("tv_session", cookie)
    me = client.get("/api/admin/me", headers=bearer("not-a-real-token"))
    assert (me.status_code, me.json()["error"]) == (401, "unauthorized")


def test_bad_bearer_401_unauthorized(client: TestClient) -> None:
    for header in ("Bearer not-a-real-token", "Bearer ", "Basic abc"):
        me = client.get("/api/admin/bookings?date=2026-12-14", headers={"Authorization": header})
        assert (me.status_code, me.json()["error"]) == (401, "unauthorized")


def test_logout_with_bearer_deletes_session(client: TestClient) -> None:
    token = get_token(client)[1]["token"]
    out = client.post("/api/admin/logout", json={}, headers=bearer(token))
    assert out.status_code == 204
    assert client.get("/api/admin/me", headers=bearer(token)).status_code == 401


def test_tokens_requires_json(client: TestClient) -> None:
    response = client.post(
        "/api/admin/tokens", data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert (response.status_code, response.json()["error"]) == (415, "unsupported_media_type")
