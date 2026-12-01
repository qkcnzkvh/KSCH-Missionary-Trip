from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import can_view_phone, get_current_user, require_staff
from app.db import store
from app.db import users as user_repo
from app.db.users import User
from app.schemas.notice import (
    NoticeCreate,
    NoticeDetail,
    NoticeOrder,
    NoticeReader,
    NoticeReads,
    NoticeSummary,
    NoticeUpdate,
    UnreadCount,
)

# 조회: 로그인한 모든 사용자 / 작성·수정·삭제: 관리자
router = APIRouter(prefix="/notices", tags=["notices"])
# 확인 현황: 관리자 전용
admin_router = APIRouter(prefix="/admin/notices", tags=["admin"], dependencies=[Depends(require_staff)])


def _sort_key(pinned: bool, created, notice_id: int) -> str:
    """고정 공지가 위, 그다음 최신순. 한 필드만 정렬하면 되도록 미리 만들어 두는 값(복합 색인 불필요)."""
    return f"{1 if pinned else 0}{created.strftime('%Y%m%d%H%M%S%f')}{notice_id:012d}"


def _read_ids(user: User, notices: list) -> set:
    keys = [f"{n.id}_{user.id}" for n in notices]
    return set(store.notice_reads.get_many(keys))


def _summaries(user: User, notices: list) -> list[dict]:
    reads = _read_ids(user, notices)
    authors = user_repo_authors(notices)
    return [
        {
            "id": n.id,
            "title": n.title,
            "is_pinned": n.is_pinned,
            "author_name": authors[n.author_id].name if n.author_id in authors else None,
            "created_at": n.created_at,
            "is_read": f"{n.id}_{user.id}" in reads,
        }
        for n in notices
    ]


def user_repo_authors(notices: list) -> dict:
    return store.users.get_many([n.author_id for n in notices])


def _detail(user: User, n) -> NoticeDetail:
    return NoticeDetail(**_summaries(user, [n])[0], content=n.content, updated_at=n.updated_at)


def _get(notice_id: int):
    n = store.notices.get(notice_id)
    if n is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "공지사항을 찾을 수 없습니다.")
    return n


@router.get("", response_model=list[NoticeSummary])
def list_notices(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
):
    notices = store.notices.where(order="sort_key", desc=True, limit=limit, offset=offset)
    return [NoticeSummary(**s) for s in _summaries(user, notices)]


# 주의: /{notice_id} 보다 먼저 선언해야 합니다.
@router.get("/unread-count", response_model=UnreadCount)
def unread_count(user: User = Depends(get_current_user)):
    # 공지가 지워지면 그 공지의 확인 기록도 함께 지우므로 (전체 공지 수 - 내가 읽은 수) 가 안 읽은 수입니다.
    total = store.notices.count()
    read = store.notice_reads.count(("user_id", "==", user.id))
    return UnreadCount(count=max(total - read, 0))


@router.get("/{notice_id}", response_model=NoticeDetail)
def get_notice(notice_id: int, user: User = Depends(get_current_user)):
    return _detail(user, _get(notice_id))


@router.post("/{notice_id}/read")
def mark_read(notice_id: int, user: User = Depends(get_current_user)):
    """공지 확인 처리. 여러 번 호출해도 한 번만 기록됩니다."""
    _get(notice_id)
    store.notice_reads.create(f"{notice_id}_{user.id}", notice_id=notice_id, user_id=user.id, read_at=store.now())
    return {"is_read": True}


@router.post("", response_model=NoticeDetail, status_code=status.HTTP_201_CREATED)
def create_notice(data: NoticeCreate, admin: User = Depends(require_staff)):
    nid = store.next_id("notices")
    created = store.now()
    n = store.notices.put(
        str(nid),
        title=data.title,
        content=data.content,
        is_pinned=data.is_pinned,
        author_id=admin.id,
        created_at=created,
        updated_at=created,
        sort_key=_sort_key(data.is_pinned, created, nid),
    )
    return _detail(admin, n)


@router.patch("/{notice_id}", response_model=NoticeDetail)
def update_notice(notice_id: int, data: NoticeUpdate, admin: User = Depends(require_staff)):
    n = _get(notice_id)
    was_pinned = n.is_pinned
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(n, field, value)
    n.updated_at = store.now()
    if was_pinned != n.is_pinned:  # 고정 여부를 바꿨을 때만 순서를 다시 계산 (제목·내용만 고치면 직접 바꾼 순서 유지)
        n.sort_key = _sort_key(n.is_pinned, n.created_at, n.id)
    store.notices.save(n)
    return _detail(admin, n)


@router.delete("/{notice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notice(notice_id: int, admin: User = Depends(require_staff)):
    _get(notice_id)
    store.notices.delete(notice_id)
    store.notice_reads.delete_where(("notice_id", "==", notice_id))  # 확인 기록도 함께 삭제


@admin_router.get("/{notice_id}/reads", response_model=NoticeReads)
def notice_reads(notice_id: int, viewer: User = Depends(get_current_user)):
    """활성 회원 전체의 확인 여부. 안 읽은 사람이 위에 오도록 정렬합니다."""
    _get(notice_id)
    read_at = {r.user_id: r.read_at for r in store.notice_reads.where(("notice_id", "==", notice_id))}
    members = [
        NoticeReader(
            id=u.id,
            name=u.name,
            phone=u.phone if can_view_phone(viewer) else None,
            role=u.role,
            read_at=read_at.get(u.id),
        )
        for u in user_repo.active_members(include_unclaimed=False)
    ]
    members.sort(key=lambda m: (m.read_at is not None, m.name))
    return NoticeReads(total=len(members), read_count=sum(1 for m in members if m.read_at), members=members)


@admin_router.put("/order", status_code=status.HTTP_204_NO_CONTENT)
def reorder_notices(data: NoticeOrder):
    """관리자가 끌어서 바꾼 순서를 저장합니다. ids 는 화면에 보이는 순서(위 → 아래)이고, 고정 공지 위로도 옮길 수 있습니다.
    기존 순서 값을 새 순서대로 다시 나눠 주는 방식이라 목록에 없는 다른 공지의 위치는 영향받지 않습니다."""
    ids = data.ids
    if len(set(ids)) != len(ids):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "같은 공지가 중복되어 있습니다.")
    found = store.notices.get_many(ids)
    if any(i not in found for i in ids):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "공지사항을 찾을 수 없습니다.")
    keys = sorted((found[i].sort_key for i in ids), reverse=True)  # 위쪽일수록 큰 값
    for i, key in zip(ids, keys):
        if found[i].sort_key != key:
            store.notices.update(i, sort_key=key)
