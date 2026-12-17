"""Database engine and session helpers via SQLModel (SQLite by default, Postgres optional)."""

from collections.abc import Generator
from sqlmodel import Session, SQLModel, create_engine

from app.config import settings

_is_sqlite = settings.database_url.startswith("sqlite")
_connect_args = {"check_same_thread": False, "timeout": 30} if _is_sqlite else {}
engine = create_engine(
    settings.database_url,
    echo=False,
    connect_args=_connect_args,
    pool_pre_ping=not _is_sqlite,
)


def init_db() -> None:
    """Create all SQLModel tables if they do not exist."""
    import app.models  # noqa: F401
    from sqlalchemy import text

    SQLModel.metadata.create_all(engine)
    if _is_sqlite:
        try:
            with engine.begin() as conn:
                conn.execute(text("PRAGMA journal_mode=WAL"))
                conn.execute(text("PRAGMA busy_timeout=5000"))
        except Exception:
            # WAL is an optimization only; never block startup on it.
            pass


def get_engine():
    """Return the active SQLAlchemy engine (kept behind a function for testability)."""
    return engine


def get_session() -> Generator[Session, None, None]:
    """Yield a SQLModel database session."""
    with Session(engine) as session:
        yield session
