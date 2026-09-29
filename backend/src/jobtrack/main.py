from fastapi import FastAPI

from jobtrack.routers import auth, health

app = FastAPI(title="JobTrack")
app.include_router(health.router)
app.include_router(auth.router)
