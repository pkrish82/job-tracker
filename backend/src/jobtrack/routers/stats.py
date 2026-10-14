from fastapi import APIRouter

from jobtrack.deps import CurrentUser, DbSession
from jobtrack.schemas.stats import StatsResponse
from jobtrack.services import stats as service

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("")
def get_stats(user: CurrentUser, db: DbSession) -> StatsResponse:
    return service.get_stats(db, user.id)
