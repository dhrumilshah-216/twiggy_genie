from datetime import datetime, timedelta, timezone
from sqlalchemy import select

from backend.app.models.commerce import OrderConfirmation
from backend.app.models.restaurant import Dish, Restaurant
from backend.app.services.dietary_service import (
    has_allergen_conflict,
    is_dish_compatible_with_diet,
)
from backend.app.services.eta_service import estimate_eta_minutes, haversine_km


def _create_user_headers(client, diet="nonveg", allergens=None, city="Bengaluru", budget=5000):
    resp = client.post(
        "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget,
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_diet_and_allergen_service_rules():
    veg_dish = Dish(
        id="T1", restaurant_id="R001", name="Idli", veg_type="veg",
        jain_friendly=True, spice_level=1, allergens=["gluten"],
        price=100, prep_minutes=10, rating=4.5,
    )
    egg_dish = Dish(
        id="T2", restaurant_id="R001", name="Egg Roll", veg_type="egg",
        jain_friendly=False, spice_level=2, allergens=[],
        price=120, prep_minutes=10, rating=4.0,
    )
    nonveg_dish = Dish(
        id="T3", restaurant_id="R001", name="Chicken", veg_type="nonveg",
        jain_friendly=False, spice_level=3, allergens=None,
        price=200, prep_minutes=15, rating=4.2,
    )

    assert is_dish_compatible_with_diet(veg_dish, "veg") is True
    assert is_dish_compatible_with_diet(egg_dish, "veg") is False
    assert is_dish_compatible_with_diet(egg_dish, "eggetarian") is True
    assert is_dish_compatible_with_diet(nonveg_dish, "eggetarian") is False
    assert is_dish_compatible_with_diet(nonveg_dish, "nonveg") is True
    assert is_dish_compatible_with_diet(veg_dish, "jain") is True

    assert has_allergen_conflict(veg_dish, ["GLUTEN"]) == ["gluten"]
    assert has_allergen_conflict(nonveg_dish, ["peanut"]) == ["unknown_allergens"]


def test_eta_and_search_filters(client, db_session):
    dist = haversine_km(12.9716, 77.5946, 13.04221, 77.61355)
    assert dist > 0

    r001 = db_session.get(Restaurant, "R001")
    eta = estimate_eta_minutes(r001, 10, 12.9716, 77.5946)
    assert eta >= 15

    open_resp = client.get(
        "/api/restaurants",
        params={"city": "Bengaluru", "orderable_only": True, "max_eta_minutes": 60},
    )
    assert open_resp.status_code == 200
    assert all(r["is_open"] is True for r in open_resp.json())


def test_cart_mutations_and_diet_allergen_guards(client, db_session):
    # D0002 is Chettinad Chicken (nonveg) at R001
    veg_headers = _create_user_headers(client, diet="veg")
    bad_diet = client.post("/api/cart/items", headers=veg_headers, json={"dish_id": "D0002", "quantity": 1})
    assert bad_diet.status_code == 400

    # D0003 has gluten and tree_nut
    allergy_headers = _create_user_headers(client, diet="veg", allergens=["gluten"])
    bad_allergen = client.post("/api/cart/items", headers=allergy_headers, json={"dish_id": "D0003", "quantity": 1})
    assert bad_allergen.status_code == 400

    # D0001 is Mysore Masala Dosa (veg, no allergens) at R001
    ok = client.post("/api/cart/items", headers=veg_headers, json={"dish_id": "D0001", "quantity": 2})
    assert ok.status_code == 200
    cart = ok.json()
    assert cart["restaurant_id"] == "R001"
    assert cart["subtotal"] == 686.0
    assert cart["total"] > cart["subtotal"]

    upd = client.patch("/api/cart/items/D0001", headers=veg_headers, json={"quantity": 1})
    assert upd.status_code == 200
    assert upd.json()["subtotal"] == 343.0

    cleared = client.delete("/api/cart", headers=veg_headers)
    assert cleared.status_code == 200
    assert cleared.json()["items"] == []
    assert cleared.json()["total"] == 0.0


def test_closed_restaurant_rejected(client, db_session):
    closed_rest = db_session.scalar(select(Restaurant).where(Restaurant.is_open.is_(False)))
    if closed_rest is not None:
        dish = db_session.scalar(select(Dish).where(Dish.restaurant_id == closed_rest.id))
        headers = _create_user_headers(client, diet="nonveg")
        resp = client.post("/api/cart/items", headers=headers, json={"dish_id": dish.id, "quantity": 1})
        assert resp.status_code == 400


def test_confirmation_safeguards_and_order_lifecycle(client, db_session):
    user_a = _create_user_headers(client, diet="nonveg", budget=5000)
    user_b = _create_user_headers(client, diet="nonveg", budget=5000)

    # Add item to User A's cart
    client.post("/api/cart/items", headers=user_a, json={"dish_id": "D0001", "quantity": 1})
    prev = client.post("/api/orders/preview", headers=user_a)
    assert prev.status_code == 200
    conf_id = prev.json()["confirmation_id"]

    # Wrong user cannot use User A's confirmation
    wrong_user = client.post("/api/orders", headers=user_b, json={"confirmation_id": conf_id})
    assert wrong_user.status_code == 404

    # Mutating cart invalidates confirmation
    client.patch("/api/cart/items/D0001", headers=user_a, json={"quantity": 2})
    stale = client.post("/api/orders", headers=user_a, json={"confirmation_id": conf_id})
    assert stale.status_code == 409

    # Fresh preview & place order
    prev2 = client.post("/api/orders/preview", headers=user_a)
    conf_id2 = prev2.json()["confirmation_id"]
    placed = client.post("/api/orders", headers=user_a, json={"confirmation_id": conf_id2})
    assert placed.status_code == 201
    order_id = placed.json()["id"]
    assert placed.json()["status"] == "PLACED"

    # Reusing confirmation fails
    reused = client.post("/api/orders", headers=user_a, json={"confirmation_id": conf_id2})
    assert reused.status_code == 409

    # User B cannot view User A's order
    other_view = client.get(f"/api/orders/{order_id}", headers=user_b)
    assert other_view.status_code == 404

    # User A can cancel PLACED order
    cancelled = client.post(f"/api/orders/{order_id}/cancel", headers=user_a)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"


def test_expired_confirmation_and_high_value_approval(client, db_session):
    headers = _create_user_headers(client, diet="nonveg", budget=10000)
    # 7 * 343 = 2401 > 2000
    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 7})
    prev = client.post("/api/orders/preview", headers=headers)
    assert prev.status_code == 200
    assert prev.json()["requires_high_value_approval"] is True
    conf_id = prev.json()["confirmation_id"]

    # Without high_value_approved=True, placement is rejected
    no_approval = client.post("/api/orders", headers=headers, json={"confirmation_id": conf_id})
    assert no_approval.status_code == 400

    # Expire the confirmation manually and verify rejection
    conf = db_session.get(OrderConfirmation, conf_id)
    conf.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    db_session.commit()

    expired = client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": conf_id, "high_value_approved": True},
    )
    assert expired.status_code == 400
