HIGH_VALUE_THRESHOLD = 2000.0
BASE_DELIVERY_FEE = 25.0
PER_KM_FEE = 5.0


def calculate_delivery_fee(subtotal: float, distance_km: float = 0.0) -> float:
    """Calculate transparent delivery fee based on subtotal and distance."""
    if subtotal <= 0:
        return 0.0
    fee = BASE_DELIVERY_FEE + round(max(0.0, distance_km) * PER_KM_FEE)
    return float(fee)


def calculate_totals(subtotal: float, distance_km: float = 0.0) -> tuple[float, float, float]:
    """Return (subtotal, delivery_fee, total) rounded to 2 decimal places."""
    clean_sub = round(subtotal, 2)
    fee = round(calculate_delivery_fee(clean_sub, distance_km), 2)
    total = round(clean_sub + fee, 2)
    return clean_sub, fee, total
