from __future__ import annotations

import enum


class RideRequestStatus(str, enum.Enum):
    PENDING = "PENDING"
    ASSIGNED = "ASSIGNED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"


class TripStatus(str, enum.Enum):
    OPEN = "OPEN"
    STARTED = "STARTED"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"

