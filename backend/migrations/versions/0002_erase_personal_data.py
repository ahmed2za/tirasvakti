"""let customer rows lose name and phone after the retention period

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

OLD = (
    "(kind = 'customer' AND service_id IS NOT NULL AND customer_name IS NOT NULL"
    " AND customer_phone IS NOT NULL)"
    " OR (kind = 'block' AND service_id IS NULL AND customer_name IS NULL"
    " AND customer_phone IS NULL)"
)
NEW = (
    "(kind = 'customer' AND service_id IS NOT NULL AND ("
    "(customer_name IS NOT NULL AND customer_phone IS NOT NULL)"
    " OR (erased_at IS NOT NULL AND customer_name IS NULL AND customer_phone IS NULL)))"
    " OR (kind = 'block' AND service_id IS NULL AND customer_name IS NULL"
    " AND customer_phone IS NULL)"
)


def upgrade() -> None:
    op.add_column("bookings", sa.Column("erased_at", sa.DateTime(timezone=True)))
    op.drop_constraint("bookings_customer_fields", "bookings", type_="check")
    op.create_check_constraint("bookings_customer_fields", "bookings", NEW)


def downgrade() -> None:
    # Fails while erased rows exist, which is right: the old rule cannot describe them.
    op.drop_constraint("bookings_customer_fields", "bookings", type_="check")
    op.create_check_constraint("bookings_customer_fields", "bookings", OLD)
    op.drop_column("bookings", "erased_at")
