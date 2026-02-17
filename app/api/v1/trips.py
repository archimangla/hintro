from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.db import get_db
from app.models.trip import Trip
from app.models.trip_ride import TripRide
from app.schemas.trips import TripResponse, TripRideItem


router = APIRouter(prefix="/trips")


@router.get("/{trip_id}", response_model=TripResponse)
async def get_trip(trip_id: str, db: AsyncSession = Depends(get_db)) -> TripResponse:
    q = select(Trip).where(Trip.id == trip_id).options(selectinload(Trip.ride_links).selectinload(TripRide.ride_request))
    trip = (await db.execute(q)).scalars().one_or_none()
    if trip is None:
        raise HTTPException(status_code=404, detail="trip_not_found")

    order = []
    if trip.route_plan and isinstance(trip.route_plan, dict):
        order = [str(x) for x in (trip.route_plan.get("dropoff_order") or [])]

    rides = []
    links = sorted(trip.ride_links, key=lambda x: x.dropoff_sequence)
    for link in links:
        rr = link.ride_request
        if rr is None:
            continue
        rides.append(
            TripRideItem(
                ride_request_id=rr.id,
                passenger_id=rr.passenger_id,
                dropoff_sequence=link.dropoff_sequence,
                destination_lat=rr.dest_lat,
                destination_lon=rr.dest_lon,
                seats_required=rr.seats_required,
                luggage_units=rr.luggage_units,
                detour_tolerance_ratio=rr.detour_tolerance_ratio,
                quoted_price=float(link.quoted_price),
                currency=link.currency,
            )
        )

    return TripResponse(
        trip_id=trip.id,
        status=trip.status,
        capacity_seats=trip.capacity_seats,
        capacity_luggage=trip.capacity_luggage,
        used_seats=trip.used_seats,
        used_luggage=trip.used_luggage,
        planned_dropoff_order=order,
        created_at=trip.created_at,
        updated_at=trip.updated_at,
        rides=rides,
    )

