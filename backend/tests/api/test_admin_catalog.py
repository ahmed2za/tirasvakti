from fastapi.testclient import TestClient

from tests.api.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, local


def signed_in(client: TestClient) -> TestClient:
    response = client.post(
        "/api/admin/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    client.cookies.set("tv_session", response.cookies["tv_session"])
    return client


def test_catalog_needs_a_session(client: TestClient) -> None:
    for path in ("/api/admin/barbers", "/api/admin/services", "/api/admin/closed-days"):
        assert client.get(path).status_code == 401


def test_barbers_and_services(client: TestClient) -> None:
    signed_in(client)
    assert len(client.get("/api/admin/barbers").json()) == 3
    added = client.post("/api/admin/barbers", json={"name": "Can"})
    assert added.status_code == 201
    assert added.json() == {"id": 4, "name": "Can", "is_active": True, "position": 3}
    patched = client.patch("/api/admin/barbers/4", json={"is_active": False})
    assert patched.json()["is_active"] is False
    service = client.post(
        "/api/admin/services",
        json={"name_tr": "Sakal", "name_en": "Beard", "duration_min": 15, "price_try": 150},
    )
    assert service.status_code == 201
    assert (
        client.patch(f"/api/admin/services/{service.json()['id']}", json={"price_try": 200}).json()[
            "price_try"
        ]
        == 200
    )
    assert len(client.get("/api/admin/services").json()) == 3


def test_hours_and_closed_days(client: TestClient) -> None:
    signed_in(client)
    week = {"days": [{"weekday": 0, "opens_at": "10:00:00", "closes_at": "16:00:00"}]}
    assert client.put("/api/admin/barbers/1/hours", json=week).status_code == 200
    assert client.get("/api/admin/barbers/1/hours").json() == week
    bad = client.put(
        "/api/admin/barbers/1/hours",
        json={"days": [{"weekday": 0, "opens_at": "10:00:00", "closes_at": "10:00:00"}]},
    )
    assert bad.status_code == 422
    added = client.post("/api/admin/closed-days", json={"day": "2026-12-25", "note": "Bayram"})
    assert added.status_code == 201
    assert client.get("/api/admin/closed-days").json() == [{"day": "2026-12-25", "note": "Bayram"}]
    assert client.delete("/api/admin/closed-days/2026-12-25").status_code == 204
    assert client.delete("/api/admin/closed-days/2026-12-25").status_code == 404


def test_conflict_lists_the_bookings(client: TestClient) -> None:
    booked = client.post(
        "/api/bookings",
        json={
            "service_id": 1,
            "barber_id": 1,
            "start": local(10),
            "name": "Ali Kaya",
            "phone": "05551112233",
        },
    ).json()["booking"]
    signed_in(client)
    response = client.patch("/api/admin/barbers/1", json={"is_active": False})
    assert response.status_code == 409
    body = response.json()
    assert body["error"] == "conflicting_bookings"
    assert body["bookings"] == [
        {"id": booked["id"], "barber_id": 1, "start": booked["start"], "end": booked["end"]}
    ]


def test_weekday_twice_is_invalid(client: TestClient) -> None:
    signed_in(client)
    day = {"weekday": 2, "opens_at": "09:00:00", "closes_at": "12:00:00"}
    response = client.put("/api/admin/barbers/1/hours", json={"days": [day, day]})
    assert (response.status_code, response.json()["error"]) == (422, "invalid_input")
