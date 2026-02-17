from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class TripRideItem(BaseModel):
    ride_request_id: str
    passenger_id: str
    dropoff_sequence: int
    destination_lat: float
    destination_lon: float
    seats_required: int
    luggage_units: int
    detour_tolerance_ratio: float
    quoted_price: float
    currency: str


class TripResponse(BaseModel):
    trip_id: str
    status: str
    capacity_seats: int
    capacity_luggage: int
    used_seats: int
    used_luggage: int
    planned_dropoff_order: list[str]
    created_at: datetime
    updated_at: datetime
    rides: list[TripRideItem]

