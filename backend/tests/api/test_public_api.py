import json
import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import MakeClient, local
from tirasvakti.logging import JsonFormatter
from tirasvakti.services.booking import BookingService


def booking_body(
    start: str | None = None, phone: str = "0555 111 22 33", **extra: Any
) -> dict[str, Any]:
    return {
        "service_id": 1,
        "barber_id": 1,
        "start": start or local(10),
        "name": "Ali Kaya",
        "phone": phone,
        **extra,
    }


def test_health_ok_and_unavailable(make_client: MakeClient) -> None:
    assert make_client().get("/api/health").json() == {"status": "ok"}
    down = make_client(db_ok=False).get("/api/health")
    assert down.status_code == 503
    assert down.json() == {"status": "unavailable"}


def test_shop_info(client: TestClient) -> None:
    assert client.get("/api/shop").json() == {
        "name": "Usta Berber",
        "address": "Fevzipaşa Cd. 12, Erzincan",
        "phone": "+904460000000",
        "demo": False,
    }


def test_lists_services_and_barbers(client: TestClient) -> None:
    assert client.get("/api/services").json() == [
        {
            "id": 1,
            "name_tr": "Saç kesimi",
            "name_en": "Haircut",
            "duration_min": 30,
            "price_try": 250,
        }
    ]
    assert client.get("/api/barbers").json() == [
        {"id": 1, "name": "Ahmet"},
        {"id": 2, "name": "Mehmet"},
    ]


def test_availability_returns_utc_starts(client: TestClient) -> None:
    body = client.get("/api/availability", params={"service_id": 1, "date": "2026-12-14"}).json()
    assert body["date"] == "2026-12-14"
    assert body["starts"][0] == "2026-12-14T06:00:00Z"
    one = client.get(
        "/api/availability", params={"service_id": 1, "date": "2026-12-14", "barber_id": 2}
    )
    assert one.json()["starts"] == body["starts"]


def test_create_view_cancel_flow(client: TestClient) -> None:
    created = client.post("/api/bookings", json=booking_body(start=local(12)))
    assert created.status_code == 201
    booking, token = created.json()["booking"], created.json()["cancel_token"]
    assert booking["start"] == "2026-12-14T09:00:00Z"
    assert booking["end"] == "2026-12-14T09:30:00Z"
    assert booking["status"] == "active"
    viewed = client.post(f"/api/bookings/{booking['id']}/view", json={"token": token})
    assert viewed.json() == {"booking": booking}
    cancelled = client.post(f"/api/bookings/{booking['id']}/cancel", json={"token": token})
    assert cancelled.json()["booking"]["status"] == "cancelled"
    for response in (created, viewed, cancelled):
        assert "Ali" not in response.text and "555" not in response.text


def test_errors_use_standard_shape(client: TestClient) -> None:
    client.post("/api/bookings", json=booking_body())
    taken = client.post("/api/bookings", json=booking_body(phone="0555 000 00 00"))
    assert taken.status_code == 409
    assert taken.json()["error"] == "slot_unavailable"
    assert taken.json()["message"]
    other = "00000000-0000-0000-0000-000000000000"
    missing = client.post(f"/api/bookings/{other}/view", json={"token": "x"})
    assert (missing.status_code, missing.json()["error"]) == (404, "not_found")
    unknown = client.get("/api/availability", params={"service_id": 9, "date": "2026-12-14"})
    assert (unknown.status_code, unknown.json()["error"]) == (404, "not_found")
    no_route = client.get("/api/nothing")
    assert (no_route.status_code, no_route.json()["error"]) == (404, "not_found")
    late = client.post(
        "/api/bookings", json=booking_body(start=local(9, 30), phone="0555 000 00 01")
    )
    token, booking_id = late.json()["cancel_token"], late.json()["booking"]["id"]
    closed = client.post(f"/api/bookings/{booking_id}/cancel", json={"token": token})
    assert (closed.status_code, closed.json()["error"]) == (409, "cancel_window_closed")


@pytest.mark.parametrize(
    ("body", "raw"),
    [
        (None, "{not json"),
        (booking_body(start="2026-12-14T10:00:00"), None),
        (booking_body(phone="0312 111 22 33"), None),
        (booking_body(name="A"), None),
        ({"service_id": 1}, None),
    ],
)
def test_bad_body_is_invalid_input(client: TestClient, body: Any, raw: str | None) -> None:
    if raw is None:
        response = client.post("/api/bookings", json=body)
    else:
        response = client.post(
            "/api/bookings", content=raw, headers={"content-type": "application/json"}
        )
    assert response.status_code == 422
    assert response.json()["error"] == "invalid_input"
    assert response.json()["message"]


def test_booking_rate_limit(client: TestClient) -> None:
    for minute in range(0, 150, 15):
        start = local(10 + minute // 60, minute % 60)
        client.post(
            "/api/bookings",
            json=booking_body(start=start, phone="0555 111 22 3" + str(minute // 15)),
        )
    blocked = client.post("/api/bookings", json=booking_body(start=local(15)))
    assert (blocked.status_code, blocked.json()["error"]) == (429, "rate_limited")
    assert client.get("/api/services").status_code == 200


def test_forwarded_for_trusted_only_from_proxy(make_client: MakeClient) -> None:
    for trusted, expect_last in ((frozenset(), 429), (frozenset({"testclient"}), 201)):
        client = make_client(trusted_proxies=trusted)
        for n in range(10):
            # The proxy appends the real address; anything before it is client-written.
            ip = f"6.6.6.6, 10.0.0.{n}"
            client.post(
                "/api/bookings", json=booking_body(start=local(15)), headers={"x-forwarded-for": ip}
            )
        last = client.post(
            "/api/bookings",
            json=booking_body(start=local(16), phone="0555 999 99 99"),
            headers={"x-forwarded-for": "6.6.6.6, 10.0.0.99"},
        )
        assert last.status_code == expect_last


def test_unexpected_error_is_500_in_standard_shape(
    make_client: MakeClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = BookingService(lambda: None, lambda: None)  # type: ignore[arg-type, return-value]
    response = make_client(service=service).get("/api/services")
    assert response.status_code == 500
    assert response.json()["error"] == "internal_error"


def test_request_log_line_is_json_without_personal_data(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="tirasvakti.request"):
        client.post("/api/bookings", json=booking_body())
    record = next(r for r in caplog.records if r.name == "tirasvakti.request")
    line = JsonFormatter().format(record)
    data = json.loads(line)
    assert data["method"] == "POST"
    assert data["path"] == "/api/bookings"
    assert data["status"] == 201
    assert isinstance(data["duration_ms"], float)
    assert "555" not in line and "Ali" not in line


def test_created_booking_is_not_cached_and_barber_is_optional(client: TestClient) -> None:
    body = booking_body()
    del body["barber_id"]
    created = client.post("/api/bookings", json=body)
    assert created.status_code == 201
    assert created.headers["cache-control"] == "no-store"
