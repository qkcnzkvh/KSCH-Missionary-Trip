import datetime as dt
from typing import Annotated

from pydantic import BaseModel, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=10000)]
Script = Annotated[str, StringConstraints(strip_whitespace=True, max_length=30000)]  # 전체 대본


class MinistryCreate(BaseModel):
    title: Title
    summary: Summary  # 카드에 보이는 짧은 소개
    description: Description = ""  # 상세 화면의 설명
    script: Script = ""  # 전체 대본 (컷 이미지와 함께 스토리보드로 보여 줄 때 '전체 스크립트 보기'에 나옴)


class MinistryUpdate(BaseModel):
    title: Title | None = None
    summary: Summary | None = None
    description: Description | None = None  # 빈 값으로 보내면 지워짐
    script: Script | None = None  # 빈 값으로 보내면 지워짐


class MinistrySummary(BaseModel):
    id: int
    title: str
    summary: str


class CutOut(BaseModel):
    id: int
    width: int
    height: int


class CutOrder(BaseModel):
    ids: list[int]  # 새 순서대로 나열한 컷 ID (현재 컷 전체)


class MinistryDetail(MinistrySummary):
    description: str | None
    script: str | None = None
    cuts: list[CutOut] = []  # 스토리보드 컷 이미지 (순서대로). 비어 있으면 일반 사역 화면
    created_at: dt.datetime
