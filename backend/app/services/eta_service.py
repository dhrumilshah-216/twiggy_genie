import math
from backend.app.models.restaurant import Restaurant
from backend.app.models.user import UserProfile

# Deterministic urban delivery speed assumption (24 km/h = 0.4 km/min)
TRAVEL_SPEED_KMPH = 24.0
MIN_TRAVEL_MINUTES = 5

CITY_DEFAULT_COORDS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in kilometers between two lat/lng points."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def resolve_delivery_coords(
    profile: UserProfile | None,
    fallback_city: str | None = None,
) -> tuple[float, float]:
    """Return user delivery coordinates or city-specific default coordinates."""
    if profile is not None and profile.lat is not None and profile.lng is not None:
        return (profile.lat, profile.lng)

    city_key = (
        (profile.city if profile is not None else fallback_city) or "bengaluru"
    ).strip().lower()
    return CITY_DEFAULT_COORDS.get(city_key, CITY_DEFAULT_COORDS["bengaluru"])


def estimate_travel_minutes(
    restaurant: Restaurant,
    delivery_lat: float,
    delivery_lng: float,
) -> int:
    """Estimate travel time in minutes using Haversine distance and deterministic speed."""
    dist_km = haversine_km(restaurant.lat, restaurant.lng, delivery_lat, delivery_lng)
    minutes = math.ceil((dist_km / TRAVEL_SPEED_KMPH) * 60.0)
    return max(MIN_TRAVEL_MINUTES, minutes)


def estimate_eta_minutes(
    restaurant: Restaurant,
    prep_minutes: int,
    delivery_lat: float,
    delivery_lng: float,
) -> int:
    """Total ETA = dish preparation time + estimated travel time."""
    return int(prep_minutes) + estimate_travel_minutes(restaurant, delivery_lat, delivery_lng)
