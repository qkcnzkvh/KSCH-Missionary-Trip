import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

AbsenceStatus = Literal["submitted", "confirmed"]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class AbsenceCreate(BaseModel):
    absence_date: dt.date
    reason: Reason


class AbsenceOut(BaseModel):
    id: int
    absence_date: dt.date
    reason: str
    status: AbsenceStatus
    meeting_id: int | None
    meeting_title: str | None
    created_at: dt.datetime
    confirmed_at: dt.datetime | None


class AdminAbsenceOut(AbsenceOut):
    user_id: int
    user_name: str
    user_phone: str | None


class PendingCount(BaseModel):
    count: int
