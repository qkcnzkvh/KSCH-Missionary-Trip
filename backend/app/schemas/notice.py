from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Content = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]


class NoticeCreate(BaseModel):
    title: Title
    content: Content
    is_pinned: bool = False


class NoticeUpdate(BaseModel):
    title: Title | None = None
    content: Content | None = None
    is_pinned: bool | None = None


class NoticeSummary(BaseModel):
    id: int
    title: str
    is_pinned: bool
    author_name: str | None
    created_at: datetime
    is_read: bool


class NoticeDetail(NoticeSummary):
    content: str
    updated_at: datetime


class UnreadCount(BaseModel):
    count: int


class NoticeReader(BaseModel):
    id: int
    name: str
    phone: str | None
    role: str
    read_at: datetime | None


class NoticeReads(BaseModel):
    total: int
    read_count: int
    members: list[NoticeReader]


class NoticeOrder(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100)  # 화면에 보이는 순서(위 → 아래)
