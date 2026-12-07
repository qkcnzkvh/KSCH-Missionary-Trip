import datetime as dt
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.clock import today
from app.core.deps import can_view_phone, get_current_user, require_staff
from app.db import store
from app.db import users as user_repo
from app.db.users import User
from app.schemas.meeting import (
    AbsenceDay,
    AttendanceBook,
    AttendanceBulkIn,
    AttendanceSummary,
    BookCell,
    BookMeeting,
    BookRow,
    MeetingBook,
    MeetingBookRow,
    MeetingCreate,
    MeetingOut,
    MeetingUpdate,
    Roster,
    RosterEntry,
    SummaryMember,
)

# 조회: 로그인한 모든 사용자 / 모임 관리·출석 체크: 관리자
router = APIRouter(prefix="/meetings", tags=["meetings"])
attendance_router = APIRouter(prefix="/attendance", tags=["attendance"])
admin_router = APIRouter(prefix="/admin/attendance", tags=["admin"], dependencies=[Depends(require_staff)])


def _is_master(user: User) -> bool:
    return user.role in ("admin", "owner")


def _order(m) -> tuple:
    return (m.date, m.start_time, m.id)


def _out(m, my_status: str | None) -> MeetingOut:
    return MeetingOut(
        id=m.id,
        title=m.title,
        date=m.date,
        start_time=m.start_time,
        location=m.location,
        description=m.description,
        my_status=my_status,
    )


def _my_statuses(user: User, meetings: list) -> dict[int, str]:
    got = store.attendances.get_many([f"{m.id}_{user.id}" for m in meetings])
    return {a.meeting_id: a.status for a in got.values()}


def _get(meeting_id: int):
    m = store.meetings.get(meeting_id)
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "모임을 찾을 수 없습니다.")
    return m


def _get_out(user: User, meeting_id: int) -> MeetingOut:
    m = _get(meeting_id)
    return _out(m, _my_statuses(user, [m]).get(m.id))


@router.get("", response_model=list[MeetingOut])
def list_meetings(
    scope: Literal["upcoming", "past", "all"] = "all",
    limit: int = Query(100, ge=1, le=200),
    user: User = Depends(get_current_user),
):
    t = today()
    if scope == "upcoming":  # 가까운 순
        found = store.meetings.where(("date", ">=", t), order="date", limit=limit)
        found.sort(key=_order)
    else:  # 최근 순
        conds = [("date", "<", t)] if scope == "past" else []
        found = store.meetings.where(*conds, order="date", desc=True, limit=limit)
        found.sort(key=_order, reverse=True)
    mine = _my_statuses(user, found)
    return [_out(m, mine.get(m.id)) for m in found]


@router.get("/{meeting_id}", response_model=MeetingOut)
def get_meeting(meeting_id: int, user: User = Depends(get_current_user)):
    return _get_out(user, meeting_id)


@router.post("", response_model=MeetingOut, status_code=status.HTTP_201_CREATED)
def create_meeting(data: MeetingCreate, admin: User = Depends(require_staff)):
    m = store.meetings.add(
        title=data.title,
        date=data.date,
        start_time=data.start_time,
        location=data.location or None,
        description=data.description or None,
        created_by=admin.id,
        created_at=store.now(),
    )
    return _out(m, None)


@router.patch("/{meeting_id}", response_model=MeetingOut)
def update_meeting(meeting_id: int, data: MeetingUpdate, admin: User = Depends(require_staff)):
    m = _get(meeting_id)
    sent = data.model_fields_set
    if m.date < today() and not _is_master(admin) and "date" in sent and data.date is not None and data.date != m.date:
        # 지난 모임의 날짜를 바꿔 '지난 모임은 마스터만 수정' 규칙을 피하지 못하게 합니다.
        raise HTTPException(status.HTTP_403_FORBIDDEN, "지난 모임의 날짜는 마스터만 바꿀 수 있습니다.")
    for field in ("title", "date", "start_time"):  # 필수 항목은 null 로 지울 수 없음
        if field in sent and getattr(data, field) is not None:
            setattr(m, field, getattr(data, field))
    for field in ("location", "description"):  # 선택 항목은 빈 값으로 지울 수 있음
        if field in sent:
            setattr(m, field, getattr(data, field) or None)
    store.meetings.save(m)
    return _get_out(admin, meeting_id)


@router.delete("/{meeting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meeting(meeting_id: int, admin: User = Depends(require_staff)):
    m = _get(meeting_id)
    if m.date < today() and not _is_master(admin):  # 지난 모임을 지우면 출석 기록도 함께 사라집니다
        raise HTTPException(status.HTTP_403_FORBIDDEN, "지난 모임은 마스터만 삭제할 수 있습니다.")
    store.meetings.delete(meeting_id)
    store.attendances.delete_where(("meeting_id", "==", meeting_id))  # 출석 기록도 함께 삭제
    invalidate_summary()
    for a in store.absences.where(("meeting_id", "==", meeting_id)):  # 불참 내역은 남기고 모임 연결만 해제
        store.absences.update(a.id, meeting_id=None)


def _roster(admin: User, meeting_id: int) -> Roster:
    meeting = _get_out(admin, meeting_id)
    records = {a.user_id: a for a in store.attendances.where(("meeting_id", "==", meeting_id))}
    entries = [
        RosterEntry(
            user_id=u.id,
            name=u.name,
            phone=u.phone if can_view_phone(admin) else None,
            role=u.role,
            status=records[u.id].status if u.id in records else None,
            note=records[u.id].note if u.id in records else None,
        )
        for u in _book_members()
    ]
    return Roster(meeting=meeting, entries=entries)


@router.get("/{meeting_id}/attendance", response_model=Roster)
def get_roster(meeting_id: int, admin: User = Depends(require_staff)):
    """출석 체크 화면용: 활성 회원 전체와 이 모임의 출석 상태."""
    return _roster(admin, meeting_id)


@router.put("/{meeting_id}/attendance", response_model=Roster)
def save_attendance(meeting_id: int, data: AttendanceBulkIn, admin: User = Depends(require_staff)):
    """출석 일괄 저장. status 가 null 이면 기록을 지웁니다. 여러 번 저장해도 안전합니다."""
    m = _get(meeting_id)
    if m.date < today() and not _is_master(admin):  # 지난 모임의 출석 수정은 마스터 이상만
        raise HTTPException(status.HTTP_403_FORBIDDEN, "지난 모임의 출석은 마스터만 수정할 수 있습니다.")

    ids = [r.user_id for r in data.records]
    if len(set(ids)) != len(ids):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "같은 회원이 중복되어 있습니다.")
    found = store.users.get_many(ids)
    if any(i not in found or found[i].status != "active" for i in ids):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "활성 상태가 아니거나 존재하지 않는 회원이 포함되어 있습니다.")

    for r in data.records:
        key = f"{meeting_id}_{r.user_id}"
        if r.status is None:
            store.attendances.delete(key)
            continue
        store.attendances.put(
            key,
            meeting_id=meeting_id,
            user_id=r.user_id,
            status=r.status,
            note=(r.note or None),
            checked_by=admin.id,
            checked_at=store.now(),
        )
    invalidate_summary()
    return _roster(admin, meeting_id)


BOOK_MEETINGS = 12  # 출석부에 보여줄 최근 모임 수


def _submitted_reasons(dates: list[dt.date]) -> dict[tuple[int, dt.date], str]:
    """불참 사유를 제출한 (회원, 날짜) -> 사유."""
    if not dates:
        return {}
    out = {}
    for i in range(0, len(dates), 30):  # Firestore 'in' 조건은 한 번에 30개까지
        for a in store.absences.where(("absence_date", "in", dates[i : i + 30])):
            out[(a.user_id, a.absence_date)] = a.reason
    return out


def _records(meeting_ids: list[int]) -> dict[tuple[int, int], object]:
    out = {}
    for i in range(0, len(meeting_ids), 30):
        for a in store.attendances.where(("meeting_id", "in", meeting_ids[i : i + 30])):
            out[(a.meeting_id, a.user_id)] = a
    return out


def _cell(rec, submitted: str | None, checked: bool = False) -> tuple[str | None, str | None]:
    """한 칸의 상태. 출석 체크 기록(출석·지각·결석)이 항상 우선입니다.
    기록이 없을 때: 불참 사유가 제출돼 있으면 결석, 출석 체크가 끝난 모임(checked)이면 사유 없는 결석,
    그 밖에는 미기록(None)입니다. (호출하는 쪽이 '오늘 이전에 열린 모임'도 checked 로 넘기므로, 지난 모임의 미기록은 결석이 됩니다)"""
    reasons = [r for r in ((rec.note if rec else None), submitted) if r]
    status_ = rec.status if rec else ("absent" if (submitted or checked) else None)
    return status_, " / ".join(dict.fromkeys(reasons)) or None


def _closed_ids(meetings: list, recorded: set[int]) -> set[int]:
    """결석 판정이 끝난 모임: 오늘 이전에 열린 모임 전부 + (오늘 모임은) 출석 체크 기록이 하나라도 있는 모임.
    이런 모임에서 기록이 없는 팀원은 결석입니다. 오늘 이후 모임과 아직 체크 전인 오늘 모임은 미기록으로 둡니다."""
    t = today()
    return {m.id for m in meetings if m.date < t} | {m.id for m in meetings if m.id in recorded}


def _book_members() -> list:
    """출석부·출석 현황에 나오는 팀원. 관리자(owner) 계정은 명단에서 뺍니다."""
    return [u for u in user_repo.active_members() if u.role != "owner"]


@attendance_router.get("/book", response_model=AttendanceBook)
def attendance_book(user: User = Depends(get_current_user)):
    """출석부: 최근 열린 모임(왼쪽이 오래된 모임) × 활성 팀원. 사유는 로그인한 모두에게 보입니다.
    전화번호 등 개인정보는 포함하지 않습니다."""
    recent = store.meetings.where(("date", "<=", today()), order="date", desc=True, limit=BOOK_MEETINGS)
    meetings = sorted(recent, key=lambda m: (m.date, m.id))
    if not meetings:
        return AttendanceBook(meetings=[], rows=[])

    records = _records([m.id for m in meetings])
    absences = _submitted_reasons(list({m.date for m in meetings}))
    checked = _closed_ids(meetings, {mid for (mid, _uid) in records})
    rows = []
    for u in _book_members():
        cells = []
        for m in meetings:
            status_, reason = _cell(records.get((m.id, u.id)), absences.get((u.id, m.date)), m.id in checked)
            cells.append(BookCell(status=status_, reason=reason))
        rows.append(BookRow(user_id=u.id, name=u.name, cells=cells))
    return AttendanceBook(meetings=[BookMeeting(id=m.id, title=m.title, date=m.date) for m in meetings], rows=rows)


def _neighbors(m):
    """날짜순으로 바로 앞·뒤 모임."""
    same = sorted(store.meetings.where(("date", "==", m.date)), key=lambda x: x.id)
    prev_same = [x for x in same if x.id < m.id]
    next_same = [x for x in same if x.id > m.id]
    prev_m = prev_same[-1] if prev_same else None
    next_m = next_same[0] if next_same else None
    if prev_m is None:
        earlier = store.meetings.where(("date", "<", m.date), order="date", desc=True, limit=1)
        if earlier:
            group = store.meetings.where(("date", "==", earlier[0].date))
            prev_m = max(group, key=lambda x: x.id)
    if next_m is None:
        later = store.meetings.where(("date", ">", m.date), order="date", limit=1)
        if later:
            group = store.meetings.where(("date", "==", later[0].date))
            next_m = min(group, key=lambda x: x.id)
    return prev_m, next_m


def _book_meeting(m) -> BookMeeting | None:
    return BookMeeting(id=m.id, title=m.title, date=m.date) if m else None


@attendance_router.get("/meeting/{meeting_id}", response_model=MeetingBook)
def meeting_book(meeting_id: int, user: User = Depends(get_current_user)):
    """한 모임(날짜)의 출석부 명단. 로그인한 모두가 볼 수 있고 사유가 포함되며 전화번호는 없습니다."""
    m = _get(meeting_id)
    records = {a.user_id: a for a in store.attendances.where(("meeting_id", "==", m.id))}
    absences = {a.user_id: a.reason for a in store.absences.where(("absence_date", "==", m.date))}
    closed = m.id in _closed_ids([m], {m.id} if records else set())
    rows = []
    for u in _book_members():
        status_, reason = _cell(records.get(u.id), absences.get(u.id), closed)
        rows.append(MeetingBookRow(user_id=u.id, name=u.name, status=status_, reason=reason))
    prev_m, next_m = _neighbors(m)
    return MeetingBook(meeting=_book_meeting(m), rows=rows, prev=_book_meeting(prev_m), next=_book_meeting(next_m))


_SUMMARY_TTL = 30.0
_summary_cache: tuple[float, int, dict[int, dict[str, int]], set[int]] | None = None


def invalidate_summary() -> None:
    global _summary_cache
    _summary_cache = None


def _summary() -> tuple[int, dict[int, dict[str, int]], set[int]]:
    """(집계 대상 모임 수, 회원별 상태 횟수, 집계 대상 모임 id). 집계 대상 = 오늘 이전에 열린 모임 + 출석 체크를 저장한 오늘 모임
    (체크 전의 오늘 모임은 모두가 결석으로 보이지 않도록 뺍니다). 모든 출석·불참 문서를 읽으므로 잠깐 기억해 둡니다
    (Firestore 무료 한도: 하루 읽기 5만 건). 출석을 저장하거나 모임을 지우면 바로 비웁니다.
    결석 = 출석 체크 결석(기록) + (기록이 없는 팀원 = 미기록). 즉 집계 대상 모임마다 출석+지각+결석 = 모임 수가 되어
    미기록이 남지 않고, 출석률 = (출석 횟수 / 집계 대상 전체 모임) × 100 입니다 (지각은 출석 횟수에 넣지 않음)."""
    global _summary_cache
    now = time.monotonic()
    if _summary_cache and now - _summary_cache[0] < _SUMMARY_TTL:
        return _summary_cache[1], _summary_cache[2], _summary_cache[3]
    t = today()
    attendances = store.attendances.where()
    has_record = {a.meeting_id for a in attendances}
    past = [m for m in store.meetings.where(("date", "<=", t)) if m.date < t or m.id in has_record]  # 체크 저장한 오늘 모임 포함
    past_ids = {m.id for m in past}
    counts: dict[int, dict[str, int]] = {}
    recorded = set()
    for a in attendances:
        if a.meeting_id in past_ids:
            counts.setdefault(a.user_id, {})[a.status] = counts.get(a.user_id, {}).get(a.status, 0) + 1
            recorded.add((a.user_id, a.meeting_id))
    checked = past_ids  # 집계 대상 모임은 전부 결석 판정 대상 (기록이 없으면 결석)
    marked_absent = set()  # 기록 없이 결석으로 처리한 (회원, 모임)

    def add_absent(uid: int, mid: int) -> None:
        if (uid, mid) in recorded or (uid, mid) in marked_absent:
            return
        marked_absent.add((uid, mid))
        counts.setdefault(uid, {})["absent"] = counts.get(uid, {}).get("absent", 0) + 1

    for a in store.absences.where(("absence_date", "<=", t)):  # 불참 사유를 낸 날
        for m in past:
            if m.date == a.absence_date:
                add_absent(a.user_id, m.id)
    for u in _book_members():  # 기록이 없는 팀원(미기록)은 결석
        for mid in checked:
            add_absent(u.id, mid)
    _summary_cache = (now, len(past), counts, checked)
    return len(past), counts, checked


def _summary_counts() -> tuple[int, dict[int, dict[str, int]]]:
    total, counts, _ = _summary()
    return total, counts


# 출석률은 로그인한 모든 팀원이 볼 수 있습니다. (전화번호는 마스터에게만 보임)
@attendance_router.get("/summary", response_model=AttendanceSummary)
def attendance_summary(viewer: User = Depends(get_current_user)):
    """회원별 출석·지각·결석 횟수 (오늘까지 열린 모임 기준)."""
    total, counts = _summary_counts()
    return AttendanceSummary(
        total_meetings=total,
        members=[
            SummaryMember(
                user_id=u.id,
                name=u.name,
                phone=u.phone if can_view_phone(viewer) else None,
                present=counts.get(u.id, {}).get("present", 0),
                late=counts.get(u.id, {}).get("late", 0),
                absent=counts.get(u.id, {}).get("absent", 0),
            )
            for u in _book_members()
        ],
    )


# 예전 주소도 계속 동작하게 둡니다.
admin_router.add_api_route("/summary", attendance_summary, methods=["GET"], response_model=AttendanceSummary)


@attendance_router.get("/summary/{user_id}/absences", response_model=list[AbsenceDay])
def member_absences(user_id: int, viewer: User = Depends(get_current_user)):
    """출석 현황에서 결석 횟수를 눌렀을 때: 그 팀원이 언제(어느 모임) 결석했는지와 사유. 최근 날짜가 위.
    결석 횟수 집계와 같은 기준입니다 (집계 대상 모임 중 출석 체크 결석 + 기록 없음)."""
    if user_id not in {u.id for u in _book_members()}:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "팀원을 찾을 수 없습니다.")
    t = today()
    _, _, checked = _summary()
    past = {mid: m for mid, m in store.meetings.get_many(list(checked)).items()}
    records = {a.meeting_id: a for a in store.attendances.where(("user_id", "==", user_id)) if a.meeting_id in past}
    submitted = {a.absence_date: a.reason for a in store.absences.where(("user_id", "==", user_id)) if a.absence_date <= t}
    out = []
    for m in past.values():
        status_, reason = _cell(records.get(m.id), submitted.get(m.date), m.id in checked)
        if status_ == "absent":
            out.append(AbsenceDay(date=m.date, title=m.title, reason=reason))
    out.sort(key=lambda x: x.date, reverse=True)
    return out
