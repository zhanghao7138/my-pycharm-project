"""Alembic 环境：复用应用的 Base.metadata 与数据库引擎。"""

from alembic import context
from sqlalchemy import engine_from_config, pool

import app.models  # noqa: F401  确保模型注册到 metadata
from app.core.config import get_settings
from app.core.database import Base

config = context.config
settings = get_settings()
# 转义 % 以免被 configparser 当成插值
config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
target_metadata = Base.metadata


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    run_migrations_online()
