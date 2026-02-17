from __future__ import annotations

from sqlalchemy import CheckConstraint, Float, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import RideRequestStatus


class RideRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ride_requests"

    passenger_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)

    dest_lat: Mapped[float] = mapped_column(Float, nullable=False)
    dest_lon: Mapped[float] = mapped_column(Float, nullable=False)

    seats_required: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    luggage_units: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))

    detour_tolerance_ratio: Mapped[float] = mapped_column(Float, nullable=False, server_default=text("0.25"))

    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default=text("'PENDING'"))
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))

    trip_link = relationship("TripRide", back_populates="ride_request", uselist=False)

    __table_args__ = (
        CheckConstraint("seats_required >= 1 AND seats_required <= 6", name="ck_ride_seats_required_bounds"),
        CheckConstraint("luggage_units >= 0 AND luggage_units <= 12", name="ck_ride_luggage_units_bounds"),
        CheckConstraint(
            "detour_tolerance_ratio >= 0.0 AND detour_tolerance_ratio <= 2.0",
            name="ck_ride_detour_tolerance_ratio_bounds",
        ),
    )

    @property
    def status_enum(self) -> RideRequestStatus:
        return RideRequestStatus(self.status)

