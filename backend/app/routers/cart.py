from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.schemas.commerce import (
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartResponse,
)
from backend.app.security.dependencies import get_current_user
from backend.app.services.cart_service import (
    add_to_cart,
    clear_cart,
    get_or_create_cart,
    remove_cart_item,
    update_cart_item,
)

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("", response_model=CartResponse)
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """View the authenticated user's active cart."""
    return get_or_create_cart(db, current_user)


@router.post("/items", response_model=CartResponse)
def add_item(
    payload: CartItemAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Add a dish to the authenticated user's cart."""
    return add_to_cart(db, current_user, payload.dish_id, payload.quantity)


@router.patch("/items/{dish_id}", response_model=CartResponse)
def update_item(
    dish_id: str,
    payload: CartItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Update quantity of a dish in the authenticated user's cart."""
    return update_cart_item(db, current_user, dish_id, payload.quantity)


@router.delete("/items/{dish_id}", response_model=CartResponse)
def delete_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Remove a dish from the authenticated user's cart."""
    return remove_cart_item(db, current_user, dish_id)


@router.delete("", response_model=CartResponse)
def empty_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    """Clear all items from the authenticated user's cart."""
    return clear_cart(db, current_user)
