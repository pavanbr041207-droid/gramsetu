"""Run Alembic migrations at startup. Databases created by the original create_all() build (no alembic_version
table) are stamped as the baseline first, so existing complaint history is preserved and only new objects are added."""
import asyncio
import os
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.core.database import engine

API_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _cfg() -> Config:
    cfg = Config(os.path.join(API_ROOT, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(API_ROOT, "migrations"))
    return cfg


async def upgrade_database():
    async with engine.connect() as conn:
        tables = await conn.run_sync(lambda sc: inspect(sc).get_table_names())
    cfg = _cfg()
    if "complaints" in tables and "alembic_version" not in tables:
        await asyncio.to_thread(command.stamp, cfg, "0001")
    await asyncio.to_thread(command.upgrade, cfg, "head")
