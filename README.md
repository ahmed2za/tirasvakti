# tirasvakti

An appointment booking app for a single barber shop. Customers open the page on their phone, pick a service, a barber and a free time, and leave their name and phone number. The owner gets a dashboard for barbers, services, working hours and the day's bookings. The app is in Turkish and English, and all times are Europe/Istanbul.

The backend is Python with FastAPI and PostgreSQL, and the frontend will be React with TypeScript. Work in progress: right now there is only the backend skeleton with a health check and CI.

## Running the backend

```sh
cd backend
uv sync
uv run uvicorn tirasvakti.adapters.http.app:create_app --factory --host 127.0.0.1 --port 8000
```

`GET http://127.0.0.1:8000/api/health` should return `{"status": "ok"}`. Checks: `uv run ruff check .`, `uv run mypy`, `uv run pytest`.

## License

MIT
