from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class Location(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)


class RideCreateRequest(BaseModel):
    passenger_id: str = Field(..., min_length=1, max_length=128)
    destination: Location
    seats_required: int = Field(1, ge=1, le=6)
    luggage_units: int = Field(0, ge=0, le=12)
    detour_tolerance_ratio: float = Field(0.25, ge=0.0, le=2.0)


class RideAssignment(BaseModel):
    trip_id: str
    quoted_price: float
    currency: str
    dropoff_sequence: int
    planned_dropoff_order: list[str]


class RideCreateResponse(BaseModel):
    ride_request_id: str
    status: str
    created_at: datetime
    assignment: RideAssignment


class RideResponse(BaseModel):
    ride_request_id: str
    passenger_id: str
    status: str
    destination: Location
    seats_required: int
    luggage_units: int
    detour_tolerance_ratio: float
    created_at: datetime
    updated_at: datetime
    trip_id: str | None = None
    quoted_price: float | None = None
    currency: str | None = None
    dropoff_sequence: int | None = None


class RideCancelResponse(BaseModel):
    ride_request_id: str
    status: str
    cancelled: bool

