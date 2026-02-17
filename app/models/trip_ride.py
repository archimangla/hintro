from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, Numeric, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class TripRide(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "trip_rides"

    trip_id: Mapped[str] = mapped_column(String(36), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True)
    ride_request_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ride_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        unique=True,
    )

    dropoff_sequence: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))

    quoted_price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False, server_default=text("0"))
    currency: Mapped[str] = mapped_column(String(8), nullable=False, server_default=text("'INR'"))

    trip = relationship("Trip", back_populates="ride_links")
    ride_request = relationship("RideRequest", back_populates="trip_link")

    __table_args__ = (
        UniqueConstraint("trip_id", "dropoff_sequence", name="uq_trip_dropoff_sequence"),
    )

