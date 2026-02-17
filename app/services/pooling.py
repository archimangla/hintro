from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings
from app.services.geo import estimated_road_km


@dataclass(frozen=True)
class PassengerPoint:
    ride_request_id: str
    dest_lat: float
    dest_lon: float
    detour_tolerance_ratio: float


@dataclass(frozen=True)
class RoutePlan:
    dropoff_order: list[str]
    total_km: float
    per_passenger_km_to_dropoff: dict[str, float]
    per_passenger_direct_km: dict[str, float]


def compute_route_plan(passengers: list[PassengerPoint], dropoff_order: list[str]) -> RoutePlan:
    by_id = {p.ride_request_id: p for p in passengers}
    airport_lat = settings.airport_lat
    airport_lon = settings.airport_lon

    total = 0.0
    per_to_dropoff: dict[str, float] = {}
    per_direct: dict[str, float] = {}

    prev_lat = airport_lat
    prev_lon = airport_lon

    for rid in dropoff_order:
        p = by_id[rid]
        segment = estimated_road_km(prev_lat, prev_lon, p.dest_lat, p.dest_lon)
        total += segment
        per_to_dropoff[rid] = total
        prev_lat, prev_lon = p.dest_lat, p.dest_lon

    for p in passengers:
        per_direct[p.ride_request_id] = estimated_road_km(airport_lat, airport_lon, p.dest_lat, p.dest_lon)

    return RoutePlan(
        dropoff_order=list(dropoff_order),
        total_km=total,
        per_passenger_km_to_dropoff=per_to_dropoff,
        per_passenger_direct_km=per_direct,
    )


def detour_ratio(shared_km: float, direct_km: float) -> float:
    if direct_km <= 1e-9:
        return 0.0
    return max(0.0, (shared_km - direct_km) / direct_km)


def is_plan_feasible(passengers: list[PassengerPoint], plan: RoutePlan) -> bool:
    tol = {p.ride_request_id: p.detour_tolerance_ratio for p in passengers}
    for rid, shared_to_dropoff in plan.per_passenger_km_to_dropoff.items():
        direct = plan.per_passenger_direct_km[rid]
        if detour_ratio(shared_to_dropoff, direct) > tol[rid]:
            return False
    return True


def total_deviation_km(passengers: list[PassengerPoint], plan: RoutePlan) -> float:
    dev = 0.0
    for p in passengers:
        shared_to_dropoff = plan.per_passenger_km_to_dropoff[p.ride_request_id]
        direct = plan.per_passenger_direct_km[p.ride_request_id]
        dev += max(0.0, shared_to_dropoff - direct)
    return dev


def best_insertion(passengers: list[PassengerPoint], current_order: list[str], new_passenger_id: str) -> RoutePlan | None:
    """
    Heuristic for incremental pooling.

    For a cab with k passengers, evaluates k+1 insertion positions for the new passenger and
    chooses the feasible plan that minimizes total passenger deviation.

    Complexity: O(k^2) for computing plans, but k is bounded by cab capacity (<= 4 by default).
    """
    if new_passenger_id in current_order:
        return None

    best: RoutePlan | None = None
    best_cost = float("inf")

    for pos in range(len(current_order) + 1):
        order = list(current_order)
        order.insert(pos, new_passenger_id)
        plan = compute_route_plan(passengers, order)
        if not is_plan_feasible(passengers, plan):
            continue
        cost = total_deviation_km(passengers, plan)
        if cost < best_cost:
            best_cost = cost
            best = plan

    return best

