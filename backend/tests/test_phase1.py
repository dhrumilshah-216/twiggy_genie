from sqlalchemy import func, select

from backend.app.models.restaurant import Dish, Restaurant
from backend.app.models.user import User
from backend.app.security.tokens import hash_token
from backend.app.services.seed_service import seed_database


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_dataset_counts_and_original_ids(db_session):
    restaurant_count = db_session.scalar(select(func.count()).select_from(Restaurant))
    dish_count = db_session.scalar(select(func.count()).select_from(Dish))
    assert restaurant_count == 120
    assert dish_count == 3000

    assert db_session.get(Restaurant, "R001") is not None
    assert db_session.get(Restaurant, "R120") is not None
    assert db_session.get(Dish, "D0001") is not None
    assert db_session.get(Dish, "D3000") is not None


def test_idempotent_seeding(db_session):
    result = seed_database(db_session)
    assert result == {"restaurants_added": 0, "dishes_added": 0}


def test_eval_token_creates_fresh_users_and_hashes_token(client, db_session):
    payload = {
        "diet": "veg",
        "allergens": ["Peanut", "gluten"],
        "city": "Bengaluru",
        "budget": 500,
    }
    resp1 = client.post("/api/eval/token", json=payload)
    resp2 = client.post("/api/eval/token", json=payload)

    assert resp1.status_code == 201
    assert resp2.status_code == 201
    token1 = resp1.json()["token"]
    token2 = resp2.json()["token"]
    assert token1 != token2

    user1 = db_session.scalar(select(User).where(User.token_hash == hash_token(token1)))
    user2 = db_session.scalar(select(User).where(User.token_hash == hash_token(token2)))
    assert user1 is not None
    assert user2 is not None
    assert user1.id != user2.id
    assert user1.token_hash != token1


def test_authentication_and_profile_endpoints(client):
    unauth = client.get("/api/profile")
    assert unauth.status_code == 401
    assert "error" in unauth.json()

    invalid = client.get("/api/profile", headers={"Authorization": "Bearer invalid-token"})
    assert invalid.status_code == 401

    token_resp = client.post(
        "/api/eval/token",
        json={"diet": "jain", "allergens": ["dairy"], "city": "Mumbai", "budget": 400},
    )
    token = token_resp.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    profile_resp = client.get("/api/profile", headers=headers)
    assert profile_resp.status_code == 200
    data = profile_resp.json()
    assert data["diet"] == "jain"
    assert data["allergens"] == ["dairy"]
    assert data["city"] == "Mumbai"
    assert data["budget"] == 400.0
    assert data["address"] is None

    patch_resp = client.patch(
        "/api/profile",
        headers=headers,
        json={"address": "221B Baker Street, Mumbai", "budget": 650, "diet": "veg"},
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["address"] == "221B Baker Street, Mumbai"
    assert updated["budget"] == 650.0
    assert updated["diet"] == "veg"


def test_invalid_inputs_return_structured_422(client):
    bad_diet = client.post(
        "/api/eval/token",
        json={"diet": "keto", "allergens": [], "city": "Delhi", "budget": 300},
    )
    assert bad_diet.status_code == 422
    assert bad_diet.json()["error"]["code"] == 422

    bad_budget = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Delhi", "budget": -10},
    )
    assert bad_budget.status_code == 422

    bad_city = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "   ", "budget": 300},
    )
    assert bad_city.status_code == 422


def test_restaurant_read_endpoints(client):
    list_resp = client.get("/api/restaurants")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 120

    city_resp = client.get("/api/restaurants", params={"city": "Bengaluru"})
    assert city_resp.status_code == 200
    assert all(r["city"] == "Bengaluru" for r in city_resp.json())

    r001_resp = client.get("/api/restaurants/R001")
    assert r001_resp.status_code == 200
    assert r001_resp.json()["id"] == "R001"

    menu_resp = client.get("/api/restaurants/R001/menu")
    assert menu_resp.status_code == 200
    dishes = menu_resp.json()
    assert len(dishes) == 25
    assert dishes[0]["id"] == "D0001"

    missing_resp = client.get("/api/restaurants/R999")
    assert missing_resp.status_code == 404
