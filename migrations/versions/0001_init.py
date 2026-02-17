"""init schema

Revision ID: 0001_init
Revises: 
Create Date: 2026-02-16
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "trips",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("status", sa.String(length=32), server_default=sa.text("'OPEN'"), nullable=False),
        sa.Column("capacity_seats", sa.Integer(), server_default=sa.text("4"), nullable=False),
        sa.Column("capacity_luggage", sa.Integer(), server_default=sa.text("4"), nullable=False),
        sa.Column("used_seats", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("used_luggage", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("route_plan", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.CheckConstraint("used_seats >= 0 AND used_seats <= capacity_seats", name="ck_trips_used_seats_bounds"),
        sa.CheckConstraint(
            "used_luggage >= 0 AND used_luggage <= capacity_luggage", name="ck_trips_used_luggage_bounds"
        ),
    )
    op.create_index("ix_trips_status_created_at", "trips", ["status", "created_at"], unique=False)

    op.create_table(
        "ride_requests",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("passenger_id", sa.String(length=128), nullable=False),
        sa.Column("dest_lat", sa.Float(), nullable=False),
        sa.Column("dest_lon", sa.Float(), nullable=False),
        sa.Column("seats_required", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("luggage_units", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("detour_tolerance_ratio", sa.Float(), server_default=sa.text("0.25"), nullable=False),
        sa.Column("status", sa.String(length=32), server_default=sa.text("'PENDING'"), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.CheckConstraint("seats_required >= 1 AND seats_required <= 6", name="ck_ride_seats_required_bounds"),
        sa.CheckConstraint("luggage_units >= 0 AND luggage_units <= 12", name="ck_ride_luggage_units_bounds"),
        sa.CheckConstraint(
            "detour_tolerance_ratio >= 0.0 AND detour_tolerance_ratio <= 2.0",
            name="ck_ride_detour_tolerance_ratio_bounds",
        ),
    )
    op.create_index(op.f("ix_ride_requests_passenger_id"), "ride_requests", ["passenger_id"], unique=False)
    op.create_index("ix_ride_requests_status_created_at", "ride_requests", ["status", "created_at"], unique=False)

    op.create_table(
        "trip_rides",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("trip_id", sa.String(length=36), nullable=False),
        sa.Column("ride_request_id", sa.String(length=36), nullable=False),
        sa.Column("dropoff_sequence", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("quoted_price", sa.Numeric(precision=10, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("currency", sa.String(length=8), server_default=sa.text("'INR'"), nullable=False),
        sa.ForeignKeyConstraint(["ride_request_id"], ["ride_requests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["trip_id"], ["trips.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("ride_request_id", name="uq_trip_rides_ride_request_id"),
        sa.UniqueConstraint("trip_id", "dropoff_sequence", name="uq_trip_dropoff_sequence"),
    )
    op.create_index(op.f("ix_trip_rides_trip_id"), "trip_rides", ["trip_id"], unique=False)
    op.create_index(op.f("ix_trip_rides_ride_request_id"), "trip_rides", ["ride_request_id"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_trip_rides_ride_request_id"), table_name="trip_rides")
    op.drop_index(op.f("ix_trip_rides_trip_id"), table_name="trip_rides")
    op.drop_table("trip_rides")

    op.drop_index("ix_ride_requests_status_created_at", table_name="ride_requests")
    op.drop_index(op.f("ix_ride_requests_passenger_id"), table_name="ride_requests")
    op.drop_table("ride_requests")

    op.drop_index("ix_trips_status_created_at", table_name="trips")
    op.drop_table("trips")

