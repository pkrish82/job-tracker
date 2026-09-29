from fastapi import FastAPI

from jobtrack.routers import health

app = FastAPI(title="JobTrack")
app.include_router(health.router)
