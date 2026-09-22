# Project: Job application tracker

FastAPI + SQLAlchemy 2.0 + Postgres. Python 3.13, managed with uv.

## Commands
- Run app:     uv run uvicorn myapp.main:app --reload
- Tests:       uv run pytest
- Lint/format: uv run ruff check --fix . && uv run ruff format .
- Types:       uv run mypy src
- DB up:       docker compose up -d
- New migration: uv run alembic revision --autogenerate -m "msg"
- Apply:       uv run alembic upgrade head

## Conventions
- SQLAlchemy 2.0 style only: Mapped[...] / mapped_column / select().
- Routers stay thin; business logic goes in services/.
- Pydantic v2 schemas in schemas/, never return ORM objects directly.
- Every model change ships with an Alembic migration in the same commit.
- Every endpoint gets at least one test hitting it through httpx.
- Never commit .env or real secrets.

## Before finishing any task
Run ruff, mypy, and pytest. Fix what they report.