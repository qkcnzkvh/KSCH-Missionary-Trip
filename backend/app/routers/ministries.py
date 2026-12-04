from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import Response

from app.core.deps import get_current_user, require_staff
from app.db import store
from app.db.users import User
from app.routers.education import _process_uploads
from app.schemas.ministry import CutOrder, CutOut, MinistryCreate, MinistryDetail, MinistrySummary, MinistryUpdate
from app.services import photos as photo_service

# 조회: 로그인한 모든 사용자 / 등록·수정·삭제·컷 이미지 관리: 중간 관리자 이상
router = APIRouter(prefix="/ministries", tags=["ministries"])

MAX_CUTS = 30  # 사역 하나에 올릴 수 있는 스토리보드 컷 수


def _get(ministry_id: int):
    m = store.ministries.get(ministry_id)
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사역을 찾을 수 없습니다.")
    return m


def _cuts(ministry_id: int) -> list:
    return sorted(store.ministry_cuts.where(("ministry_id", "==", ministry_id)), key=lambda c: (c.sort_order, c.id))


def _detail(m, cuts: list | None = None) -> MinistryDetail:
    cuts = _cuts(m.id) if cuts is None else cuts
    return MinistryDetail(
        id=m.id,
        title=m.title,
        summary=m.summary,
        description=m.description,
        script=getattr(m, "script", None),  # 예전에 만든 사역에는 없는 항목
        cuts=[CutOut(id=c.id, width=c.width, height=c.height) for c in cuts],
        created_at=m.created_at,
    )


@router.get("", response_model=list[MinistrySummary])
def list_ministries(user: User = Depends(get_current_user)):
    """등록한 순서대로."""
    items = sorted(store.ministries.where(), key=lambda m: m.id)
    return [MinistrySummary(id=m.id, title=m.title, summary=m.summary) for m in items]


# 컷 이미지 파일: 주소를 알아도 로그인하지 않으면 볼 수 없습니다. ('/{ministry_id}' 보다 먼저 선언해야 합니다)
@router.get("/cuts/{cut_id}")
def get_cut_image(cut_id: int, request: Request, user: User = Depends(get_current_user)):
    etag = f'"c{cut_id}"'  # 컷 이미지 내용은 올린 뒤 바뀌지 않으므로 오래 보관하고 304 로 확인합니다
    headers = {"Cache-Control": "private, max-age=31536000, immutable", "ETag": etag, "X-Content-Type-Options": "nosniff"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    c = store.ministry_cuts.get(cut_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "이미지를 찾을 수 없습니다.")
    try:
        data = photo_service.read_file(c.file_name)
    except ValueError:
        data = None
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "이미지를 찾을 수 없습니다.")
    return Response(
        data,
        media_type=c.content_type,
        headers=headers,
    )


@router.get("/{ministry_id}", response_model=MinistryDetail)
def get_ministry(ministry_id: int, user: User = Depends(get_current_user)):
    return _detail(_get(ministry_id))


@router.post("", response_model=MinistryDetail, status_code=status.HTTP_201_CREATED)
def create_ministry(data: MinistryCreate, admin: User = Depends(require_staff)):
    m = store.ministries.add(
        title=data.title,
        summary=data.summary,
        description=data.description or None,
        script=data.script or None,
        created_by=admin.id,
        created_at=store.now(),
    )
    return _detail(m, [])


@router.patch("/{ministry_id}", response_model=MinistryDetail)
def update_ministry(ministry_id: int, data: MinistryUpdate, admin: User = Depends(require_staff)):
    m = _get(ministry_id)
    sent = data.model_fields_set
    for field in ("title", "summary"):  # 필수 항목은 null 로 지울 수 없음
        if field in sent and getattr(data, field) is not None:
            setattr(m, field, getattr(data, field))
    if "description" in sent:
        m.description = data.description or None
    if "script" in sent:
        m.script = data.script or None
    store.ministries.save(m)
    return _detail(m)


@router.delete("/{ministry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ministry(ministry_id: int, admin: User = Depends(require_staff)):
    _get(ministry_id)
    names = [c.file_name for c in _cuts(ministry_id)]
    store.ministry_cuts.delete_where(("ministry_id", "==", ministry_id))
    store.ministries.delete(ministry_id)
    photo_service.delete_files(names)


# --- 스토리보드 컷 이미지: 올린 순서대로 한 장씩 넘겨 보게 됩니다 ---
@router.post("/{ministry_id}/cuts", response_model=MinistryDetail, status_code=status.HTTP_201_CREATED)
async def add_cuts(ministry_id: int, files: list[UploadFile] = File(...), admin: User = Depends(require_staff)):
    m = _get(ministry_id)
    images = await _process_uploads(files)  # 하나라도 문제가 있으면 아무것도 저장하지 않음
    existing = _cuts(ministry_id)
    if len(existing) + len(images) > MAX_CUTS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"컷 이미지는 사역마다 {MAX_CUTS}장까지 올릴 수 있습니다.")
    start = max((c.sort_order for c in existing), default=-1) + 1
    names: list[str] = []
    try:
        for i, img in enumerate(images):
            name = photo_service.save_file(img)
            names.append(name)
            store.ministry_cuts.add(
                ministry_id=ministry_id,
                file_name=name,
                content_type=img.content_type,
                size=len(img.data),
                width=img.width,
                height=img.height,
                sort_order=start + i,
            )
    except Exception:
        photo_service.delete_files(names)
        raise
    return _detail(m)


@router.put("/{ministry_id}/cuts/order", response_model=MinistryDetail)
def reorder_cuts(ministry_id: int, data: CutOrder, admin: User = Depends(require_staff)):
    m = _get(ministry_id)
    existing = _cuts(ministry_id)
    if sorted(data.ids) != sorted(c.id for c in existing):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "현재 컷 이미지 전체를 새 순서대로 보내 주세요.")
    for i, cut_id in enumerate(data.ids):
        store.ministry_cuts.update(cut_id, sort_order=i)
    return _detail(m)


@router.delete("/{ministry_id}/cuts/{cut_id}", response_model=MinistryDetail)
def delete_cut(ministry_id: int, cut_id: int, admin: User = Depends(require_staff)):
    m = _get(ministry_id)
    target = next((c for c in _cuts(ministry_id) if c.id == cut_id), None)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "컷 이미지를 찾을 수 없습니다.")
    store.ministry_cuts.delete(cut_id)
    photo_service.delete_files([target.file_name])
    return _detail(m)
