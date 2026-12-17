# 3. Synchronous SQLAlchemy Core with a unit of work

Status: accepted

## Context

The load is one shop: a few hundred requests a day. The code should be easy to read and explain, and the booking rules should be testable without a database.

## Decision

The api uses SQLAlchemy 2 Core (tables and queries, no ORM classes) with psycopg 3, synchronously. FastAPI runs the plain `def` routes in its thread pool. The services depend on small `Protocol` ports (a unit of work with repositories); the real ones use SQLAlchemy and the unit tests use in-memory fakes.

Async was turned down. It would not make a difference at this load, and it makes every call site and every test more complicated. The ORM was turned down because the domain objects are frozen dataclasses, and mapping them by hand in one repository file is clearer than teaching the ORM to build them.

## Consequences

The service tests are fast and need no database. The SQL is visible in one place per table. If the load ever grew a hundredfold, the thread pool size and the database pool would be the first things to tune, long before async.
