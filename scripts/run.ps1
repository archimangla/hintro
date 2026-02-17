# Start API (run from repo root after: docker compose up -d, copy .env.example .env, alembic upgrade head)
$env:DATABASE_URL = if ($env:DATABASE_URL) { $env:DATABASE_URL } else { "postgresql+asyncpg://postgres:postgres@localhost:5432/airport_pooling" }
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
