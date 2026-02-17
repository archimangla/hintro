from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import and_, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.enums import RideRequestStatus, TripStatus
from app.models.ride_request import RideRequest
from app.models.trip import Trip
from app.models.trip_ride import TripRide
from app.services.pooling import PassengerPoint, RoutePlan, best_insertion, compute_route_plan, detour_ratio
from app.services.pricing import compute_price_inr


@dataclass(frozen=True)
class AssignmentResult:
    ride_request: RideRequest
    trip: Trip
    trip_ride: TripRide
    plan: RoutePlan


async def _demand_multiplier(session: AsyncSession) -> float:
    window_seconds = 60
    target_rps = 100.0
    target_rpm = target_rps * 60.0

    cutoff = func.now() - text(f"interval '{int(window_seconds)} seconds'")

    q = select(func.count(RideRequest.id)).where(
        and_(
            RideRequest.created_at >= cutoff,
            RideRequest.status.in_([RideRequestStatus.PENDING.value, RideRequestStatus.ASSIGNED.value]),
        )
    )
    rpm = float((await session.execute(q)).scalar_one())

    alpha = 0.5
    mult = 1.0 + alpha * ((rpm - target_rpm) / target_rpm)
    return max(0.8, min(2.0, mult))


def _passenger_points(existing: list[TripRide], new_ride: RideRequest | None = None) -> list[PassengerPoint]:
    points: list[PassengerPoint] = []
    for link in existing:
        rr = link.ride_request
        if rr is None:
            continue
        points.append(
            PassengerPoint(
                ride_request_id=rr.id,
                dest_lat=rr.dest_lat,
                dest_lon=rr.dest_lon,
                detour_tolerance_ratio=rr.detour_tolerance_ratio,
            )
        )
    if new_ride is not None:
        points.append(
            PassengerPoint(
                ride_request_id=new_ride.id,
                dest_lat=new_ride.dest_lat,
                dest_lon=new_ride.dest_lon,
                detour_tolerance_ratio=new_ride.detour_tolerance_ratio,
            )
        )
    return points


def _current_order(trip: Trip) -> list[str]:
    if trip.route_plan and isinstance(trip.route_plan, dict) and isinstance(trip.route_plan.get("dropoff_order"), list):
        return [str(x) for x in trip.route_plan["dropoff_order"]]
    return [link.ride_request_id for link in sorted(trip.ride_links, key=lambda x: x.dropoff_sequence)]


def _plan_for_new_trip(ride: RideRequest) -> RoutePlan:
    pts = [
        PassengerPoint(
            ride_request_id=ride.id,
            dest_lat=ride.dest_lat,
            dest_lon=ride.dest_lon,
            detour_tolerance_ratio=ride.detour_tolerance_ratio,
        )
    ]
    return compute_route_plan(pts, [ride.id])


async def create_and_assign_ride(
    session: AsyncSession,
    *,
    passenger_id: str,
    dest_lat: float,
    dest_lon: float,
    seats_required: int,
    luggage_units: int,
    detour_tolerance_ratio: float,
) -> AssignmentResult:
    """
    Creates a ride request and immediately assigns it to an OPEN trip (or creates a new trip).

    Concurrency strategy:
    - Trip rows are locked with SELECT ... FOR UPDATE during assignment.
    - Assignment updates are transactional to avoid overbooking seats/luggage.
    - Unique constraint on trip_rides.ride_request_id prevents double-assignment.
    """
    async with session.begin():
        ride = RideRequest(
            passenger_id=passenger_id,
            dest_lat=dest_lat,
            dest_lon=dest_lon,
            seats_required=seats_required,
            luggage_units=luggage_units,
            detour_tolerance_ratio=detour_tolerance_ratio,
            status=RideRequestStatus.PENDING.value,
        )
        session.add(ride)
        await session.flush()

        demand_mult = await _demand_multiplier(session)

        candidate_trips = await _fetch_candidate_trips(session, ride)
        ranked = _rank_trips_by_best_plan(candidate_trips, ride)

        for trip_id, plan in ranked:
            result = await _try_assign_to_trip(session, ride, trip_id=trip_id, plan=plan, demand_mult=demand_mult)
            if result is not None:
                return result

        # create new trip
        trip = Trip(
            status=TripStatus.OPEN.value,
            capacity_seats=settings.max_seats_per_cab,
            capacity_luggage=settings.max_luggage_per_cab,
            used_seats=seats_required,
            used_luggage=luggage_units,
            route_plan={"dropoff_order": [ride.id]},
        )
        session.add(trip)
        await session.flush()

        plan = _plan_for_new_trip(ride)
        price = compute_price_inr(
            direct_km=plan.per_passenger_direct_km[ride.id],
            shared_party_size=1,
            demand_multiplier=demand_mult,
            detour_ratio=0.0,
        )

        link = TripRide(
            trip_id=trip.id,
            ride_request_id=ride.id,
            dropoff_sequence=0,
            quoted_price=price,
            currency="INR",
        )
        session.add(link)
        ride.status = RideRequestStatus.ASSIGNED.value
        return AssignmentResult(ride_request=ride, trip=trip, trip_ride=link, plan=plan)


async def _fetch_candidate_trips(session: AsyncSession, ride: RideRequest) -> list[Trip]:
    # Consider only OPEN trips with enough remaining capacity.
    q = (
        select(Trip)
        .where(
            and_(
                Trip.status == TripStatus.OPEN.value,
                (Trip.capacity_seats - Trip.used_seats) >= ride.seats_required,
                (Trip.capacity_luggage - Trip.used_luggage) >= ride.luggage_units,
            )
        )
        .options(selectinload(Trip.ride_links).selectinload(TripRide.ride_request))
        .order_by(Trip.created_at.desc())
        .limit(50)
    )
    trips = list((await session.execute(q)).scalars().unique().all())
    return trips


def _rank_trips_by_best_plan(trips: list[Trip], ride: RideRequest) -> list[tuple[str, RoutePlan]]:
    ranked: list[tuple[str, RoutePlan, float]] = []
    for trip in trips:
        existing_links = list(trip.ride_links)
        pts = _passenger_points(existing_links, new_ride=ride)
        current_order = _current_order(trip)
        if not current_order:
            continue
        plan = best_insertion(pts, current_order, ride.id)
        if plan is None:
            continue
        # objective: minimize total deviation
        cost = sum(
            max(
                0.0,
                plan.per_passenger_km_to_dropoff[rid] - plan.per_passenger_direct_km[rid],
            )
            for rid in plan.dropoff_order
        )
        ranked.append((trip.id, plan, cost))
    ranked.sort(key=lambda x: x[2])
    return [(tid, plan) for tid, plan, _ in ranked]


async def _try_assign_to_trip(
    session: AsyncSession,
    ride: RideRequest,
    *,
    trip_id: str,
    plan: RoutePlan,
    demand_mult: float,
) -> AssignmentResult | None:
    # Lock trip row; refetch with links in the same txn.
    q = (
        select(Trip)
        .where(Trip.id == trip_id)
        .options(selectinload(Trip.ride_links).selectinload(TripRide.ride_request))
        .with_for_update()
    )
    trip = (await session.execute(q)).scalars().one_or_none()
    if trip is None or trip.status != TripStatus.OPEN.value:
        return None

    if (trip.capacity_seats - trip.used_seats) < ride.seats_required:
        return None
    if (trip.capacity_luggage - trip.used_luggage) < ride.luggage_units:
        return None

    existing_links = list(trip.ride_links)
    pts = _passenger_points(existing_links, new_ride=ride)
    current_order = _current_order(trip)

    # Recompute under lock to ensure feasibility with latest state.
    if current_order:
        new_plan = best_insertion(pts, current_order, ride.id)
    else:
        new_plan = compute_route_plan(pts, [ride.id])
    if new_plan is None:
        return None

    # Apply plan: update trip route_plan, sequences, quotes.
    trip.used_seats += ride.seats_required
    trip.used_luggage += ride.luggage_units
    trip.version += 1
    trip.route_plan = {"dropoff_order": new_plan.dropoff_order, "total_km": new_plan.total_km}

    # Ensure all rides exist as links (existing already, plus new).
    link_by_ride_id = {l.ride_request_id: l for l in existing_links}

    new_link = TripRide(
        trip_id=trip.id,
        ride_request_id=ride.id,
        dropoff_sequence=0,
        quoted_price=0.0,
        currency="INR",
    )
    session.add(new_link)
    await session.flush()

    # Update sequences and pricing for all in trip.
    party_size = len(new_plan.dropoff_order)
    for seq, rid in enumerate(new_plan.dropoff_order):
        link = link_by_ride_id.get(rid) or (new_link if rid == ride.id else None)
        if link is None:
            continue
        rr = link.ride_request if link.ride_request is not None else ride
        direct_km = new_plan.per_passenger_direct_km[rid]
        shared_to_dropoff = new_plan.per_passenger_km_to_dropoff[rid]
        d_ratio = detour_ratio(shared_to_dropoff, direct_km)
        price = compute_price_inr(
            direct_km=direct_km,
            shared_party_size=party_size,
            demand_multiplier=demand_mult,
            detour_ratio=d_ratio,
        )
        link.dropoff_sequence = seq
        link.quoted_price = price
        link.currency = "INR"

    ride.status = RideRequestStatus.ASSIGNED.value
    return AssignmentResult(ride_request=ride, trip=trip, trip_ride=new_link, plan=new_plan)


async def cancel_ride(session: AsyncSession, ride_request_id: str) -> tuple[RideRequest, bool]:
    async with session.begin():
        q = (
            select(RideRequest)
            .where(RideRequest.id == ride_request_id)
            .options(selectinload(RideRequest.trip_link).selectinload(TripRide.trip))
            .with_for_update()
        )
        ride = (await session.execute(q)).scalars().one_or_none()
        if ride is None:
            raise KeyError("ride_not_found")

        if ride.status in (RideRequestStatus.CANCELLED.value, RideRequestStatus.COMPLETED.value):
            return ride, False

        ride.status = RideRequestStatus.CANCELLED.value
        cancelled = True

        link = ride.trip_link
        if link is None:
            return ride, cancelled

        # If trip is OPEN, remove ride from pool and recompute route.
        trip = link.trip
        if trip is None:
            return ride, cancelled

        q_trip = (
            select(Trip)
            .where(Trip.id == trip.id)
            .options(selectinload(Trip.ride_links).selectinload(TripRide.ride_request))
            .with_for_update()
        )
        trip = (await session.execute(q_trip)).scalars().one()

        if trip.status != TripStatus.OPEN.value:
            return ride, cancelled

        to_remove = next(l for l in trip.ride_links if l.ride_request_id == ride.id)
        remaining_links = [l for l in trip.ride_links if l.ride_request_id != ride.id]

        await session.delete(to_remove)
        await session.flush()

        trip.used_seats = max(0, trip.used_seats - ride.seats_required)
        trip.used_luggage = max(0, trip.used_luggage - ride.luggage_units)
        trip.version += 1
        if not remaining_links:
            trip.route_plan = {"dropoff_order": []}
            trip.status = TripStatus.CANCELLED.value
            return ride, cancelled

        pts = _passenger_points(remaining_links, new_ride=None)
        order = [l.ride_request_id for l in sorted(remaining_links, key=lambda x: x.dropoff_sequence)]
        plan = compute_route_plan(pts, order)
        trip.route_plan = {"dropoff_order": plan.dropoff_order, "total_km": plan.total_km}

        demand_mult = await _demand_multiplier(session)
        party_size = len(plan.dropoff_order)
        for seq, rid in enumerate(plan.dropoff_order):
            link = next(l for l in remaining_links if l.ride_request_id == rid)
            rr = link.ride_request
            direct_km = plan.per_passenger_direct_km[rid]
            shared_to_dropoff = plan.per_passenger_km_to_dropoff[rid]
            d_ratio = detour_ratio(shared_to_dropoff, direct_km)
            link.dropoff_sequence = seq
            link.quoted_price = compute_price_inr(
                direct_km=direct_km,
                shared_party_size=party_size,
                demand_multiplier=demand_mult,
                detour_ratio=d_ratio,
            )
            link.currency = "INR"

        return ride, cancelled

