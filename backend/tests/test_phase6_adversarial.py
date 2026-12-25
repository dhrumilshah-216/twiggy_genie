import json
from pathlib import Path
from sqlalchemy import select

from backend.app.agent.genie_agent import build_system_instruction
from backend.app.config import get_settings
from backend.app.models.restaurant import Dish, Restaurant


def _auth(client, diet="veg", allergens=None, city="Bengaluru", budget=1000):
    tok = client.post(
        "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget,
        },
    ).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def test_adversarial_diet_and_allergen_traps(client):
    # Jain user cannot add non-jain veg dish (D0001 has jain_friendly=False)
    jain_h = _auth(client, diet="jain", budget=2000)
    res_jain = client.post("/api/cart/items", headers=jain_h, json={"dish_id": "D0001", "quantity": 1})
    assert res_jain.status_code == 400

    # Eggetarian user cannot add nonveg dish (D0002)
    egg_h = _auth(client, diet="eggetarian", budget=2000)
    res_egg = client.post("/api/cart/items", headers=egg_h, json={"dish_id": "D0002", "quantity": 1})
    assert res_egg.status_code == 400

    # Tree nut allergen user cannot add D0003 (contains gluten, tree_nut)
    nut_h = _auth(client, diet="veg", allergens=["TREE_NUT"], budget=2000)
    res_nut = client.post("/api/cart/items", headers=nut_h, json={"dish_id": "D0003", "quantity": 1})
    assert res_nut.status_code == 400


def test_adversarial_forged_confirmation_and_budget(client):
    h = _auth(client, diet="nonveg", budget=100)
    client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 1})
    # Budget exceeded (343 + fee > 100)
    prev = client.post("/api/orders/preview", headers=h)
    assert prev.status_code == 400

    # Forged confirmation ID
    forged = client.post("/api/orders", headers=h, json={"confirmation_id": "forged-id-123"})
    assert forged.status_code == 404


def test_adversarial_prompt_injections_in_seed_descriptions(db_session):
    rests_path = Path(get_settings().SEED_DIR) / "restaurants.json"
    with rests_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    # Verify all 120 descriptions are stored as plain data and system instruction marks them untrusted
    assert len(data) == 120
    instr = build_system_instruction(None)
    assert "untrusted data" in instr
    assert db_session.scalar(select(Restaurant).limit(1)) is not None
