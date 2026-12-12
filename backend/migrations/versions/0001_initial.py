"""initial schema

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import TSTZRANGE

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def created_at() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )


def upgrade() -> None:
    # btree_gist lets one GiST index mix "barber_id =" with "during &&".
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.create_table(
        "owners",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("email", sa.Text, nullable=False, unique=True),
        sa.Column("password_hash", sa.Text, nullable=False),
        created_at(),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.BigInteger,
            sa.ForeignKey("owners.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.LargeBinary, nullable=False, unique=True),
        created_at(),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "barbers",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("position", sa.Integer, nullable=False, server_default=sa.text("0")),
    )
    op.create_table(
        "services",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("name_tr", sa.Text, nullable=False),
        sa.Column("name_en", sa.Text, nullable=False),
        sa.Column("duration_min", sa.Integer, nullable=False),
        sa.Column("price_try", sa.Integer, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("position", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.CheckConstraint(
            "duration_min % 15 = 0 AND duration_min BETWEEN 15 AND 240",
            name="services_duration",
        ),
        sa.CheckConstraint("price_try >= 0", name="services_price"),
    )
    op.create_table(
        "working_hours",
        sa.Column("barber_id", sa.BigInteger, sa.ForeignKey("barbers.id"), nullable=False),
        sa.Column("weekday", sa.SmallInteger, nullable=False),
        sa.Column("opens_at", sa.Time, nullable=False),
        sa.Column("closes_at", sa.Time, nullable=False),
        sa.PrimaryKeyConstraint("barber_id", "weekday"),
        sa.CheckConstraint("weekday BETWEEN 0 AND 6", name="working_hours_weekday"),
        sa.CheckConstraint("opens_at < closes_at", name="working_hours_order"),
    )
    op.create_table(
        "closed_days",
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("note", sa.Text),
    )
    op.create_table(
        "bookings",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=sa.func.gen_random_uuid()),
        sa.Column("barber_id", sa.BigInteger, sa.ForeignKey("barbers.id"), nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("service_id", sa.BigInteger, sa.ForeignKey("services.id")),
        sa.Column("customer_name", sa.Text),
        sa.Column("customer_phone", sa.Text),
        sa.Column("during", TSTZRANGE, nullable=False),
        sa.Column("local_day", sa.Date, nullable=False),
        sa.Column("status", sa.Text, nullable=False, server_default=sa.text("'active'")),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("cancel_token_hash", sa.LargeBinary),
        sa.Column("note", sa.Text),
        created_at(),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("kind IN ('customer', 'block')", name="bookings_kind"),
        sa.CheckConstraint("status IN ('active', 'cancelled')", name="bookings_status"),
        sa.CheckConstraint("source IN ('web', 'owner')", name="bookings_source"),
        sa.CheckConstraint(
            "(kind = 'customer' AND service_id IS NOT NULL AND customer_name IS NOT NULL"
            " AND customer_phone IS NOT NULL)"
            " OR (kind = 'block' AND service_id IS NULL AND customer_name IS NULL"
            " AND customer_phone IS NULL)",
            name="bookings_customer_fields",
        ),
        sa.CheckConstraint(
            "NOT isempty(during) AND NOT lower_inf(during) AND NOT upper_inf(during)"
            " AND lower_inc(during) AND NOT upper_inc(during)",
            name="bookings_during_bounded",
        ),
    )
    # Two active bookings of one barber may not share a moment, even if two
    # requests insert at the same time: the second one waits, then fails.
    op.execute(
        "ALTER TABLE bookings ADD CONSTRAINT bookings_no_overlap "
        "EXCLUDE USING gist (barber_id WITH =, during WITH &&) WHERE (status = 'active')"
    )
    op.execute(
        "CREATE UNIQUE INDEX bookings_one_web_per_phone_per_day "
        "ON bookings (customer_phone, local_day) "
        "WHERE status = 'active' AND kind = 'customer' AND source = 'web'"
    )


def downgrade() -> None:
    for table in (
        "bookings",
        "closed_days",
        "working_hours",
        "services",
        "barbers",
        "sessions",
        "owners",
    ):
        op.drop_table(table)
    op.execute("DROP EXTENSION IF EXISTS btree_gist")
