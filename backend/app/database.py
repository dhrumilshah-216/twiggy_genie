from typing import Generator
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.config import get_settings


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base."""


def _normalize_database_url(url: str) -> str:
    """Normalize postgres:// or postgresql:// URLs to use the psycopg v3 driver."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _create_engine():
    settings = get_settings()
    db_url = _normalize_database_url(settings.DATABASE_URL)
    connect_args = {}
    engine_kwargs = {"pool_pre_ping": True}
    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        engine_kwargs["pool_recycle"] = 300
    return create_engine(
        db_url,
        connect_args=connect_args,
        **engine_kwargs,
    )


engine = _create_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it is closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def run_auth_migrations(target_engine=None) -> None:
    """Idempotently add persistent auth columns and email index to existing users table."""
    eng = target_engine or engine
    inspector = inspect(eng)
    if "users" not in inspector.get_table_names():
        return

    existing_cols = {col["name"] for col in inspector.get_columns("users")}
    existing_indexes = {idx["name"] for idx in inspector.get_indexes("users")}

    with eng.begin() as conn:
        if "email" not in existing_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN email VARCHAR(255)"))
        if "name" not in existing_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN name VARCHAR(120)"))
        if "password_hash" not in existing_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)"))
        if "ix_users_email" not in existing_indexes:
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email)"))
