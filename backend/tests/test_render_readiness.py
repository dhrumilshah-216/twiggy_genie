from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from backend.app.config import get_settings
from backend.app.deploy_init import run_deploy_init
from backend.app.models.restaurant import Dish, Restaurant


def test_run_deploy_init_idempotent(tmp_path, monkeypatch):
    db_file = tmp_path / "deploy_init.db"
    db_url = f"sqlite:///{db_file}"
    eng = create_engine(db_url, connect_args={"check_same_thread": False})
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    monkeypatch.setattr("backend.app.deploy_init.SessionLocal", TestSession)

    first = run_deploy_init(alembic_ini="alembic.ini", db_url=db_url)
    assert first == {"restaurants_added": 120, "dishes_added": 3000}

    second = run_deploy_init(alembic_ini="alembic.ini", db_url=db_url)
    assert second == {"restaurants_added": 0, "dishes_added": 0}

    with TestSession() as db:
        assert db.scalar(select(func.count()).select_from(Restaurant)) == 120
        assert db.scalar(select(func.count()).select_from(Dish)) == 3000
    eng.dispose()


def test_cors_origins_and_health_no_secrets(client, monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://twiggy-genie.vercel.app,http://localhost:3000")
    get_settings.cache_clear()
    settings = get_settings()
    assert "https://twiggy-genie.vercel.app" in settings.CORS_ORIGINS

    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    get_settings.cache_clear()
