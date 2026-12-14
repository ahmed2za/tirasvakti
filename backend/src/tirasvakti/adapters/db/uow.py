from datetime import UTC, date, datetime
from types import TracebackType
from typing import Any, Self
from uuid import UUID

from sqlalchemy import Connection, Engine, RootTransaction, func, insert, select, update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError

from tirasvakti.adapters.db.tables import (
    barbers,
    bookings,
    closed_days,
    owners,
    services,
    sessions,
    working_hours,
)
from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.errors import DailyLimitReached, SlotUnavailable
from tirasvakti.domain.models import Barber, Booking, Owner, Service
from tirasvakti.domain.time import TimeRange

OVERLAP = "23P01"
UNIQUE = "23505"


def _range(span: TimeRange) -> Range[datetime]:
    return Range(span.start, span.end, bounds="[)")


def _span(value: Range[datetime]) -> TimeRange:
    # bookings_during_bounded guarantees both ends.
    assert value.lower is not None and value.upper is not None  # noqa: S101
    return TimeRange(start=value.lower.astimezone(UTC), end=value.upper.astimezone(UTC))


class SqlBarbers:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def active(self) -> list[Barber]:
        query = (
            select(barbers).where(barbers.c.is_active).order_by(barbers.c.position, barbers.c.id)
        )
        return [Barber(**row._mapping) for row in self._conn.execute(query)]

    def get(self, barber_id: int) -> Barber | None:
        row = self._conn.execute(select(barbers).where(barbers.c.id == barber_id)).first()
        return None if row is None else Barber(**row._mapping)


class SqlServices:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def active(self) -> list[Service]:
        query = (
            select(services)
            .where(services.c.is_active)
            .order_by(services.c.position, services.c.id)
        )
        return [Service(**row._mapping) for row in self._conn.execute(query)]

    def get(self, service_id: int) -> Service | None:
        row = self._conn.execute(select(services).where(services.c.id == service_id)).first()
        return None if row is None else Service(**row._mapping)


class SqlSchedule:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def hours(self, barber_id: int, weekday: int) -> WorkingHours | None:
        row = self._conn.execute(
            select(working_hours.c.opens_at, working_hours.c.closes_at).where(
                working_hours.c.barber_id == barber_id, working_hours.c.weekday == weekday
            )
        ).first()
        return None if row is None else WorkingHours(opens_at=row.opens_at, closes_at=row.closes_at)

    def is_closed(self, day: date) -> bool:
        query = select(func.count()).select_from(closed_days).where(closed_days.c.day == day)
        return bool(self._conn.execute(query).scalar_one())


class SqlBookings:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def busy(self, barber_id: int, window: TimeRange) -> list[TimeRange]:
        query = (
            select(bookings.c.during)
            .where(
                bookings.c.barber_id == barber_id,
                bookings.c.status == "active",
                bookings.c.during.overlaps(_range(window)),
            )
            .order_by(bookings.c.during)
        )
        return [_span(value) for value in self._conn.execute(query).scalars()]

    def count_active(self, barber_id: int, day: date) -> int:
        query = select(func.count()).where(
            bookings.c.barber_id == barber_id,
            bookings.c.kind == "customer",
            bookings.c.status == "active",
            bookings.c.local_day == day,
        )
        return int(self._conn.execute(query).scalar_one())

    def add(self, booking: Booking, token_hash: bytes) -> None:
        row: dict[str, Any] = {
            "id": booking.id,
            "barber_id": booking.barber_id,
            "kind": "customer",
            "service_id": booking.service_id,
            "customer_name": booking.customer_name,
            "customer_phone": booking.customer_phone,
            "during": _range(booking.span),
            "local_day": booking.local_day,
            "status": booking.status,
            "source": booking.source,
            "cancel_token_hash": token_hash,
        }
        try:
            self._conn.execute(insert(bookings).values(**row))
        except IntegrityError as error:
            state = getattr(error.orig, "sqlstate", None)
            if state == OVERLAP:
                raise SlotUnavailable("time is taken") from error
            if state == UNIQUE:
                raise DailyLimitReached("one booking per phone per day") from error
            raise

    def get(self, booking_id: UUID) -> tuple[Booking, bytes | None] | None:
        row = self._conn.execute(
            select(bookings).where(bookings.c.id == booking_id, bookings.c.kind == "customer")
        ).first()
        if row is None:
            return None
        booking = Booking(
            id=row.id,
            barber_id=row.barber_id,
            service_id=row.service_id,
            customer_name=row.customer_name,
            customer_phone=row.customer_phone,
            span=_span(row.during),
            local_day=row.local_day,
            status=row.status,
            source=row.source,
        )
        return booking, row.cancel_token_hash

    def cancel(self, booking_id: UUID, at: datetime) -> None:
        self._conn.execute(
            update(bookings)
            .where(bookings.c.id == booking_id)
            .values(status="cancelled", cancelled_at=at)
        )


class SqlOwners:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def by_email(self, email: str) -> Owner | None:
        query = select(owners.c.id, owners.c.email, owners.c.password_hash).where(
            owners.c.email == email
        )
        row = self._conn.execute(query).first()
        return None if row is None else Owner(**row._mapping)

    def add(self, email: str, password_hash: str) -> int:
        query = insert(owners).values(email=email, password_hash=password_hash)
        return int(self._conn.execute(query.returning(owners.c.id)).scalar_one())


class SqlSessions:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def add(self, owner_id: int, token_hash: bytes, expires_at: datetime) -> None:
        self._conn.execute(
            insert(sessions).values(owner_id=owner_id, token_hash=token_hash, expires_at=expires_at)
        )

    def owner_for(self, token_hash: bytes, now: datetime) -> Owner | None:
        query = (
            select(owners.c.id, owners.c.email, owners.c.password_hash)
            .join(sessions, sessions.c.owner_id == owners.c.id)
            .where(sessions.c.token_hash == token_hash, sessions.c.expires_at > now)
        )
        row = self._conn.execute(query).first()
        return None if row is None else Owner(**row._mapping)

    def delete(self, token_hash: bytes) -> None:
        self._conn.execute(sessions.delete().where(sessions.c.token_hash == token_hash))


class SqlUnitOfWork:
    """One connection and one transaction per `with`; nothing is kept unless commit() runs."""

    barbers: SqlBarbers
    services: SqlServices
    schedule: SqlSchedule
    bookings: SqlBookings
    owners: SqlOwners
    sessions: SqlSessions

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def __enter__(self) -> Self:
        self._conn = self._engine.connect()
        try:
            self._tx: RootTransaction = self._conn.begin()
        except BaseException:
            self._conn.close()
            raise
        self.barbers = SqlBarbers(self._conn)
        self.services = SqlServices(self._conn)
        self.schedule = SqlSchedule(self._conn)
        self.bookings = SqlBookings(self._conn)
        self.owners = SqlOwners(self._conn)
        self.sessions = SqlSessions(self._conn)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        try:
            if self._tx.is_active:
                self._tx.rollback()
        finally:
            self._conn.close()

    def commit(self) -> None:
        self._tx.commit()
