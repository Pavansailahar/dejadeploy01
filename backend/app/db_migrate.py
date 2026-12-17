"""Programmatic Alembic migration runner with legacy-database bootstrap.

Usage: ``python -m app.db_migrate`` (also invoked by the backend container entrypoint).

- Fresh database: applies every revision up to ``head``.
- Legacy database created by pre-Alembic releases (has ``storedanalysis`` but no
  ``alembic_version`` table): stamps the baseline revision then upgrades to head,
  creating newer tables such as ``audit_log`` without touching existing data.
"""

from __future__ import annotations

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.config import settings

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[1]
BASELINE_REVISION = "0001_initial"


def _alembic_config(database_url: str | None = None) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.attributes["database_url"] = database_url or settings.database_url
    return cfg


def run_migrations(database_url: str | None = None) -> None:
    """Bring the target database schema up to date with Alembic."""
    url = database_url or settings.database_url
    cfg = _alembic_config(url)
    engine = create_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    if "alembic_version" not in tables and "storedanalysis" in tables:
        logger.info("Legacy database detected; stamping Alembic baseline %s", BASELINE_REVISION)
        command.stamp(cfg, BASELINE_REVISION)
    command.upgrade(cfg, "head")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_migrations()
