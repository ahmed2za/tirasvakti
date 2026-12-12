from alembic import context
from sqlalchemy import create_engine

from tirasvakti.adapters.db.tables import metadata
from tirasvakti.settings import database_url

engine = create_engine(database_url())
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
