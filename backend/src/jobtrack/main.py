from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from jobtrack.routers import applications, auth, companies, contacts, health, stats, tags
from jobtrack.services.errors import ConflictError, InvalidInputError, NotFoundError

app = FastAPI(title="JobTrack")
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(companies.router)
app.include_router(applications.router)
app.include_router(stats.router)
app.include_router(contacts.router)
app.include_router(tags.router)


@app.exception_handler(NotFoundError)
def not_found(_request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, status_code=status.HTTP_404_NOT_FOUND)


@app.exception_handler(ConflictError)
def conflict(_request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, status_code=status.HTTP_409_CONFLICT)


@app.exception_handler(InvalidInputError)
def invalid_input(_request: Request, exc: InvalidInputError) -> JSONResponse:
    return JSONResponse({"detail": exc.detail}, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT)
