"""Alembic environment. Migrations are plain SQL run through op.execute; there
are no SQLAlchemy models, so autogenerate is not used."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from company1.store import db

config = context.config
if config.config_file_name:
    # keep loggers created before migrating in the same process, like the tests'
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def url():
    # sqlalchemy.url is only set by tests; everyone else uses DATABASE_URL
    dsn = config.get_main_option("sqlalchemy.url") or db.url()
    return dsn.replace("postgresql://", "postgresql+psycopg://", 1)


if context.is_offline_mode():
    context.configure(url=url(), literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(url()).connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()
