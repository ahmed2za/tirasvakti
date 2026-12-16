# tirasvakti

An appointment booking app for a single barber shop. Customers open the page on their phone, pick a service, a barber and a free time, and leave their name and phone number. The owner gets a dashboard for barbers, services, working hours and the day's bookings. The app is in Turkish and English, and all times are Europe/Istanbul.

The backend is Python with FastAPI and PostgreSQL, and the frontend will be React with TypeScript. The public booking API works today; the owner dashboard and the web pages come next.

Two people cannot book the same barber at the same time even if they press the button in the same millisecond: PostgreSQL refuses overlapping bookings with an exclusion constraint, and the API turns that into a 409.

## Running the backend

```sh
cp .env.example .env          # then set a real password
docker compose up -d db
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn tirasvakti.container:create_app_from_env --factory --host 127.0.0.1 --port 8000
```

The owner's account can only be created from the command line; the password is asked twice and must be at least 12 characters:

```sh
uv run python -m tirasvakti.cli create-owner owner@example.com
```

Customer names and phone numbers are kept for 30 days after the appointment and then erased (KVKK). Run this once a day, from cron or a systemd timer:

```sh
uv run python -m tirasvakti.cli purge-personal-data
```

The app reads its settings from the environment (`DATABASE_URL`, `SHOP_NAME`, `SHOP_ADDRESS`, `SHOP_PHONE`, `TRUSTED_PROXIES`, `COOKIE_SECURE`); `.env.example` lists them. `GET http://127.0.0.1:8000/api/health` returns `{"status": "ok"}` when the database answers and 503 when it does not.

Checks: `uv run ruff check .`, `uv run mypy`, `uv run pytest`. Integration tests run against PostgreSQL when `TEST_DATABASE_URL` is set and are skipped otherwise.

## Running the web app

The web app lives in `web/` (React, TypeScript, Vite). With the API running on port 8000:

```sh
cd web
npm ci
npm run dev
```

Vite serves it on http://127.0.0.1:5173 and forwards `/api` to the backend. `npm test` runs the tests with coverage, and `npm run lint` and `npm run typecheck` run the static checks.

## API

| Method | Path | |
|---|---|---|
| GET | `/api/shop` | name, address and phone of the shop |
| GET | `/api/services`, `/api/barbers` | active services and barbers |
| GET | `/api/availability?service_id=&date=&barber_id=` | free start times in UTC; without `barber_id`, any barber |
| POST | `/api/bookings` | book; the answer holds a `cancel_token` that is shown only once |
| POST | `/api/bookings/{id}/view`, `/cancel` | with `{"token": ...}`; cancelling closes 2 hours before the start |

Errors look like `{"error": "slot_unavailable", "message": "..."}`. Responses never include the customer's name or phone number.

## License

MIT
