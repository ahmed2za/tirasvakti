# 6. The phone signs in with a Bearer token

Status: accepted

## Context

The owner wants the day book on their phone, in a React Native app. The web app signs in with an HttpOnly cookie (ADR 2). Cookies inside React Native's `fetch` behave differently on Android and iOS, and the app cannot read or delete an HttpOnly cookie to sign out cleanly. A phone is also opened every day, so a hard seven-day limit would ask for the password every week.

## Decision

`POST /api/admin/tokens` takes the same email and password as `/login`, shares its rate limit, and returns the session token in the body. The app keeps it in the phone's secure storage (Keystore or Keychain) and sends `Authorization: Bearer <token>`. Every admin route accepts the header or the cookie; when both are present the header wins, so a stale cookie cannot stand in for a bad token. `/logout` deletes whichever session it was given.

It is the same session row as the cookie, hashed with SHA-256. Each successful request moves the expiry to seven days from now, but the database is only written when the stored expiry is more than a day behind, so most requests stay read-only. The cookie's `max_age` is still seven days from sign-in.

## Consequences

The header is never added by a browser on its own, so it needs no CSRF guard; the JSON-only rule stays for both. A phone used daily stays signed in, and one left unused for a week is signed out. A stolen, unlocked phone stays signed in while it is being used, which is why signing out deletes the row on the server and not just the stored token. The web session now also slides on the server, but the browser still drops the cookie after seven days.
