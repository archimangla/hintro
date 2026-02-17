from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PriceQuote:
    price: float
    currency: str = "INR"


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def compute_price_inr(
    direct_km: float,
    shared_party_size: int,
    demand_multiplier: float,
    detour_ratio: float,
) -> float:
    """
    Dynamic pricing (simple, explainable, tunable):
    - Base fare + distance component (direct distance, not shared distance).
    - Sharing discount grows with party size.
    - Demand multiplier increases/decreases price based on load.
    - Small detour compensation to keep pricing fair when detours are near tolerance.
    """
    base_fare = 80.0
    per_km = 18.0

    raw = base_fare + per_km * max(0.5, direct_km)

    share_discount = clamp(0.10 * (shared_party_size - 1), 0.0, 0.35)
    detour_comp = clamp(0.15 * detour_ratio, 0.0, 0.20)  # add up to +20% for large detours

    price = raw * (1.0 - share_discount) * clamp(demand_multiplier, 0.8, 2.0) * (1.0 + detour_comp)
    return round(price, 2)

