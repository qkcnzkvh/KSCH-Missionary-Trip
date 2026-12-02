import datetime as dt
from typing import Annotated

from pydantic import BaseModel, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class EducationUpdate(BaseModel):
    title: Title | None = None
    description: Description | None = None  # 빈 값으로 보내면 지워짐


class PhotoOut(BaseModel):
    id: int
    width: int
    height: int


class EducationSummary(BaseModel):
    id: int
    title: str
    created_at: dt.datetime
    photo_count: int
    cover_photo_id: int | None
    is_checked: bool
    tag: str | None = None  # 올릴 때 고른 분류(태그) 이름


class EducationDetail(EducationSummary):
    description: str | None
    photos: list[PhotoOut]


TagName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]


class TagCreate(BaseModel):
    name: TagName


class TagName_(BaseModel):
    id: int
    name: str


class TagOut(BaseModel):
    id: int
    name: str
    next_title: str  # 이 태그로 올리면 붙을 제목 (예: "기후 3")
