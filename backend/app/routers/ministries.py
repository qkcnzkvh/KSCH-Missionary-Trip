from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import get_current_user, require_staff
from app.db import store
from app.db.users import User
from app.schemas.ministry import MinistryCreate, MinistryDetail, MinistrySummary, MinistryUpdate

# 조회: 로그인한 모든 사용자 / 등록·수정·삭제: 중간 관리자 이상
router = APIRouter(prefix="/ministries", tags=["ministries"])


def _get(ministry_id: int):
    m = store.ministries.get(ministry_id)
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사역을 찾을 수 없습니다.")
    return m


def _detail(m) -> MinistryDetail:
    return MinistryDetail(id=m.id, title=m.title, summary=m.summary, description=m.description, created_at=m.created_at)


@router.get("", response_model=list[MinistrySummary])
def list_ministries(user: User = Depends(get_current_user)):
    """등록한 순서대로."""
    items = sorted(store.ministries.where(), key=lambda m: m.id)
    return [MinistrySummary(id=m.id, title=m.title, summary=m.summary) for m in items]


@router.get("/{ministry_id}", response_model=MinistryDetail)
def get_ministry(ministry_id: int, user: User = Depends(get_current_user)):
    return _detail(_get(ministry_id))


@router.post("", response_model=MinistryDetail, status_code=status.HTTP_201_CREATED)
def create_ministry(data: MinistryCreate, admin: User = Depends(require_staff)):
    m = store.ministries.add(
        title=data.title,
        summary=data.summary,
        description=data.description or None,
        created_by=admin.id,
        created_at=store.now(),
    )
    return _detail(m)


@router.patch("/{ministry_id}", response_model=MinistryDetail)
def update_ministry(ministry_id: int, data: MinistryUpdate, admin: User = Depends(require_staff)):
    m = _get(ministry_id)
    sent = data.model_fields_set
    for field in ("title", "summary"):  # 필수 항목은 null 로 지울 수 없음
        if field in sent and getattr(data, field) is not None:
            setattr(m, field, getattr(data, field))
    if "description" in sent:
        m.description = data.description or None
    store.ministries.save(m)
    return _detail(m)


@router.delete("/{ministry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ministry(ministry_id: int, admin: User = Depends(require_staff)):
    _get(ministry_id)
    store.ministries.delete(ministry_id)
