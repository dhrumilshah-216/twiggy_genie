from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.restaurant import DishResponse, RestaurantResponse
from backend.app.services.restaurant_service import (
    get_restaurant,
    get_restaurant_menu,
    list_restaurants,
)

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


@router.get("", response_model=list[RestaurantResponse])
def get_restaurants(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    is_open: bool | None = Query(default=None),
    veg_type: str | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_price_band: int | None = Query(default=None, ge=1, le=4),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    orderable_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[RestaurantResponse]:
    """List restaurants with optional search filters."""
    return list_restaurants(
        db,
        city=city,
        cuisine=cuisine,
        is_open=is_open,
        veg_type=veg_type,
        min_rating=min_rating,
        max_price_band=max_price_band,
        max_eta_minutes=max_eta_minutes,
        orderable_only=orderable_only,
    )


@router.get("/{restaurant_id}", response_model=RestaurantResponse)
def get_restaurant_by_id(
    restaurant_id: str,
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    """Retrieve a single restaurant by ID."""
    restaurant = get_restaurant(db, restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found",
        )
    return restaurant


@router.get("/{restaurant_id}/menu", response_model=list[DishResponse])
def get_menu_by_restaurant_id(
    restaurant_id: str,
    db: Session = Depends(get_db),
) -> list[DishResponse]:
    """Retrieve all dishes for a restaurant."""
    dishes = get_restaurant_menu(db, restaurant_id)
    if dishes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found",
        )
    return dishes
