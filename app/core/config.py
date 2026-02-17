from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "airport-pooling"
    env: str = "local"

    host: str = "0.0.0.0"
    port: int = 8000

    airport_lat: float = 28.5562
    airport_lon: float = 77.1000

    max_seats_per_cab: int = 4
    max_luggage_per_cab: int = 4
    road_distance_factor: float = 1.25

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/airport_pooling"


settings = Settings()

