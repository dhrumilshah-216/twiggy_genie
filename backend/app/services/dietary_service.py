from backend.app.models.restaurant import Dish


def is_dish_compatible_with_diet(dish: Dish, diet: str) -> bool:
    """Check whether a dish satisfies the user's dietary preference."""
    normalized_diet = diet.strip().lower()
    if normalized_diet == "jain":
        return dish.veg_type == "veg" and dish.jain_friendly
    if normalized_diet == "veg":
        return dish.veg_type == "veg"
    if normalized_diet == "eggetarian":
        return dish.veg_type in {"veg", "egg"}
    if normalized_diet == "nonveg":
        return True
    return False


def has_allergen_conflict(dish: Dish, user_allergens: list[str]) -> list[str]:
    """Return any overlapping allergens between the dish and the user's allergen list.

    Never interprets missing (None) allergen data as safe when the user has allergens.
    """
    if not user_allergens:
        return []
    user_set = {a.strip().lower() for a in user_allergens if a and a.strip()}
    if not user_set:
        return []
    if dish.allergens is None:
        return ["unknown_allergens"]
    dish_allergens = {a.strip().lower() for a in dish.allergens if a and a.strip()}
    return sorted(dish_allergens.intersection(user_set))
