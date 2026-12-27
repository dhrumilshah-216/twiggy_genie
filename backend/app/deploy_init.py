"""Deployment initialization command: run Alembic migrations and idempotent seeding."""
import sys
from alembic import command
from alembic.config import Config

from backend.app.database import SessionLocal
from backend.app.services.seed_service import seed_database


def run_deploy_init(alembic_ini: str = "alembic.ini", db_url: str | None = None) -> dict[str, int]:
    """Run alembic upgrade head and seed_database idempotently."""
    cfg = Config(alembic_ini)
    if db_url:
        cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    with SessionLocal() as db:
        return seed_database(db)


if __name__ == "__main__":
    try:
        result = run_deploy_init()
        print(f"Deploy init complete: {result}")
    except Exception as exc:
        print(f"Deploy init failed: {exc}", file=sys.stderr)
        sys.exit(1)
