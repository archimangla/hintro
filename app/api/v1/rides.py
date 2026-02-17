from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.db import get_db
from app.models.ride_request import RideRequest
from app.models.trip_ride import TripRide
from app.schemas.rides import (
    RideAssignment,
    RideCancelResponse,
    RideCreateRequest,
    RideCreateResponse,
    RideResponse,
)
from app.services.matching import cancel_ride, create_and_assign_ride


router = APIRouter(prefix="/rides")


@router.post("", response_model=RideCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_ride(payload: RideCreateRequest, db: AsyncSession = Depends(get_db)) -> RideCreateResponse:
    result = await create_and_assign_ride(
        db,
        passenger_id=payload.passenger_id,
        dest_lat=payload.destination.lat,
        dest_lon=payload.destination.lon,
        seats_required=payload.seats_required,
        luggage_units=payload.luggage_units,
        detour_tolerance_ratio=payload.detour_tolerance_ratio,
    )

    return RideCreateResponse(
        ride_request_id=result.ride_request.id,
        status=result.ride_request.status,
        created_at=result.ride_request.created_at,
        assignment=RideAssignment(
            trip_id=result.trip.id,
            quoted_price=float(result.trip_ride.quoted_price),
            currency=result.trip_ride.currency,
            dropoff_sequence=result.trip_ride.dropoff_sequence,
            planned_dropoff_order=result.plan.dropoff_order,
        ),
    )


@router.get("/{ride_request_id}", response_model=RideResponse)
async def get_ride(ride_request_id: str, db: AsyncSession = Depends(get_db)) -> RideResponse:
    q = (
        select(RideRequest)
        .where(RideRequest.id == ride_request_id)
        .options(selectinload(RideRequest.trip_link))
    )
    ride = (await db.execute(q)).scalars().one_or_none()
    if ride is None:
        raise HTTPException(status_code=404, detail="ride_not_found")

    link = ride.trip_link
    return RideResponse(
        ride_request_id=ride.id,
        passenger_id=ride.passenger_id,
        status=ride.status,
        destination={"lat": ride.dest_lat, "lon": ride.dest_lon},
        seats_required=ride.seats_required,
        luggage_units=ride.luggage_units,
        detour_tolerance_ratio=ride.detour_tolerance_ratio,
        created_at=ride.created_at,
        updated_at=ride.updated_at,
        trip_id=link.trip_id if link else None,
        quoted_price=float(link.quoted_price) if link else None,
        currency=link.currency if link else None,
        dropoff_sequence=link.dropoff_sequence if link else None,
    )


@router.post("/{ride_request_id}/cancel", response_model=RideCancelResponse)
async def cancel_ride_endpoint(ride_request_id: str, db: AsyncSession = Depends(get_db)) -> RideCancelResponse:
    try:
        ride, cancelled = await cancel_ride(db, ride_request_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="ride_not_found")

    return RideCancelResponse(ride_request_id=ride.id, status=ride.status, cancelled=cancelled)

