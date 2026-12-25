from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.schemas.commerce import (
    OrderPreviewResponse,
    OrderResponse,
    PlaceOrderRequest,
)
from backend.app.security.dependencies import get_current_user
from backend.app.services.order_service import (
    cancel_order,
    get_order,
    list_orders,
    place_order,
    preview_order,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview", response_model=OrderPreviewResponse)
def preview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPreviewResponse:
    """Preview order and generate an expiring confirmation ID."""
    confirmation, eta_minutes = preview_order(db, current_user)
    return OrderPreviewResponse(
        confirmation_id=confirmation.id,
        cart_id=confirmation.cart_id,
        total_amount=confirmation.total_amount,
        estimated_eta_minutes=eta_minutes,
        requires_high_value_approval=confirmation.requires_high_value_approval,
        expires_at=confirmation.expires_at,
    )


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    """Place an order using a valid confirmation ID."""
    return place_order(
        db,
        current_user,
        confirmation_id=payload.confirmation_id,
        high_value_approved=payload.high_value_approved,
    )


@router.get("", response_model=list[OrderResponse])
def get_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderResponse]:
    """List all orders for the authenticated user."""
    return list_orders(db, current_user)


@router.get("/{order_id}", response_model=OrderResponse)
def get_order_detail(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    """Retrieve a single order belonging to the authenticated user."""
    return get_order(db, current_user, order_id)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
def cancel_user_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    """Cancel an eligible order belonging to the authenticated user."""
    return cancel_order(db, current_user, order_id)
