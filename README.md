# tirasvakti

Appointment booking for one barber shop in Erzincan. A customer opens the page on their phone, picks a service, a barber (or "any barber") and a free time, and leaves a name and a phone number. There is no account to create. The owner keeps the day's book on a computer behind the counter: who is coming, breaks, walk-ins taken over the phone, and the shop's barbers, services, hours and closed days.

The app is in Turkish, with English one tap away, and every time on screen is Istanbul time, whatever zone the visitor's phone is in.

<p>
  <img src="docs/booking.png" alt="The booking page on a phone: Monday 14 December is picked and the free times are listed in rows of three" width="260">
  <img src="docs/ledger.png" alt="The owner's day book: one column per barber, bookings and lunch breaks placed by hour, and one booking open in a side panel" width="540">
</p>

Two people can't get the same barber at the same time, even if they press the button in the same millisecond. PostgreSQL refuses overlapping bookings with an exclusion constraint, and the customer who loses is sent back to the time list with a message, keeping what they typed.

## Running it

You need Docker. Copy the settings file and put a real password in it (letters and digits only, since it goes into a database URL):

```sh
cp .env.example .env
docker compose up -d --build
```

The app is now on http://127.0.0.1:8080. The api runs the database migrations each time it starts. Create the owner's account from the command line; it asks for the password twice and wants at least 12 characters:

```sh
docker compose exec api python -m tirasvakti.cli create-owner owner@example.com
```

Then sign in at `/admin/login`, add barbers and services under Ayarlar, and give each barber working hours. A barber with no hours can't be booked.

On plain http (your own machine), set `COOKIE_SECURE=false` in `.env`, or the browser will not keep the owner's session cookie. Leave it `true` behind https.

Customer names and phone numbers are erased 30 days after the appointment, as KVKK asks. That needs one command a day, from cron or a systemd timer on the host:

```sh
docker compose exec api python -m tirasvakti.cli purge-personal-data
```

To put it on a server with https, see [docs/deploy.md](docs/deploy.md).

## How it is built

Three containers. PostgreSQL 18 holds the data. The api is Python 3.14 with FastAPI and SQLAlchemy Core, served by uvicorn as one process. nginx serves the React app and passes `/api` through. Both of our images run as a non-root user and have a healthcheck.

```
backend/src/tirasvakti/
  domain/     rules with no I/O: free times, input checks, errors
  services/   booking, owner login, admin, data erasure
  adapters/   db (SQLAlchemy, unit of work) and http (FastAPI routes)
  container.py   the one place that wires them together
web/src/
  domain/     booking state, Istanbul time, the .ics file
  ui/         pages for customers (book/) and the owner (admin/)
  i18n/       tr.ts and en.ts with the same keys
```

The decisions that shaped this, and what was turned down, are in [docs/adr](docs/adr).

## Developing

The backend wants [uv](https://docs.astral.sh/uv/), the frontend Node 24. Start only the database in Docker and run the rest on your machine:

```sh
docker compose up -d db
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn tirasvakti.container:create_app_from_env --factory --host 127.0.0.1 --port 8000
```

```sh
cd web
npm ci
npm run dev
```

Vite serves the app on http://127.0.0.1:5173 and forwards `/api` to port 8000.

CI runs the same checks you can run locally. In `backend/`: `uv run ruff check .`, `uv run mypy`, `uv run pytest` (integration tests run against PostgreSQL when `TEST_DATABASE_URL` is set and are skipped otherwise). In `web/`: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`. A third job starts the whole stack with Docker Compose and runs `scripts/smoke.py`, which sets up a barber and makes a real booking through nginx.

## API

| Method | Path | |
|---|---|---|
| GET | `/api/shop` | name, address and phone of the shop |
| GET | `/api/services`, `/api/barbers` | active services and barbers |
| GET | `/api/availability?service_id=&date=&barber_id=` | free start times in UTC; without `barber_id`, any barber |
| POST | `/api/bookings` | book; the answer holds a `cancel_token` that is shown only once |
| POST | `/api/bookings/{id}/view`, `/cancel` | with `{"token": ...}`; cancelling closes 2 hours before the start |

The owner's routes live under `/api/admin` and need the session cookie, or a Bearer token from `POST /api/admin/tokens` for the phone app. Errors look like `{"error": "slot_unavailable", "message": "..."}`, and public responses never include a customer's name or phone number.

See [SECURITY.md](SECURITY.md) for how the app protects bookings and personal data, and what it does not do.

## License

MIT
