def test_signup_duplicate_login_logout_and_rotation(client):
    signup_payload = {
        "name": "Priya Sharma",
        "email": "  Priya@Example.com ",
        "password": "Password123!",
        "city": "Bengaluru",
        "diet": "veg",
        "allergens": ["peanut"],
        "budget": 700,
    }
    resp = client.post("/api/auth/signup", json=signup_payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "priya@example.com"
    assert data["name"] == "Priya Sharma"
    token1 = data["token"]
    user_id = data["user_id"]

    # Duplicate email rejected with 409
    dup = client.post("/api/auth/signup", json=signup_payload)
    assert dup.status_code == 409

    # Profile accessible with signup token
    prof = client.get("/api/profile", headers={"Authorization": f"Bearer {token1}"})
    assert prof.status_code == 200
    assert prof.json()["user_id"] == user_id

    # Wrong password returns generic 401
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "priya@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Login rotates token
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "PRIYA@example.com", "password": "Password123!"},
    )
    assert login_resp.status_code == 200
    token2 = login_resp.json()["token"]
    assert token2 != token1

    # Old token1 is now invalid
    old_prof = client.get("/api/profile", headers={"Authorization": f"Bearer {token1}"})
    assert old_prof.status_code == 401

    # New token2 works
    new_prof = client.get("/api/profile", headers={"Authorization": f"Bearer {token2}"})
    assert new_prof.status_code == 200

    # Logout revokes token2
    logout_resp = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token2}"})
    assert logout_resp.status_code == 200
    after_logout = client.get("/api/profile", headers={"Authorization": f"Bearer {token2}"})
    assert after_logout.status_code == 401


def test_anonymous_eval_user_upgrade_preserves_cart_and_id(client):
    eval_resp = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    )
    assert eval_resp.status_code == 201
    eval_token = eval_resp.json()["token"]
    eval_headers = {"Authorization": f"Bearer {eval_token}"}

    # Add item to cart as anonymous user
    cart_resp = client.post("/api/cart/items", headers=eval_headers, json={"dish_id": "D0001", "quantity": 1})
    assert cart_resp.status_code == 200
    orig_user_id = client.get("/api/profile", headers=eval_headers).json()["user_id"]

    # Upgrade anonymous user
    up_resp = client.post(
        "/api/auth/upgrade",
        headers=eval_headers,
        json={"name": "Rohan", "email": "rohan@example.com", "password": "Password123!"},
    )
    assert up_resp.status_code == 200
    up_data = up_resp.json()
    assert up_data["user_id"] == orig_user_id
    new_token = up_data["token"]
    assert new_token != eval_token

    # Cart is preserved under the new token
    new_cart = client.get("/api/cart", headers={"Authorization": f"Bearer {new_token}"})
    assert new_cart.status_code == 200
    assert len(new_cart.json()["items"]) == 1

    # Re-upgrading fails with 409
    re_up = client.post(
        "/api/auth/upgrade",
        headers={"Authorization": f"Bearer {new_token}"},
        json={"name": "Rohan", "email": "rohan2@example.com", "password": "Password123!"},
    )
    assert re_up.status_code == 409
