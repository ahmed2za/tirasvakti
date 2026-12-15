from fastapi.testclient import TestClient

from tests.api.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, local


def signed_in(client: TestClient) -> TestClient:
    body = {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    client.cookies.set(
        "tv_session", client.post("/api/admin/login", json=body).cookies["tv_session"]
    )
    return client


def test_bookings_need_a_session(client: TestClient) -> None:
    assert client.get("/api/admin/bookings", params={"date": "2026-12-14"}).status_code == 401


def test_owner_sees_names_and_can_add_and_cancel(client: TestClient) -> None:
    client.post(
        "/api/bookings",
        json={"service_id": 1, "start": local(10), "name": "Ali Kaya", "phone": "05551112233"},
    )
    signed_in(client)
    block = client.post(
        "/api/admin/bookings",
        json={"barber_id": 1, "start": local(13), "kind": "block", "minutes": 30, "note": "Mola"},
    )
    assert block.status_code == 201
    assert block.json()["note"] == "Mola"
    day = client.get("/api/admin/bookings", params={"date": "2026-12-14"})
    assert day.headers["cache-control"] == "no-store"
    rows = day.json()
    assert [r["kind"] for r in rows] == ["customer", "block"]
    assert rows[0]["customer_name"] == "Ali Kaya"
    assert rows[0]["customer_phone"] == "+905551112233"
    assert rows[0]["source"] == "web"
    cancelled = client.post(f"/api/admin/bookings/{rows[0]['id']}/cancel", json={})
    assert cancelled.json()["status"] == "cancelled"


def test_overlapping_block_is_409(client: TestClient) -> None:
    signed_in(client)
    body = {"barber_id": 1, "start": local(13), "kind": "block", "minutes": 30}
    assert client.post("/api/admin/bookings", json=body).status_code == 201
    again = client.post("/api/admin/bookings", json=body)
    assert (again.status_code, again.json()["error"]) == (409, "slot_unavailable")
