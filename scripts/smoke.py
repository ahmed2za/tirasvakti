"""End-to-end check of the compose stack: a real booking goes through nginx, the api and PostgreSQL.

Usage: python scripts/smoke.py [base_url]
COMPOSE holds the compose command for the running stack (default: "docker compose").
Needs COOKIE_SECURE=false in the stack, because it talks plain http.
"""

import json
import os
import secrets
import shlex
import subprocess
import sys
import time
from datetime import date, timedelta
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
COMPOSE = shlex.split(os.environ.get("COMPOSE", "docker compose"))
opener = build_opener(HTTPCookieProcessor(CookieJar()))


def call(method: str, path: str, body: object = None) -> tuple[int, dict[str, str], bytes]:
    data = None if body is None else json.dumps(body).encode()
    request = Request(BASE + path, data=data, method=method)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with opener.open(request, timeout=10) as response:
            return response.status, dict(response.headers), response.read()
    except HTTPError as error:
        return error.code, dict(error.headers), error.read()


def expect(status: int, method: str, path: str, body: object = None) -> object:
    got, _, raw = call(method, path, body)
    if got != status:
        sys.exit(f"{method} {path}: expected {status}, got {got}: {raw[:300]!r}")
    return json.loads(raw) if raw else None


def wait_for_health() -> None:
    for _ in range(60):
        try:
            if call("GET", "/api/health")[0] == 200:
                return
        except URLError:
            pass
        time.sleep(1)
    sys.exit("the stack never became healthy")


def main() -> None:
    wait_for_health()

    status, headers, page = call("GET", "/r/0b8f2c3e-9a1d-4c5e-8f00-1234567890ab")
    if status != 200 or b'id="root"' not in page:
        sys.exit("an app route did not serve index.html")
    if "frame-ancestors 'none'" not in headers.get("Content-Security-Policy", ""):
        sys.exit("the security headers are missing")

    email, password = "smoke@example.com", secrets.token_urlsafe(18)
    subprocess.run(
        [*COMPOSE, "exec", "-T", "api", "python", "-m", "tirasvakti.cli", "create-owner", email],
        # Bytes: text mode on Windows would send \r\n and the \r would end up in the password.
        input=f"{password}\n{password}\n".encode(),
        check=True,
        capture_output=True,
    )
    expect(204, "POST", "/api/admin/login", {"email": email, "password": password})
    barber = expect(201, "POST", "/api/admin/barbers", {"name": "Ahmet Usta"})
    service = expect(
        201,
        "POST",
        "/api/admin/services",
        {"name_tr": "Saç kesimi", "name_en": "Haircut", "duration_min": 30, "price_try": 250},
    )
    assert isinstance(barber, dict) and isinstance(service, dict)
    week = [{"weekday": d, "opens_at": "09:00", "closes_at": "18:00"} for d in range(7)]
    expect(200, "PUT", f"/api/admin/barbers/{barber['id']}/hours", {"days": week})

    # Tomorrow is always open and never in the past, whatever the time in Istanbul.
    day = (date.today() + timedelta(days=1)).isoformat()
    query = f"service_id={service['id']}&barber_id={barber['id']}&date={day}"
    slots = expect(200, "GET", f"/api/availability?{query}")
    assert isinstance(slots, dict) and slots["starts"], "no free times"
    booking = {
        "service_id": service["id"],
        "barber_id": barber["id"],
        "start": slots["starts"][0],
        "name": "Smoke Test",
        "phone": "05551112233",
    }
    created = expect(201, "POST", "/api/bookings", booking)
    expect(409, "POST", "/api/bookings", {**booking, "phone": "05559998877"})
    assert isinstance(created, dict)
    booking_id, token = created["booking"]["id"], created["cancel_token"]
    expect(200, "POST", f"/api/bookings/{booking_id}/view", {"token": token})
    print(f"smoke ok: booked {slots['starts'][0]} through {BASE}")


if __name__ == "__main__":
    main()
