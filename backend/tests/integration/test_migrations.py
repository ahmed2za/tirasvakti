from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine, inspect

from tests.integration.conftest import alembic_config
from tirasvakti.adapters.db.tables import metadata

APP_TABLES = {
    "owners",
    "sessions",
    "barbers",
    "services",
    "working_hours",
    "closed_days",
    "bookings",
}


def table_names(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def test_upgrade_downgrade_roundtrip(engine: Engine) -> None:
    command.downgrade(alembic_config(), "base")
    assert table_names(engine) == set()
    command.upgrade(alembic_config(), "head")
    assert table_names(engine) == APP_TABLES


def test_tables_match_migrations(engine: Engine) -> None:
    # Alembic compares columns, types, defaults and indexes, but not CHECK or
    # EXCLUDE constraints; the behaviour tests in test_booking_constraints cover those.
    with engine.connect() as conn:
        context = MigrationContext.configure(conn, opts={"compare_server_default": True})
        diff = compare_metadata(context, metadata)
    assert diff == []
