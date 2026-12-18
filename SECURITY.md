# Security

## Reporting a problem

Please use GitHub's private vulnerability reporting on this repository (the Security tab, then "Report a vulnerability") rather than a public issue. I will answer there.

## What the app does

Customers have no accounts. A booking comes with a cancel link of the form `/r/{id}#{token}`. The token sits after the `#`, so the browser never sends it to the server or writes it into access logs; the page reads it and sends it in a POST body. The token is 32 random bytes, the database keeps only its SHA-256 hash, and the comparison uses `hmac.compare_digest`. Cancelling closes 2 hours before the appointment.

The owner signs in with an email and a password of at least 12 characters, hashed with argon2. A successful login creates a session that lasts 7 days. Its token goes into a cookie that is HttpOnly, SameSite=Strict, Secure unless `COOKIE_SECURE=false`, and limited to `/api/admin`; the database again keeps only a hash. Every admin request that changes something must be `Content-Type: application/json`, which a form on another site cannot send.

Rate limits: 5 failed logins per IP address in 15 minutes, and 10 bookings per IP address per hour. On top of that, one phone number can make one online booking per day, and the database enforces it.

Personal data stays out of places it does not need to be. Public API responses never contain a customer's name or phone number, the JSON logs leave them out, and SQLAlchemy is set to hide query parameters in error messages. `purge-personal-data` erases names and phone numbers 30 days after the appointment. The daily backups made by `deploy/daily.sh` are kept for 7 days, so an erased name can live on in a backup for up to a week. On the server, the nginx access log (visitors' IP addresses) is capped at two 5 MB files.

nginx sends a strict Content-Security-Policy (`default-src 'self'`, no framing), `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`.

## Running behind a proxy

The rate limits need the visitor's real address. The api reads `X-Forwarded-For` only when the request comes from an address listed in `TRUSTED_PROXIES`, and then takes the last entry, the one the proxy wrote. In `compose.yaml`, nginx has a fixed address on the internal network and is the only trusted proxy, and it replaces the header instead of appending to it.

If you put the api behind a different proxy and leave `TRUSTED_PROXIES` empty, every visitor appears to come from the proxy's address. Five wrong passwords from anyone will then lock the owner out for 15 minutes. List your proxy's address there. The match is plain text, so the address must be written exactly as the proxy connects (no ranges).

## Known limits

The rate limits live in the memory of one process. That is why the api runs as a single uvicorn worker, and the counters reset when it restarts.

Nothing checks that a phone number belongs to the person booking, since there is no SMS step. Someone can book under a false name. The per-phone and per-IP limits only slow this down.

The cancel link is also in the calendar file the customer can download. Anyone who can see that calendar entry can cancel the appointment.

The compose file serves plain http on 127.0.0.1. Put it behind https (with HSTS) before real customers use it.
