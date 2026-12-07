import datetime as dt
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.core.clock import today
from app.core.deps import can_view_phone, get_current_user, require_staff
from app.db import store
from app.db.users import User
from app.routers.meetings import invalidate_summary
from app.schemas.absence import AbsenceCreate, AbsenceOut, AdminAbsenceOut, NotionNewCount, NotionSeenIn, PendingCount

# 제출·내 내역·취소: 로그인한 팀원(본인 것만) / 전체 조회·확인: 관리자
router = APIRouter(prefix="/absences", tags=["absences"])
admin_router = APIRouter(prefix="/admin/absences", tags=["admin"], dependencies=[Depends(require_staff)])

PAST_DAYS_ALLOWED = 7  # 일주일 전까지는 늦게 제출할 수 있음
FUTURE_DAYS_ALLOWED = 365


def _meeting_titles(items: list) -> dict:
    return {m.id: m.title for m in store.meetings.get_many([a.meeting_id for a in items]).values()}


def _out(a, titles: dict) -> AbsenceOut:
    return AbsenceOut(
        id=a.id,
        absence_date=a.absence_date,
        reason=a.reason,
        status=a.status,
        meeting_id=a.meeting_id,
        meeting_title=titles.get(a.meeting_id),
        created_at=a.created_at,
        confirmed_at=a.confirmed_at,
    )


def _admin_outs(items: list, viewer: User) -> list[AdminAbsenceOut]:
    titles = _meeting_titles(items)
    owners = store.users.get_many([a.user_id for a in items])
    outs = []
    for a in items:
        u = owners.get(a.user_id)
        phone = u.phone if u and can_view_phone(viewer) else None
        outs.append(
            AdminAbsenceOut(
                **_out(a, titles).model_dump(),
                user_id=a.user_id,
                user_name=u.name if u else "(탈퇴)",
                user_phone=phone,
                from_notion=getattr(a, "source", None) == "notion",
                notion_new=bool(getattr(a, "notion_unseen", False)),
            )
        )
    return outs


@router.post("", response_model=AbsenceOut, status_code=status.HTTP_201_CREATED)
def submit_absence(data: AbsenceCreate, user: User = Depends(get_current_user)):
    """불참 사유 제출. 같은 날짜에 이미 제출했다면 거절합니다."""
    t = today()
    if data.absence_date < t - dt.timedelta(days=PAST_DAYS_ALLOWED):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "일주일이 지난 날짜는 제출할 수 없습니다. 관리자에게 직접 알려 주세요.")
    if data.absence_date > t + dt.timedelta(days=FUTURE_DAYS_ALLOWED):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "1년 이내의 날짜만 선택할 수 있습니다.")

    # (회원, 날짜) 키를 먼저 선점해 같은 날짜 중복 제출(동시에 두 번 눌러도)을 원자적으로 막습니다.
    claim = f"{user.id}_{data.absence_date.isoformat()}"
    if store.absence_keys.create(claim, user_id=user.id) is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "이 날짜에는 이미 불참 사유를 제출했습니다. 내역에서 확인해 주세요.")

    # 그날 열리는 모임이 있으면 연결 (여러 개면 가장 이른 모임)
    same_day = sorted(store.meetings.where(("date", "==", data.absence_date)), key=lambda m: (m.start_time, m.id))
    a = store.absences.add(
        user_id=user.id,
        meeting_id=same_day[0].id if same_day else None,
        absence_date=data.absence_date,
        reason=data.reason,
        status="submitted",
        confirmed_by=None,
        confirmed_at=None,
        created_at=store.now(),
    )
    invalidate_summary()
    return _out(a, _meeting_titles([a]))


@router.get("/me", response_model=list[AbsenceOut])
def my_absences(user: User = Depends(get_current_user)):
    items = sorted(store.absences.where(("user_id", "==", user.id)), key=lambda a: (a.absence_date, a.id), reverse=True)
    titles = _meeting_titles(items)
    return [_out(a, titles) for a in items]


@router.delete("/{absence_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_absence(absence_id: int, user: User = Depends(get_current_user)):
    """내가 제출한 불참을, 관리자가 확인하기 전에만 취소할 수 있습니다."""
    a = store.absences.get(absence_id)
    if a is None or a.user_id != user.id:  # 남의 것은 존재 여부도 알려 주지 않음
        raise HTTPException(status.HTTP_404_NOT_FOUND, "불참 내역을 찾을 수 없습니다.")
    if a.status == "confirmed":
        raise HTTPException(status.HTTP_409_CONFLICT, "관리자가 이미 확인한 불참은 취소할 수 없습니다.")
    store.absences.delete(absence_id)
    store.absence_keys.delete(f"{a.user_id}_{a.absence_date.isoformat()}")
    invalidate_summary()


# 주의: /{absence_id}/confirm 보다 먼저 선언
@admin_router.get("/pending-count", response_model=PendingCount)
def pending_count():
    return PendingCount(count=store.absences.count(("status", "==", "submitted")))


@admin_router.get("/notion-new-count", response_model=NotionNewCount)
def notion_new_count():
    """Notion 동기화가 새로 만들었거나 고쳤고 아직 관리자가 보지 않은 불참 사유 수 (내 정보 화면의 알림 표시용)."""
    return NotionNewCount(count=store.absences.count(("notion_unseen", "==", True)))


@admin_router.post("/notion-seen")
def notion_seen(data: NotionSeenIn):
    """관리자가 화면에서 본 사유의 '새 알림' 표시를 끕니다."""
    n = 0
    for a in store.absences.get_many(data.ids).values():
        if getattr(a, "notion_unseen", False):
            store.absences.update(a.id, notion_unseen=False)
            n += 1
    return {"cleared": n}


@admin_router.get("", response_model=list[AdminAbsenceOut])
def list_absences(
    status_filter: Literal["submitted", "confirmed", "all"] = "all",
    date: dt.date | None = None,
    viewer: User = Depends(get_current_user),
):
    """날짜순(빠른 날짜 먼저)으로, 같은 날짜에서는 미확인이 위에. date 를 주면 그 날짜만."""
    conds = [("absence_date", "==", date)] if date is not None else []
    items = store.absences.where(*conds)
    if status_filter != "all":
        items = [a for a in items if a.status == status_filter]
    items.sort(key=lambda a: (a.absence_date, a.status == "confirmed", a.id))
    return _admin_outs(items, viewer)


class ConfirmDateIn(BaseModel):
    date: dt.date


@admin_router.post("/confirm-date")
def confirm_date(data: ConfirmDateIn, admin: User = Depends(require_staff)):
    """그 날짜의 확인 대기 불참을 한 번에 확인 처리합니다. 이미 확인한 건은 건드리지 않습니다."""
    rows = store.absences.where(("absence_date", "==", data.date), ("status", "==", "submitted"))
    for a in rows:
        store.absences.update(a.id, status="confirmed", confirmed_by=admin.id, confirmed_at=store.now())
    return {"confirmed": len(rows)}


@admin_router.patch("/{absence_id}/confirm", response_model=AdminAbsenceOut)
def confirm_absence(absence_id: int, admin: User = Depends(require_staff)):
    """불참 확인 처리. 이미 확인한 건에 다시 호출해도 안전합니다."""
    a = store.absences.get(absence_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "불참 내역을 찾을 수 없습니다.")
    if a.status != "confirmed":
        a.status = "confirmed"
        a.confirmed_by = admin.id
        a.confirmed_at = store.now()
        store.absences.save(a)
    return _admin_outs([a], admin)[0]
