from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.restaurant import Dish, Restaurant
from backend.app.models.user import UserProfile
from backend.app.services.eta_service import estimate_eta_minutes, resolve_delivery_coords


def list_restaurants(
    db: Session,
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
    veg_type: str | None = None,
    min_rating: float | None = None,
    max_price_band: int | None = None,
    max_eta_minutes: int | None = None,
    orderable_only: bool = False,
    profile: UserProfile | None = None,
) -> list[Restaurant]:
    """Return restaurants filtered by search criteria."""
    stmt = select(Restaurant).order_by(Restaurant.id)
    if city:
        stmt = stmt.where(Restaurant.city.ilike(city.strip()))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if orderable_only:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    elif is_open is not None:
        stmt = stmt.where(Restaurant.is_open == is_open)
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if max_price_band is not None:
        stmt = stmt.where(Restaurant.price_band <= max_price_band)

    if veg_type:
        veg_subq = (
            select(Dish.restaurant_id)
            .where(Dish.veg_type == veg_type.strip().lower())
            .distinct()
        )
        stmt = stmt.where(Restaurant.id.in_(veg_subq))

    restaurants = list(db.scalars(stmt).all())

    if max_eta_minutes is not None:
        lat, lng = resolve_delivery_coords(profile, fallback_city=city)
        # Use a representative 15-min prep time for restaurant-level ETA filtering
        restaurants = [
            r
            for r in restaurants
            if estimate_eta_minutes(r, 15, lat, lng) <= max_eta_minutes
        ]

    return restaurants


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
