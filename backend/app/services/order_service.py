from datetime import datetime, timedelta, timezone
import secrets
import threading
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.app.database import SessionLocal
from backend.app.models.commerce import Order, OrderConfirmation, OrderItem
from backend.app.models.restaurant import Dish, Restaurant
from backend.app.models.user import User
from backend.app.services.cart_service import (
    clear_cart,
    compute_cart_state_hash,
    get_or_create_cart,
)
from backend.app.services.dietary_service import (
    has_allergen_conflict,
    is_dish_compatible_with_diet,
)
from backend.app.services.eta_service import estimate_eta_minutes, resolve_delivery_coords
from backend.app.services.pricing_service import HIGH_VALUE_THRESHOLD

CONFIRMATION_TTL_SECONDS = 300
ORDER_STATUS_FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE_STATUSES = {"PLACED", "ACCEPTED"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _validate_cart_for_order(db: Session, user: User):
    """Validate cart, restaurant, dishes, diet, allergens, and budget."""
    cart = get_or_create_cart(db, user)
    if not cart.items or not cart.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart is empty",
        )

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if restaurant is None or not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Restaurant is closed and cannot accept orders",
        )

    max_prep = 0
    for item in cart.items:
        dish = db.get(Dish, item.dish_id)
        if dish is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dish '{item.dish_id}' is no longer available",
            )
        if abs(dish.price - item.unit_price) > 0.01:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Price changed for '{dish.name}'. Please update your cart.",
            )
        if user.profile is not None:
            if not is_dish_compatible_with_diet(dish, user.profile.diet):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Dish '{dish.name}' violates your '{user.profile.diet}' diet",
                )
            conflicts = has_allergen_conflict(dish, user.profile.allergens)
            if conflicts:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Dish '{dish.name}' contains restricted allergens: {', '.join(conflicts)}",
                )
        max_prep = max(max_prep, dish.prep_minutes)

    if user.profile is not None and cart.total > user.profile.budget:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order total ₹{cart.total:.2f} exceeds your budget of ₹{user.profile.budget:.2f}",
        )

    lat, lng = resolve_delivery_coords(user.profile, fallback_city=restaurant.city)
    eta_minutes = estimate_eta_minutes(restaurant, max_prep, lat, lng)
    return cart, restaurant, eta_minutes


def preview_order(db: Session, user: User) -> tuple[OrderConfirmation, int]:
    """Create an expiring confirmation bound to user, cart, and cart-state hash."""
    cart, _, eta_minutes = _validate_cart_for_order(db, user)
    state_hash = compute_cart_state_hash(cart)
    requires_approval = cart.total > HIGH_VALUE_THRESHOLD

    confirmation = OrderConfirmation(
        id=secrets.token_urlsafe(24),
        user_id=user.id,
        cart_id=cart.id,
        cart_state_hash=state_hash,
        total_amount=cart.total,
        requires_high_value_approval=requires_approval,
        expires_at=_utcnow() + timedelta(seconds=CONFIRMATION_TTL_SECONDS),
    )
    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)
    return confirmation, eta_minutes


def _schedule_order_progression(order_id: str, step_seconds: float = 5.0) -> None:
    """Advance an order through lifecycle states in the background."""
    if step_seconds <= 0:
        return

    def _advance():
        with SessionLocal() as db:
            order = db.get(Order, order_id)
            if order is None or order.status in {"CANCELLED", "DELIVERED"}:
                return
            try:
                idx = ORDER_STATUS_FLOW.index(order.status)
            except ValueError:
                return
            if idx + 1 < len(ORDER_STATUS_FLOW):
                order.status = ORDER_STATUS_FLOW[idx + 1]
                db.add(order)
                db.commit()
                if order.status != "DELIVERED":
                    _schedule_order_progression(order_id, step_seconds)

    timer = threading.Timer(step_seconds, _advance)
    timer.daemon = True
    timer.start()


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_approved: bool = False,
    simulate_progression: bool = True,
) -> Order:
    """Place an order only with a valid, unexpired, unused, matching confirmation."""
    if not confirmation_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation ID is required to place an order",
        )

    confirmation = db.get(OrderConfirmation, confirmation_id)
    if confirmation is None or confirmation.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order confirmation not found",
        )
    if confirmation.invalidated:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order confirmation was invalidated by a cart change. Please preview again.",
        )
    if confirmation.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order confirmation has already been used",
        )
    if _ensure_utc(confirmation.expires_at) < _utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order confirmation has expired. Please preview again.",
        )

    cart, restaurant, eta_minutes = _validate_cart_for_order(db, user)
    if compute_cart_state_hash(cart) != confirmation.cart_state_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart changed after preview. Please preview order again.",
        )

    if confirmation.requires_high_value_approval and not high_value_approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order total ₹{cart.total:.2f} exceeds ₹{HIGH_VALUE_THRESHOLD:.0f} and requires renewed user approval",
        )

    confirmation.used_at = _utcnow()
    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=confirmation.id,
        status="PLACED",
        subtotal=cart.subtotal,
        delivery_fee=cart.delivery_fee,
        total=cart.total,
        estimated_eta_minutes=eta_minutes,
        delivery_address=user.profile.address if user.profile else None,
    )
    for item in cart.items:
        order.items.append(
            OrderItem(
                dish_id=item.dish_id,
                dish_name=item.dish_name,
                unit_price=item.unit_price,
                quantity=item.quantity,
                line_total=item.line_total,
            )
        )

    db.add(confirmation)
    db.add(order)
    db.commit()
    db.refresh(order)

    clear_cart(db, user)
    if simulate_progression:
        _schedule_order_progression(order.id)
    return order


def list_orders(db: Session, user: User) -> list[Order]:
    """List all orders belonging to the authenticated user."""
    stmt = (
        select(Order)
        .options(joinedload(Order.items))
        .where(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
    )
    return list(db.scalars(stmt).unique().all())


def get_order(db: Session, user: User, order_id: str) -> Order:
    """Get a single order belonging to the authenticated user."""
    stmt = (
        select(Order)
        .options(joinedload(Order.items))
        .where(Order.id == order_id, Order.user_id == user.id)
    )
    order = db.scalar(stmt)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found",
        )
    return order


def cancel_order(db: Session, user: User, order_id: str) -> Order:
    """Cancel an order if it is still in an eligible state (PLACED or ACCEPTED)."""
    order = get_order(db, user, order_id)
    if order.status not in CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order cannot be cancelled in '{order.status}' status",
        )
    order.status = "CANCELLED"
    db.add(order)
    db.commit()
    db.refresh(order)
    return order
