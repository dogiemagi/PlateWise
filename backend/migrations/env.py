"""Alembic environment. Uses the application's own engine/URL so migrations and the app can never disagree."""
from alembic import context
from sqlalchemy import text

from app import models  # noqa: F401  (registers tables on Base.metadata)
from app.db import Base, engine

target_metadata = Base.metadata
LOCK_ID = 7351001  # arbitrary app-wide id for the Postgres advisory lock


def run_migrations_online() -> None:
    with engine.connect() as connection:
        pg = connection.dialect.name == "postgresql"
        if pg:  # two instances starting at once must not run migrations concurrently
            connection.execute(text(f"SELECT pg_advisory_lock({LOCK_ID})"))
            connection.commit()
        try:
            context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
            with context.begin_transaction():
                context.run_migrations()
        finally:
            if pg:
                connection.execute(text(f"SELECT pg_advisory_unlock({LOCK_ID})"))
                connection.commit()


if context.is_offline_mode():
    raise RuntimeError("Offline migrations are not supported; run against a database.")
run_migrations_online()
