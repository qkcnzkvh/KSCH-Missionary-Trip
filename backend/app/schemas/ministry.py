import datetime as dt
from typing import Annotated

from pydantic import BaseModel, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=10000)]


class MinistryCreate(BaseModel):
    title: Title
    summary: Summary  # 카드에 보이는 짧은 소개
    description: Description = ""  # 상세 화면의 설명


class MinistryUpdate(BaseModel):
    title: Title | None = None
    summary: Summary | None = None
    description: Description | None = None  # 빈 값으로 보내면 지워짐


class MinistrySummary(BaseModel):
    id: int
    title: str
    summary: str


class MinistryDetail(MinistrySummary):
    description: str | None
    created_at: dt.datetime
