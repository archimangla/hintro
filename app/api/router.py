from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.rides import router as rides_router
from app.api.v1.trips import router as trips_router


api_router = APIRouter()
api_router.include_router(rides_router, prefix="/v1", tags=["rides"])
api_router.include_router(trips_router, prefix="/v1", tags=["trips"])

