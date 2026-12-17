"""The public demo: a believable shop that is wiped and filled again every night."""

from collections.abc import Callable
from datetime import date, datetime, time, timedelta

from argon2 import PasswordHasher
from sqlalchemy import Engine, text

from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.ports import UnitOfWork
from tirasvakti.domain.time import SHOP_TZ, local_day
from tirasvakti.services.admin import AdminService
from tirasvakti.services.auth import AuthService
from tirasvakti.services.booking import BookingService

# Printed on the demo's login page on purpose: anyone may look around as the owner.
DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "usta-berber-demo"  # noqa: S105 (public on purpose, see above)

# Customers use the reserved 0500 000 00 0X range, so no real person's number shows up.
WEB = [
    (0, 0, "09:30", "Emre Yıldız", "05000000001"),
    (0, 2, "11:00", "Burak Demir", "05000000002"),
    (1, 0, "10:00", "Kerem Aydın", "05000000003"),
    (1, 1, "12:15", "Onur Çelik", "05000000004"),
    (0, 1, "14:00", "Serkan Öztürk", "05000000005"),
]
LUNCH = [(0, "12:30", 60), (1, "13:00", 45)]


def wipe_all(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE bookings, working_hours, closed_days, services, barbers, "
                "sessions, owners RESTART IDENTITY CASCADE"
            )
        )


def seed_demo(
    uow: Callable[[], UnitOfWork],
    clock: Callable[[], datetime],
    hasher: PasswordHasher | None = None,
) -> None:
    AuthService(uow, clock, hasher=hasher).create_owner(DEMO_EMAIL, DEMO_PASSWORD)
    admin, booking = AdminService(uow, clock), BookingService(uow, clock)
    barbers = [admin.add_barber("Ahmet Usta"), admin.add_barber("Mehmet")]
    services = [
        admin.add_service("Saç kesimi", "Haircut", 30, 250),
        admin.add_service("Sakal tıraşı", "Beard trim", 15, 150),
        admin.add_service("Saç ve sakal", "Haircut and beard", 45, 350),
    ]
    week = {day: WorkingHours(time(9), time(20)) for day in range(6)}
    for each in barbers:
        admin.set_hours(each.id, week)

    # The next two open days, so every entry is in the future whatever the time now.
    day, days = local_day(clock()), list[date]()
    while len(days) < 2:
        day += timedelta(days=1)
        if day.weekday() < 6:
            days.append(day)

    def at(on: int, hm: str) -> datetime:
        hour, minute = map(int, hm.split(":"))
        return datetime.combine(days[on], time(hour, minute), SHOP_TZ)

    for on in range(2):
        for who, what, hm, name, phone in WEB:
            # The daily limit allows one web booking per phone and day.
            booking.book(services[what].id, barbers[who].id, at(on, hm), name, phone)
        for who, hm, minutes in LUNCH:
            admin.add_booking(
                barbers[who].id, at(on, hm), "block", minutes=minutes, note="Öğle arası"
            )
        admin.add_booking(
            barbers[1].id, at(on, "15:30"), "customer", services[2].id, "Hakan Şahin", "05000000006"
        )
