from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    PrimaryKeyConstraint,
    SmallInteger,
    Table,
    Text,
    Time,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import TSTZRANGE, ExcludeConstraint

metadata = MetaData()


def created_at() -> Column[object]:
    return Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now())


owners = Table(
    "owners",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("email", Text, nullable=False, unique=True),
    Column("password_hash", Text, nullable=False),
    created_at(),
)

sessions = Table(
    "sessions",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("owner_id", BigInteger, ForeignKey("owners.id", ondelete="CASCADE"), nullable=False),
    Column("token_hash", LargeBinary, nullable=False, unique=True),
    created_at(),
    Column("expires_at", DateTime(timezone=True), nullable=False),
)

barbers = Table(
    "barbers",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("name", Text, nullable=False),
    Column("is_active", Boolean, nullable=False, server_default=text("true")),
    Column("position", Integer, nullable=False, server_default=text("0")),
)

services = Table(
    "services",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("name_tr", Text, nullable=False),
    Column("name_en", Text, nullable=False),
    Column("duration_min", Integer, nullable=False),
    Column("price_try", Integer, nullable=False),
    Column("is_active", Boolean, nullable=False, server_default=text("true")),
    Column("position", Integer, nullable=False, server_default=text("0")),
    CheckConstraint(
        "duration_min % 15 = 0 AND duration_min BETWEEN 15 AND 240", name="services_duration"
    ),
    CheckConstraint("price_try >= 0", name="services_price"),
)

working_hours = Table(
    "working_hours",
    metadata,
    Column("barber_id", BigInteger, ForeignKey("barbers.id"), nullable=False),
    Column("weekday", SmallInteger, nullable=False),
    Column("opens_at", Time, nullable=False),
    Column("closes_at", Time, nullable=False),
    PrimaryKeyConstraint("barber_id", "weekday"),
    CheckConstraint("weekday BETWEEN 0 AND 6", name="working_hours_weekday"),
    CheckConstraint("opens_at < closes_at", name="working_hours_order"),
)

closed_days = Table(
    "closed_days",
    metadata,
    Column("day", Date, primary_key=True),
    Column("note", Text),
)

bookings = Table(
    "bookings",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=func.gen_random_uuid()),
    Column("barber_id", BigInteger, ForeignKey("barbers.id"), nullable=False),
    Column("kind", Text, nullable=False),
    Column("service_id", BigInteger, ForeignKey("services.id")),
    Column("customer_name", Text),
    Column("customer_phone", Text),
    Column("during", TSTZRANGE, nullable=False),
    Column("local_day", Date, nullable=False),
    Column("status", Text, nullable=False, server_default=text("'active'")),
    Column("source", Text, nullable=False),
    Column("cancel_token_hash", LargeBinary),
    Column("note", Text),
    created_at(),
    Column("cancelled_at", DateTime(timezone=True)),
    # Set when name and phone were erased for KVKK; the slot itself stays for statistics.
    Column("erased_at", DateTime(timezone=True)),
    CheckConstraint("kind IN ('customer', 'block')", name="bookings_kind"),
    CheckConstraint("status IN ('active', 'cancelled')", name="bookings_status"),
    CheckConstraint("source IN ('web', 'owner')", name="bookings_source"),
    CheckConstraint(
        "(kind = 'customer' AND service_id IS NOT NULL AND ("
        "(customer_name IS NOT NULL AND customer_phone IS NOT NULL)"
        " OR (erased_at IS NOT NULL AND customer_name IS NULL AND customer_phone IS NULL)))"
        " OR (kind = 'block' AND service_id IS NULL AND customer_name IS NULL"
        " AND customer_phone IS NULL)",
        name="bookings_customer_fields",
    ),
    CheckConstraint(
        "NOT isempty(during) AND NOT lower_inf(during) AND NOT upper_inf(during)"
        " AND lower_inc(during) AND NOT upper_inc(during)",
        name="bookings_during_bounded",
    ),
    # The database refuses overlaps itself, so two requests at the same moment
    # cannot both win; the service only turns the error into a 409.
    ExcludeConstraint(
        ("barber_id", "="),
        ("during", "&&"),
        name="bookings_no_overlap",
        using="gist",
        where=text("status = 'active'"),
    ),
    Index(
        "bookings_one_web_per_phone_per_day",
        "customer_phone",
        "local_day",
        unique=True,
        postgresql_where=text("status = 'active' AND kind = 'customer' AND source = 'web'"),
    ),
)
