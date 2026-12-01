from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings
from app.db.base import Base

# Import model modules here so they register on Base.metadata before
# autogenerate runs, e.g.:
# from app.models import booking, apartment, user  # noqa: F401
from app.models import (  # noqa: F401
    apartment,
    apartment_photo,
    blocked_date,
    booking,
    ical_source,
    owner,
    owner_invitation,
    password_reset_token,
    payment,
    rate_rule,
    user,
)

config = context.config
settings = get_settings()
# Only default to the dev database if the Config passed in doesn't already
# carry a URL — tests/conftest.py builds its own Config pointed at
# test_database_url and needs that to survive this, not get overwritten.
if not config.get_main_option("sqlalchemy.url"):
    config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
