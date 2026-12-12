from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def _build_engine(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def ensure_schema_columns() -> None:
    """Safely add new User and Device columns on existing SQLite databases."""
    if not settings.database_url.startswith("sqlite"):
        return
    migrations = {
        "users": [
            ("rover_id", "VARCHAR(64)"),
            ("configured_plot_id", "VARCHAR(64)"),
            ("plot_count", "INTEGER DEFAULT 0"),
            ("last_login_at", "DATETIME"),
        ],
        "devices": [
            ("owner_user_id", "VARCHAR(64)"),
            ("latest_moisture", "FLOAT"),
            ("latest_soil_temp", "FLOAT"),
            ("latest_ph", "FLOAT"),
            ("total_samples_collected", "INTEGER DEFAULT 0"),
        ],
    }
    with engine.begin() as conn:
        for table, cols in migrations.items():
            existing = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()}
            if not existing:
                continue
            for col_name, col_type in cols:
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type}"))


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for FastAPI dependency injection."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
