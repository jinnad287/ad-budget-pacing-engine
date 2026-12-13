"""Run migrations under a transaction lock shared by simultaneous app starts."""

import os

from alembic import context
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

engine = create_engine(os.environ["DATABASE_URL"], poolclass=NullPool)
with engine.begin() as connection:
    connection.execute(text("SELECT pg_advisory_xact_lock(73194401)"))
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
