from datetime import UTC, date, datetime, timedelta
from types import TracebackType
from typing import Any, Self
from uuid import UUID

from sqlalchemy import Connection, Engine, RootTransaction, Row, func, insert, select, update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.dialects.postgresql import insert as pg_insert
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
from tirasvakti.domain.models import Barber, Booking, ClosedDay, Owner, Service
from tirasvakti.domain.time import TimeRange

OVERLAP = "23P01"
UNIQUE = "23505"


def _range(span: TimeRange) -> Range[datetime]:
    return Range(span.start, span.end, bounds="[)")


def _span(value: Range[datetime]) -> TimeRange:
    # bookings_during_bounded guarantees both ends.
    assert value.lower is not None and value.upper is not None  # noqa: S101
    return TimeRange(start=value.lower.astimezone(UTC), end=value.upper.astimezone(UTC))


def _booking(row: Row[Any]) -> Booking:
    return Booking(
        id=row.id,
        barber_id=row.barber_id,
        service_id=row.service_id,
        customer_name=row.customer_name,
        customer_phone=row.customer_phone,
        span=_span(row.during),
        local_day=row.local_day,
        status=row.status,
        source=row.source,
        kind=row.kind,
        note=row.note,
    )


class SqlBarbers:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def lock(self, barber_id: int) -> None:
        # Held until commit or rollback; bookings and owner changes for one barber queue up here.
        self._conn.execute(select(func.pg_advisory_xact_lock(barber_id)))

    def active(self) -> list[Barber]:
        query = (
            select(barbers).where(barbers.c.is_active).order_by(barbers.c.position, barbers.c.id)
        )
        return [Barber(**row._mapping) for row in self._conn.execute(query)]

    def get(self, barber_id: int) -> Barber | None:
        row = self._conn.execute(select(barbers).where(barbers.c.id == barber_id)).first()
        return None if row is None else Barber(**row._mapping)

    def all(self) -> list[Barber]:
        query = select(barbers).order_by(barbers.c.position, barbers.c.id)
        return [Barber(**row._mapping) for row in self._conn.execute(query)]

    def add(self, name: str) -> Barber:
        position = select(func.count()).select_from(barbers).scalar_subquery()
        query = insert(barbers).values(name=name, position=position).returning(*barbers.c)
        return Barber(**self._conn.execute(query).one()._mapping)

    def update(self, barber: Barber) -> None:
        values = {"name": barber.name, "is_active": barber.is_active, "position": barber.position}
        self._conn.execute(update(barbers).where(barbers.c.id == barber.id).values(**values))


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

    def all(self) -> list[Service]:
        query = select(services).order_by(services.c.position, services.c.id)
        return [Service(**row._mapping) for row in self._conn.execute(query)]

    def add(self, name_tr: str, name_en: str, duration_min: int, price_try: int) -> Service:
        position = select(func.count()).select_from(services).scalar_subquery()
        query = (
            insert(services)
            .values(
                name_tr=name_tr,
                name_en=name_en,
                duration_min=duration_min,
                price_try=price_try,
                position=position,
            )
            .returning(*services.c)
        )
        return Service(**self._conn.execute(query).one()._mapping)

    def update(self, service: Service) -> None:
        values = {
            "name_tr": service.name_tr,
            "name_en": service.name_en,
            "duration_min": service.duration_min,
            "price_try": service.price_try,
            "is_active": service.is_active,
            "position": service.position,
        }
        self._conn.execute(update(services).where(services.c.id == service.id).values(**values))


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

    def week(self, barber_id: int) -> dict[int, WorkingHours]:
        query = select(working_hours).where(working_hours.c.barber_id == barber_id)
        return {
            row.weekday: WorkingHours(opens_at=row.opens_at, closes_at=row.closes_at)
            for row in self._conn.execute(query)
        }

    def set_week(self, barber_id: int, week: dict[int, WorkingHours]) -> None:
        self._conn.execute(working_hours.delete().where(working_hours.c.barber_id == barber_id))
        if week:
            rows = [
                {
                    "barber_id": barber_id,
                    "weekday": d,
                    "opens_at": h.opens_at,
                    "closes_at": h.closes_at,
                }
                for d, h in week.items()
            ]
            self._conn.execute(insert(working_hours), rows)

    def closed_days(self) -> list[ClosedDay]:
        query = select(closed_days.c.day, closed_days.c.note).order_by(closed_days.c.day)
        return [ClosedDay(day=row.day, note=row.note) for row in self._conn.execute(query)]

    def add_closed_day(self, day: date, note: str | None) -> None:
        query = pg_insert(closed_days).values(day=day, note=note)
        self._conn.execute(query.on_conflict_do_update(index_elements=["day"], set_={"note": note}))

    def remove_closed_day(self, day: date) -> bool:
        result = self._conn.execute(closed_days.delete().where(closed_days.c.day == day))
        return result.rowcount > 0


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

    def future_active(
        self,
        now: datetime,
        barber_id: int | None = None,
        service_id: int | None = None,
        day: date | None = None,
    ) -> list[Booking]:
        query = select(bookings).where(
            bookings.c.kind == "customer",
            bookings.c.status == "active",
            func.upper(bookings.c.during) > now,
        )
        if barber_id is not None:
            query = query.where(bookings.c.barber_id == barber_id)
        if service_id is not None:
            query = query.where(bookings.c.service_id == service_id)
        if day is not None:
            query = query.where(bookings.c.local_day == day)
        return [_booking(row) for row in self._conn.execute(query.order_by(bookings.c.during))]

    def add(self, booking: Booking, token_hash: bytes | None) -> None:
        row: dict[str, Any] = {
            "id": booking.id,
            "barber_id": booking.barber_id,
            "kind": booking.kind,
            "note": booking.note,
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
        return _booking(row), row.cancel_token_hash

    def by_id(self, booking_id: UUID) -> Booking | None:
        row = self._conn.execute(select(bookings).where(bookings.c.id == booking_id)).first()
        return None if row is None else _booking(row)

    def erase_personal_data(self, ended_before: datetime, at: datetime) -> int:
        query = (
            update(bookings)
            .where(
                bookings.c.kind == "customer",
                bookings.c.erased_at.is_(None),
                func.upper(bookings.c.during) < ended_before,
            )
            .values(customer_name=None, customer_phone=None, erased_at=at)
        )
        return self._conn.execute(query).rowcount

    def on_day(self, day: date) -> list[Booking]:
        query = select(bookings).where(bookings.c.local_day == day).order_by(bookings.c.during)
        return [_booking(row) for row in self._conn.execute(query)]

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

    def extend(self, token_hash: bytes, expires_at: datetime) -> None:
        self._conn.execute(
            sessions.update()
            .where(
                sessions.c.token_hash == token_hash,
                sessions.c.expires_at < expires_at - timedelta(days=1),
            )
            .values(expires_at=expires_at)
        )

    def delete(self, token_hash: bytes) -> None:
        self._conn.execute(sessions.delete().where(sessions.c.token_hash == token_hash))

    def delete_expired(self, now: datetime) -> None:
        self._conn.execute(sessions.delete().where(sessions.c.expires_at <= now))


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
