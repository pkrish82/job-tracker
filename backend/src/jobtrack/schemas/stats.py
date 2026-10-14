from pydantic import BaseModel

from jobtrack.models.enums import ApplicationStatus


class StatusCount(BaseModel):
    status: ApplicationStatus
    count: int


class StatsResponse(BaseModel):
    funnel: list[StatusCount]  # every status, in pipeline order, zero-filled
    total: int
    applied: int  # applications with applied_at set
    responded: int  # of those, how many got a first response
    response_rate: float | None  # responded / applied; null when nothing applied
    median_days_to_first_response: float | None
    stale: int  # open, unarchived applications with no activity in stale_after_days
    stale_after_days: int
