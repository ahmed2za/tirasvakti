# 5. The cancel token travels in the URL fragment

Status: accepted

## Context

Customers have no accounts, so the link they get after booking is the only proof that a booking is theirs. A token in the path or the query string would end up in nginx access logs, in browser history synced to other devices, and in the Referer header of any link on the page.

## Decision

The link is `/r/{id}#{token}`. Browsers never send the part after `#` to the server. The page reads it and sends it in the body of `POST /api/bookings/{id}/view` and `/cancel`. The page also sends `Referrer-Policy: no-referrer`.

## Consequences

The token stays out of server logs and Referer headers. It still lives in the customer's browser history and in the calendar file they can download; SECURITY.md lists that. Opening the link needs JavaScript, which the whole app needs anyway.
