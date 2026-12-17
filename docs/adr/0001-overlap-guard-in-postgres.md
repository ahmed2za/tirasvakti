# 1. PostgreSQL refuses overlapping bookings

Status: accepted

## Context

Two customers can ask for the same barber and the same minute at nearly the same time. A check in Python before the INSERT does not stop that: both requests read "free", and both write. A `UNIQUE (barber_id, starts_at)` index stops two bookings that start together, but not a 30-minute booking at 10:00 and a 15-minute one at 10:15.

## Decision

Each booking stores its time as a `tstzrange`, and an exclusion constraint (with the `btree_gist` extension) refuses two active bookings of the same barber whose ranges overlap. Cancelled bookings are left out of the constraint, so their time becomes free again. The api turns the constraint error into a 409 `slot_unavailable`.

The api also takes a PostgreSQL advisory lock per barber while it checks working hours and writes, so the hours check and the insert see the same state.

## Consequences

The guarantee holds however many api processes run, because the database gives it. Tests have to run against real PostgreSQL to prove it, so the integration tests include two threads booking the same slot at once. The schema depends on PostgreSQL; SQLite would not do.
