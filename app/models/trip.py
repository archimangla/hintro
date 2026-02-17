from __future__ import annotations

from typing import Any

from sqlalchemy import CheckConstraint, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import TripStatus


class Trip(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "trips"

    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default=text("'OPEN'"))

    capacity_seats: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("4"))
    capacity_luggage: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("4"))

    used_seats: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    used_luggage: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))

    # Planned drop-off order: list of ride_request_ids
    route_plan: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))

    ride_links = relationship("TripRide", back_populates="trip", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("used_seats >= 0 AND used_seats <= capacity_seats", name="ck_trips_used_seats_bounds"),
        CheckConstraint("used_luggage >= 0 AND used_luggage <= capacity_luggage", name="ck_trips_used_luggage_bounds"),
    )

    @property
    def status_enum(self) -> TripStatus:
        return TripStatus(self.status)

