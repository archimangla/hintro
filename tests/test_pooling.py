from __future__ import annotations

from app.services.pooling import PassengerPoint, best_insertion, compute_route_plan, is_plan_feasible


def test_best_insertion_keeps_detours_feasible():
    passengers = [
        PassengerPoint("a", 28.7041, 77.1025, 0.50),
        PassengerPoint("b", 28.5355, 77.3910, 0.50),
        PassengerPoint("c", 28.4595, 77.0266, 0.50),
    ]

    current_order = ["a", "b"]
    plan = best_insertion(passengers, current_order, "c")
    assert plan is not None
    assert set(plan.dropoff_order) == {"a", "b", "c"}
    assert is_plan_feasible(passengers, plan)


def test_compute_route_plan_has_consistent_maps():
    passengers = [
        PassengerPoint("a", 28.7041, 77.1025, 0.25),
        PassengerPoint("b", 28.5355, 77.3910, 0.25),
    ]
    plan = compute_route_plan(passengers, ["a", "b"])
    assert plan.per_passenger_km_to_dropoff["a"] <= plan.per_passenger_km_to_dropoff["b"]
    assert set(plan.per_passenger_direct_km.keys()) == {"a", "b"}

