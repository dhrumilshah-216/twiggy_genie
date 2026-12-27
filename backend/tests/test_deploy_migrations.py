from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.orm import sessionmaker

from backend.app.models.commerce import Cart, Order
from backend.app.models.restaurant import Dish, Restaurant
from backend.app.models.user import User
from backend.app.services.seed_service import seed_database


def test_alembic_upgrade_and_idempotent_seed(tmp_path):
    db_file = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_file}"

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    eng = create_engine(db_url, connect_args={"check_same_thread": False})
    tables = set(inspect(eng).get_table_names())
    assert {
        "users",
        "user_profiles",
        "restaurants",
        "dishes",
        "carts",
        "cart_items",
        "order_confirmations",
        "orders",
        "order_items",
    }.issubset(tables)

    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    with Session() as db:
        first = seed_database(db)
        assert first == {"restaurants_added": 120, "dishes_added": 3000}

        second = seed_database(db)
        assert second == {"restaurants_added": 0, "dishes_added": 0}

        assert db.scalar(select(func.count()).select_from(Restaurant)) == 120
        assert db.scalar(select(func.count()).select_from(Dish)) == 3000
        assert db.scalar(select(func.count()).select_from(User)) == 0
        assert db.scalar(select(func.count()).select_from(Cart)) == 0
        assert db.scalar(select(func.count()).select_from(Order)) == 0

    eng.dispose()
