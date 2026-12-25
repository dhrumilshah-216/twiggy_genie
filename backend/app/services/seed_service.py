import json
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models.restaurant import Dish, Restaurant


def seed_database(db: Session, seed_dir: str | Path | None = None) -> dict[str, int]:
    """Idempotently import restaurants and dishes from JSON seed files."""
    base_dir = Path(seed_dir) if seed_dir is not None else Path(get_settings().SEED_DIR)
    restaurants_path = base_dir / "restaurants.json"
    dishes_path = base_dir / "dishes.json"

    with restaurants_path.open("r", encoding="utf-8") as f:
        restaurants_data = json.load(f)

    with dishes_path.open("r", encoding="utf-8") as f:
        dishes_data = json.load(f)

    existing_restaurant_ids = set(db.scalars(select(Restaurant.id)).all())
    new_restaurants = [
        Restaurant(
            id=item["id"],
            name=item["name"],
            city=item["city"],
            cuisine=item["cuisine"],
            description=item["description"],
            lat=float(item["lat"]),
            lng=float(item["lng"]),
            rating=float(item["rating"]),
            open_hours=item["open_hours"],
            is_open=bool(item["is_open"]),
            price_band=int(item["price_band"]),
        )
        for item in restaurants_data
        if item["id"] not in existing_restaurant_ids
    ]
    if new_restaurants:
        db.add_all(new_restaurants)
        db.flush()

    existing_dish_ids = set(db.scalars(select(Dish.id)).all())
    new_dishes = [
        Dish(
            id=item["id"],
            restaurant_id=item["restaurant_id"],
            name=item["name"],
            veg_type=item["veg_type"],
            jain_friendly=bool(item["jain_friendly"]),
            spice_level=int(item["spice_level"]),
            allergens=[a.strip().lower() for a in item.get("allergens", []) if a and a.strip()],
            price=float(item["price"]),
            prep_minutes=int(item["prep_minutes"]),
            rating=float(item["rating"]),
        )
        for item in dishes_data
        if item["id"] not in existing_dish_ids
    ]
    if new_dishes:
        db.add_all(new_dishes)

    db.commit()
    return {
        "restaurants_added": len(new_restaurants),
        "dishes_added": len(new_dishes),
    }
