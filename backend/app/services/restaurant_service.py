from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.restaurant import Dish, Restaurant


def list_restaurants(
    db: Session,
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
) -> list[Restaurant]:
    """Return restaurants filtered by optional city, cuisine, and open status."""
    stmt = select(Restaurant).order_by(Restaurant.id)
    if city:
        stmt = stmt.where(Restaurant.city.ilike(city.strip()))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(cuisine.strip()))
    if is_open is not None:
        stmt = stmt.where(Restaurant.is_open == is_open)
    return list(db.scalars(stmt).all())


def get_restaurant(db: Session, restaurant_id: str) -> Restaurant | None:
    """Return a single restaurant by ID."""
    return db.get(Restaurant, restaurant_id)


def get_restaurant_menu(db: Session, restaurant_id: str) -> list[Dish] | None:
    """Return all dishes for a restaurant, or None if the restaurant does not exist."""
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        return None
    stmt = select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)
    return list(db.scalars(stmt).all())
