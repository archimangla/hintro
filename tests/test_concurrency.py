from __future__ import annotations

import asyncio

import pytest
from sqlalchemy import select

from app.models.enums import TripStatus
from app.models.ride_request import RideRequest
from app.models.trip import Trip
from app.models.trip_ride import TripRide
from app.services.matching import create_and_assign_ride


@pytest.mark.asyncio
async def test_concurrent_assignments_do_not_overbook(sessionmaker):
    seed_trip_id: str
    async with sessionmaker() as s:
        async with s.begin():
            trip = Trip(
                status=TripStatus.OPEN.value,
                capacity_seats=4,
                capacity_luggage=100,
                used_seats=1,
                used_luggage=0,
                route_plan=None,
            )
            s.add(trip)
            await s.flush()

            rr0 = RideRequest(
                passenger_id="seed",
                dest_lat=28.61,
                dest_lon=77.20,
                seats_required=1,
                luggage_units=0,
                detour_tolerance_ratio=1.0,
                status="ASSIGNED",
            )
            s.add(rr0)
            await s.flush()

            link0 = TripRide(
                trip_id=trip.id,
                ride_request_id=rr0.id,
                dropoff_sequence=0,
                quoted_price=100.0,
                currency="INR",
            )
            s.add(link0)
            trip.route_plan = {"dropoff_order": [rr0.id]}
            seed_trip_id = trip.id

    async def make_request(i: int):
        async with sessionmaker() as s2:
            return await create_and_assign_ride(
                s2,
                passenger_id=f"p{i}",
                dest_lat=28.7041,
                dest_lon=77.1025,
                seats_required=1,
                luggage_units=0,
                detour_tolerance_ratio=1.0,
            )

    results = await asyncio.gather(*[make_request(i) for i in range(12)])
    assert len(results) == 12

    async with sessionmaker() as s3:
        q = select(Trip).where(Trip.status.in_([TripStatus.OPEN.value, TripStatus.CANCELLED.value, TripStatus.CLOSED.value]))
        trips = list((await s3.execute(q)).scalars().all())
        assert trips
        for t in trips:
            assert t.used_seats <= t.capacity_seats

        seed_trip = next(t for t in trips if t.id == seed_trip_id)
        assert seed_trip.used_seats == seed_trip.capacity_seats

        q2 = select(TripRide)
        links = list((await s3.execute(q2)).scalars().all())
        # +1 for seed ride
        assert len(links) == 13

