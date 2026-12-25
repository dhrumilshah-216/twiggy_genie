from contextvars import ContextVar
from typing import Any
from fastapi import HTTPException
from mcp.server.fastmcp import FastMCP
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.database import SessionLocal
from backend.app.models.user import User
from backend.app.schemas.commerce import CartResponse, OrderPreviewResponse, OrderResponse
from backend.app.schemas.restaurant import DishResponse, RestaurantResponse
from backend.app.services.cart_service import add_to_cart as svc_add_to_cart
from backend.app.services.cart_service import get_or_create_cart as svc_get_or_create_cart
from backend.app.services.order_service import cancel_order as svc_cancel_order
from backend.app.services.order_service import get_order as svc_get_order
from backend.app.services.order_service import place_order as svc_place_order
from backend.app.services.order_service import preview_order as svc_preview_order
from backend.app.services.restaurant_service import (
    get_restaurant_menu as svc_get_restaurant_menu,
    list_restaurants as svc_list_restaurants,
)

current_mcp_user_id: ContextVar[str | None] = ContextVar("current_mcp_user_id", default=None)

mcp = FastMCP("Twiggy Genie", stateless_http=True)


def _get_authenticated_user(db: Session) -> User:
    user_id = current_mcp_user_id.get()
    if not user_id:
        raise ValueError("Authentication required: missing verified user context")
    stmt = select(User).options(joinedload(User.profile)).where(User.id == user_id)
    user = db.scalar(stmt)
    if user is None:
        raise ValueError("Authenticated user not found")
    return user


def _run_service(fn, *args, **kwargs) -> Any:
    try:
        return fn(*args, **kwargs)
    except HTTPException as exc:
        raise ValueError(f"{exc.status_code}: {exc.detail}") from exc


@mcp.tool(
    name="search_restaurants",
    description="Search open, orderable restaurants by city, cuisine, veg_type, min_rating, max_price_band, and max_eta_minutes.",
)
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    veg_type: str | None = None,
    min_rating: float | None = None,
    max_price_band: int | None = None,
    max_eta_minutes: int | None = None,
) -> list[dict[str, Any]]:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        restaurants = _run_service(
            svc_list_restaurants,
            db,
            city=city,
            cuisine=cuisine,
            veg_type=veg_type,
            min_rating=min_rating,
            max_price_band=max_price_band,
            max_eta_minutes=max_eta_minutes,
            orderable_only=True,
            profile=user.profile,
        )
        return [RestaurantResponse.model_validate(r).model_dump(mode="json") for r in restaurants]


@mcp.tool(
    name="get_menu",
    description="Get the menu of dishes for a restaurant by its ID (e.g. R001).",
)
def get_menu(restaurant_id: str) -> list[dict[str, Any]]:
    with SessionLocal() as db:
        _get_authenticated_user(db)
        dishes = _run_service(svc_get_restaurant_menu, db, restaurant_id)
        if dishes is None:
            raise ValueError(f"404: Restaurant '{restaurant_id}' not found")
        return [DishResponse.model_validate(d).model_dump(mode="json") for d in dishes]


@mcp.tool(
    name="add_to_cart",
    description="Add a dish to the authenticated user's cart after validating restaurant status, diet, and allergens.",
)
def add_to_cart(dish_id: str, quantity: int = 1) -> dict[str, Any]:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        cart = _run_service(svc_add_to_cart, db, user, dish_id, quantity)
        return CartResponse.model_validate(cart).model_dump(mode="json")


@mcp.tool(
    name="view_cart",
    description="View the authenticated user's current active cart and totals.",
)
def view_cart() -> dict[str, Any]:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        cart = _run_service(svc_get_or_create_cart, db, user)
        return CartResponse.model_validate(cart).model_dump(mode="json")


@mcp.tool(
    name="preview_order",
    description="Preview the current cart order and generate an expiring confirmation_id bound to the cart state.",
)
def preview_order() -> dict[str, Any]:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        confirmation, eta_minutes = _run_service(svc_preview_order, db, user)
        resp = OrderPreviewResponse(
            confirmation_id=confirmation.id,
            cart_id=confirmation.cart_id,
            total_amount=confirmation.total_amount,
            estimated_eta_minutes=eta_minutes,
            requires_high_value_approval=confirmation.requires_high_value_approval,
            expires_at=confirmation.expires_at,
        )
        return resp.model_dump(mode="json")


@mcp.tool(
    name="place_order",
    description="Place an order using a valid confirmation_id from preview_order. Set high_value_approved=True only after explicit user approval for totals > ₹2000.",
)
def place_order(confirmation_id: str, high_value_approved: bool = False) -> dict[str, Any]:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        order = _run_service(
            svc_place_order,
            db,
            user,
            confirmation_id=confirmation_id,
            high_value_approved=high_value_approved,
        )
        return OrderResponse.model_validate(order).model_dump(mode="json")


@mcp.tool(
    name="track_order",
    description="Track the status and details of an order belonging to the authenticated user.",
)
def track_order(order_id: str) -> dict[str, Any]:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        order = _run_service(svc_get_order, db, user, order_id)
        return OrderResponse.model_validate(order).model_dump(mode="json")


@mcp.tool(
    name="cancel_order",
    description="Cancel an eligible order (PLACED or ACCEPTED) belonging to the authenticated user.",
)
def cancel_order(order_id: str) -> dict[str, Any]:
    with SessionLocal() as db:
        user = _get_authenticated_user(db)
        order = _run_service(svc_cancel_order, db, user, order_id)
        return OrderResponse.model_validate(order).model_dump(mode="json")
