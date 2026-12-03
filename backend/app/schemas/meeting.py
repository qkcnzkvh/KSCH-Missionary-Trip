import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

AttendanceStatus = Literal["present", "late", "absent"]

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class MeetingCreate(BaseModel):
    title: Title
    date: dt.date
    start_time: dt.time = dt.time(14, 0)
    location: Location | None = None
    description: Description | None = None


class MeetingUpdate(BaseModel):
    title: Title | None = None
    date: dt.date | None = None
    start_time: dt.time | None = None
    location: Location | None = None  # 빈 값으로 보내면 지워짐
    description: Description | None = None


class MeetingOut(BaseModel):
    id: int
    title: str
    date: dt.date
    start_time: dt.time
    location: str | None
    description: str | None
    my_status: AttendanceStatus | None  # 로그인한 사용자의 출석 상태 (미기록이면 null)


class MyAttendanceItem(BaseModel):
    meeting_id: int
    title: str
    date: dt.date
    status: AttendanceStatus
    note: str | None


class MyAttendance(BaseModel):
    total_meetings: int  # 지금까지 열린 모임 수
    present: int
    late: int
    absent: int
    items: list[MyAttendanceItem]


class RosterEntry(BaseModel):
    user_id: int
    name: str
    phone: str | None
    role: str
    status: AttendanceStatus | None
    note: str | None


class Roster(BaseModel):
    meeting: MeetingOut
    entries: list[RosterEntry]


class AttendanceRecordIn(BaseModel):
    user_id: int
    status: AttendanceStatus | None  # null 이면 기록 삭제(미기록으로 되돌림)
    note: Note | None = None


class AttendanceBulkIn(BaseModel):
    records: list[AttendanceRecordIn] = Field(max_length=500)


class SummaryMember(BaseModel):
    user_id: int
    name: str
    phone: str | None
    present: int
    late: int
    absent: int


class AbsenceDay(BaseModel):
    date: dt.date
    title: str
    reason: str | None  # 출석 체크 때 적은 사유 또는 제출한 불참 사유


class AttendanceSummary(BaseModel):
    total_meetings: int
    members: list[SummaryMember]


class BookMeeting(BaseModel):
    id: int
    title: str
    date: dt.date


class BookCell(BaseModel):
    status: AttendanceStatus | None  # None = 미기록
    reason: str | None  # 출석 체크 메모 또는 미리 제출한 불참 사유


class BookRow(BaseModel):
    user_id: int
    name: str
    cells: list[BookCell]  # meetings 와 같은 순서


class MeetingBookRow(BaseModel):
    user_id: int
    name: str
    status: AttendanceStatus | None  # None = 미기록
    reason: str | None


class MeetingBook(BaseModel):
    meeting: BookMeeting
    rows: list[MeetingBookRow]
    prev: BookMeeting | None = None  # 이전 모임 (날짜순)
    next: BookMeeting | None = None  # 다음 모임


class AttendanceBook(BaseModel):
    meetings: list[BookMeeting]
    rows: list[BookRow]
