import hashlib
import json
from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from backend.app.models.commerce import Cart, CartItem, OrderConfirmation
from backend.app.models.restaurant import Dish, Restaurant
from backend.app.models.user import User
from backend.app.services.dietary_service import (
    has_allergen_conflict,
    is_dish_compatible_with_diet,
)
from backend.app.services.eta_service import haversine_km, resolve_delivery_coords
from backend.app.services.pricing_service import calculate_totals


def get_or_create_cart(db: Session, user: User) -> Cart:
    """Return the user's single active cart, creating one if it does not exist."""
    stmt = (
        select(Cart)
        .options(joinedload(Cart.items))
        .where(Cart.user_id == user.id)
    )
    cart = db.scalar(stmt)
    if cart is None:
        cart = Cart(user_id=user.id, subtotal=0.0, delivery_fee=0.0, total=0.0)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def invalidate_cart_confirmations(db: Session, cart_id: str) -> None:
    """Invalidate all unused confirmations for a cart after any mutation."""
    db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.cart_id == cart_id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.invalidated.is_(False),
        )
        .values(invalidated=True)
    )


def recalculate_cart(db: Session, cart: Cart, user: User) -> Cart:
    """Recalculate cart subtotal, delivery fee, and total."""
    if not cart.items:
        cart.restaurant_id = None
        cart.subtotal = 0.0
        cart.delivery_fee = 0.0
        cart.total = 0.0
    else:
        subtotal = sum(item.unit_price * item.quantity for item in cart.items)
        distance_km = 0.0
        if cart.restaurant_id:
            restaurant = db.get(Restaurant, cart.restaurant_id)
            if restaurant is not None:
                lat, lng = resolve_delivery_coords(user.profile, fallback_city=restaurant.city)
                distance_km = haversine_km(restaurant.lat, restaurant.lng, lat, lng)
        sub, fee, total = calculate_totals(subtotal, distance_km)
        cart.subtotal = sub
        cart.delivery_fee = fee
        cart.total = total

    invalidate_cart_confirmations(db, cart.id)
    db.add(cart)
    db.commit()
    db.refresh(cart)
    return cart


def compute_cart_state_hash(cart: Cart) -> str:
    """Compute a deterministic SHA-256 hash of the cart's items and totals."""
    items_payload = sorted(
        [
            {
                "dish_id": item.dish_id,
                "quantity": item.quantity,
                "unit_price": round(item.unit_price, 2),
            }
            for item in cart.items
        ],
        key=lambda x: x["dish_id"],
    )
    payload = {
        "restaurant_id": cart.restaurant_id,
        "items": items_payload,
        "total": round(cart.total, 2),
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def add_to_cart(db: Session, user: User, dish_id: str, quantity: int) -> Cart:
    """Validate restaurant, diet, and allergens, then add dish to the user's cart."""
    if quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Quantity must be greater than 0",
        )

    dish = db.get(Dish, dish_id)
    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found",
        )

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if restaurant is None or not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Restaurant is currently closed and cannot accept orders",
        )

    if user.profile is not None:
        if not is_dish_compatible_with_diet(dish, user.profile.diet):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dish '{dish.name}' violates your '{user.profile.diet}' dietary preference",
            )
        conflicts = has_allergen_conflict(dish, user.profile.allergens)
        if conflicts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dish '{dish.name}' contains restricted allergens: {', '.join(conflicts)}",
            )

    cart = get_or_create_cart(db, user)
    if cart.restaurant_id is not None and cart.restaurant_id != restaurant.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart already contains items from another restaurant. Clear cart first.",
        )

    cart.restaurant_id = restaurant.id
    existing_item = next((i for i in cart.items if i.dish_id == dish.id), None)
    if existing_item is not None:
        existing_item.quantity += quantity
        existing_item.unit_price = dish.price
        existing_item.line_total = round(existing_item.unit_price * existing_item.quantity, 2)
    else:
        new_item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            dish_name=dish.name,
            unit_price=dish.price,
            quantity=quantity,
            line_total=round(dish.price * quantity, 2),
        )
        cart.items.append(new_item)

    return recalculate_cart(db, cart, user)


def update_cart_item(db: Session, user: User, dish_id: str, quantity: int) -> Cart:
    """Update quantity of a cart item, or remove it if quantity <= 0."""
    cart = get_or_create_cart(db, user)
    item = next((i for i in cart.items if i.dish_id == dish_id), None)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' is not in your cart",
        )

    if quantity <= 0:
        cart.items.remove(item)
        db.delete(item)
    else:
        item.quantity = quantity
        item.line_total = round(item.unit_price * quantity, 2)

    return recalculate_cart(db, cart, user)


def remove_cart_item(db: Session, user: User, dish_id: str) -> Cart:
    """Remove a dish from the user's cart."""
    return update_cart_item(db, user, dish_id, 0)


def clear_cart(db: Session, user: User) -> Cart:
    """Remove all items from the user's cart."""
    cart = get_or_create_cart(db, user)
    for item in list(cart.items):
        db.delete(item)
    cart.items.clear()
    return recalculate_cart(db, cart, user)
