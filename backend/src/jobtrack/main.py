from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from jobtrack import jobs
from jobtrack.config import get_settings
from jobtrack.routers import (
    applications,
    auth,
    companies,
    contacts,
    documents,
    health,
    reminders,
    stats,
    tags,
)
from jobtrack.services.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PayloadTooLargeError,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    scheduler = jobs.build_scheduler() if get_settings().scheduler_enabled else None
    if scheduler is not None:
        scheduler.start()
    app.state.scheduler = scheduler
    yield
    if scheduler is not None:
        scheduler.shutdown(wait=False)


app = FastAPI(title="JobTrack", lifespan=lifespan)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(companies.router)
app.include_router(applications.router)
app.include_router(stats.router)
app.include_router(contacts.router)
app.include_router(tags.router)
app.include_router(documents.router)
app.include_router(reminders.router)


@app.exception_handler(NotFoundError)
def not_found(_request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, status_code=status.HTTP_404_NOT_FOUND)


@app.exception_handler(ConflictError)
def conflict(_request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, status_code=status.HTTP_409_CONFLICT)


@app.exception_handler(InvalidInputError)
def invalid_input(_request: Request, exc: InvalidInputError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT)


@app.exception_handler(PayloadTooLargeError)
def payload_too_large(_request: Request, exc: PayloadTooLargeError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, status_code=status.HTTP_413_CONTENT_TOO_LARGE)
