from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from app.core.clock import today
from app.core.deps import can_view_phone, get_current_user, require_staff
from app.db import store
from app.db import users as user_repo
from app.db.users import User
from app.schemas.education import (
    EducationDetail,
    EducationSummary,
    EducationUpdate,
    PhotoOut,
    TagCreate,
    TagName_,
    TagOut,
)
from app.schemas.notice import NoticeReader, NoticeReads
from app.services import photos as photo_service

# 조회·확인 완료: 로그인한 모든 사용자 / 업로드·수정·삭제·확인 현황: 관리자
router = APIRouter(prefix="/education", tags=["education"])
admin_router = APIRouter(prefix="/admin/education", tags=["admin"], dependencies=[Depends(require_staff)])


def _checked_ids(user: User, posts: list) -> set:
    return set(store.education_checks.get_many([f"{p.id}_{user.id}" for p in posts]))


def _photos(post_id: int) -> list:
    return sorted(store.education_photos.where(("post_id", "==", post_id)), key=lambda ph: (ph.sort_order, ph.id))


def _refresh(post) -> list:
    """사진 수·대표 사진 정보를 글에 미리 계산해 둡니다 (목록 화면에서 사진을 다시 읽지 않도록)."""
    photos = _photos(post.id)
    post.photo_count = len(photos)
    post.cover_photo_id = photos[0].id if photos else None
    store.education_posts.save(post)
    return photos


def _view(user: User, p, photos: list | None = None) -> EducationDetail:
    checked = f"{p.id}_{user.id}" in _checked_ids(user, [p])
    photos = _photos(p.id) if photos is None else photos
    return EducationDetail(
        id=p.id,
        title=p.title,
        created_at=p.created_at,
        photo_count=len(photos),
        cover_photo_id=photos[0].id if photos else None,
        is_checked=checked,
        tag=getattr(p, "tag", None),
        description=p.description,
        photos=[PhotoOut(id=ph.id, width=ph.width, height=ph.height) for ph in photos],
    )


def _get_post(post_id: int):
    p = store.education_posts.get(post_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "교육 자료를 찾을 수 없습니다.")
    return p


def _auto_title() -> str:
    """제목을 비우면 '교육 자료 12월 1일'. 같은 날 또 올리면 '교육 자료 12월 1일 (2)', '(3)' … 으로 구분합니다."""
    t = today()
    base = f"교육 자료 {t.month}월 {t.day}일"
    same = store.education_posts.where(("title", ">=", base), ("title", "<", base + "\uf8ff"))
    taken = {p.title for p in same}
    if base not in taken:
        return base
    n = 2
    while f"{base} ({n})" in taken:
        n += 1
    return f"{base} ({n})"


def _allocate_number(tag) -> int:
    """번호를 트랜잭션 카운터로 받아서, 두 사람이 동시에 올려도 같은 번호가 나오지 않게 합니다.
    (카운터는 이미 올라온 자료의 가장 큰 번호보다 작게 시작하지 않도록 맞춥니다.)"""
    floor = _next_number(tag.name)
    n = store.next_id(f"edu_tag_{tag.id}")
    while n < floor:
        n = store.next_id(f"edu_tag_{tag.id}")
    return n


def _next_number(tag_name: str) -> int:
    """그 태그로 만든 자료 중 가장 큰 번호 + 1 (중간 자료를 지워도 번호가 겹치지 않게)."""
    nums = [p.tag_no for p in store.education_posts.where(("tag", "==", tag_name)) if getattr(p, "tag_no", None)]
    return max(nums, default=0) + 1


def _short(name: str | None) -> str:
    return (name or "파일")[:40]


async def _process_uploads(files: list[UploadFile]) -> list[photo_service.ProcessedImage]:
    """모든 파일을 먼저 검사·변환하고, 하나라도 문제가 있으면 아무것도 저장하지 않습니다."""
    if not files:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "사진을 한 장 이상 선택해 주세요.")
    if len(files) > photo_service.MAX_PHOTOS_PER_POST:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"사진은 한 번에 {photo_service.MAX_PHOTOS_PER_POST}장까지 올릴 수 있습니다."
        )
    out = []
    for f in files:
        raw = await f.read(photo_service.MAX_BYTES + 1)
        if len(raw) > photo_service.MAX_BYTES:
            raise HTTPException(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                f"'{_short(f.filename)}' 파일이 10MB를 넘습니다. 용량을 줄여서 다시 올려 주세요.",
            )
        try:
            out.append(await run_in_threadpool(photo_service.process_image, raw))
        except photo_service.InvalidImage:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"'{_short(f.filename)}' 은(는) 올릴 수 없는 파일입니다. JPEG, PNG, WebP 사진만 올릴 수 있습니다.",
            )
    return out


def _store_photos(post, images: list[photo_service.ProcessedImage]) -> list[str]:
    """파일을 저장하고 사진 정보를 추가합니다. 저장한 파일명 목록을 돌려줍니다(실패 시 정리용)."""
    start = max((ph.sort_order for ph in _photos(post.id)), default=-1) + 1
    names: list[str] = []
    try:
        for i, img in enumerate(images):
            name = photo_service.save_file(img)
            names.append(name)
            store.education_photos.add(
                post_id=post.id,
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
    return names


# 분류(태그) 목록: 로그인한 모두가 볼 수 있습니다. (교육 화면에서 분류별로 묶어 보여주기 위함)
@router.get("/tags", response_model=list[TagName_])
def public_tags(user: User = Depends(get_current_user)):
    tags = sorted(store.education_tags.where(), key=lambda t: (t.created_at, t.id))
    return [TagName_(id=t.id, name=t.name) for t in tags]


@router.get("", response_model=list[EducationSummary])
def list_posts(user: User = Depends(get_current_user)):
    posts = store.education_posts.where(order="created_at", desc=True)
    posts.sort(key=lambda p: (p.created_at, p.id), reverse=True)
    checked = _checked_ids(user, posts)
    return [
        EducationSummary(
            id=p.id,
            title=p.title,
            created_at=p.created_at,
            photo_count=p.photo_count,
            cover_photo_id=p.cover_photo_id,
            is_checked=f"{p.id}_{user.id}" in checked,
            tag=getattr(p, "tag", None),
        )
        for p in posts
    ]


# 사진 파일: 주소를 알아도 로그인하지 않으면 볼 수 없습니다.
@router.get("/photos/{photo_id}")
def get_photo(photo_id: int, request: Request, w: int | None = None, user: User = Depends(get_current_user)):
    """w=400 이면 목록용 작은 사진. 사진 내용은 한 번 올리면 바뀌지 않으므로 브라우저가 1년 보관하고, 다시 물으면 304 로 답합니다."""
    if w is not None and w not in photo_service.THUMB_WIDTHS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "지원하지 않는 크기입니다.")
    etag = f'"p{photo_id}-{w or 0}"'
    headers = {"Cache-Control": "private, max-age=31536000, immutable", "ETag": etag, "X-Content-Type-Options": "nosniff"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    ph = store.education_photos.get(photo_id)
    if ph is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사진을 찾을 수 없습니다.")
    try:
        data = photo_service.read_thumbnail(ph.file_name, w) if w else photo_service.read_file(ph.file_name)
    except ValueError:
        data = None
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사진을 찾을 수 없습니다.")
    return Response(data, media_type="image/webp" if w else ph.content_type, headers=headers)


@router.get("/{post_id}", response_model=EducationDetail)
def get_post(post_id: int, user: User = Depends(get_current_user)):
    return _view(user, _get_post(post_id))


@router.put("/{post_id}/check")
def check_post(post_id: int, user: User = Depends(get_current_user)):
    """확인 완료 처리. 여러 번 호출해도 한 번만 기록됩니다."""
    _get_post(post_id)
    store.education_checks.create(f"{post_id}_{user.id}", post_id=post_id, user_id=user.id, checked_at=store.now())
    return {"is_checked": True}


@router.post("", response_model=EducationDetail, status_code=status.HTTP_201_CREATED)
async def create_post(
    title: str = Form(""),  # 선택. 태그를 고르면 "태그 번호", 둘 다 없으면 날짜로 자동 생성
    tag_id: int | None = Form(None),
    description: str = Form(""),
    files: list[UploadFile] = File(...),
    admin: User = Depends(require_staff),
):
    title, description = title.strip(), description.strip()
    tag = None
    if tag_id is not None:
        tag = store.education_tags.get(tag_id)
        if tag is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "태그를 찾을 수 없습니다.")
    tag_no = _allocate_number(tag) if tag else None
    if not title:
        title = f"{tag.name} {tag_no}" if tag else _auto_title()
    if len(title) > 100:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "제목은 100자 이하로 입력해 주세요.")
    if len(description) > 2000:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "설명은 2000자 이하로 입력해 주세요.")
    images = await _process_uploads(files)

    post = store.education_posts.add(
        title=title,
        tag=tag.name if tag else None,
        tag_no=tag_no,
        description=description or None,
        created_by=admin.id,
        created_at=store.now(),
        photo_count=0,
        cover_photo_id=None,
    )
    try:
        _store_photos(post, images)
    except Exception:
        store.education_posts.delete(post.id)  # 사진 저장에 실패하면 글도 만들지 않음
        raise
    return _view(admin, post, _refresh(post))


@router.post("/{post_id}/photos", response_model=EducationDetail, status_code=status.HTTP_201_CREATED)
async def add_photos(post_id: int, files: list[UploadFile] = File(...), admin: User = Depends(require_staff)):
    post = _get_post(post_id)
    images = await _process_uploads(files)
    if post.photo_count + len(images) > photo_service.MAX_PHOTOS_PER_POST:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"한 교육 자료에는 사진을 {photo_service.MAX_PHOTOS_PER_POST}장까지 올릴 수 있습니다.",
        )
    _store_photos(post, images)
    return _view(admin, post, _refresh(post))


@router.patch("/{post_id}", response_model=EducationDetail)
def update_post(post_id: int, data: EducationUpdate, admin: User = Depends(require_staff)):
    post = _get_post(post_id)
    if data.title is not None:
        post.title = data.title
    if "description" in data.model_fields_set:
        post.description = data.description or None
    store.education_posts.save(post)
    return _view(admin, post)


@router.delete("/{post_id}/photos/{photo_id}", response_model=EducationDetail)
def delete_photo(post_id: int, photo_id: int, admin: User = Depends(require_staff)):
    post = _get_post(post_id)
    photos = _photos(post_id)
    target = next((ph for ph in photos if ph.id == photo_id), None)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사진을 찾을 수 없습니다.")
    if len(photos) <= 1:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "마지막 사진은 삭제할 수 없습니다. 교육 자료를 삭제해 주세요.")
    store.education_photos.delete(photo_id)
    photo_service.delete_files([target.file_name])
    return _view(admin, post, _refresh(post))


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(post_id: int, admin: User = Depends(require_staff)):
    _get_post(post_id)
    names = [ph.file_name for ph in _photos(post_id)]
    store.education_photos.delete_where(("post_id", "==", post_id))
    store.education_checks.delete_where(("post_id", "==", post_id))
    store.education_posts.delete(post_id)
    photo_service.delete_files(names)


@admin_router.get("/{post_id}/checks", response_model=NoticeReads)
def post_checks(post_id: int, viewer: User = Depends(get_current_user)):
    """활성 회원 전체의 확인 완료 여부. 아직 확인하지 않은 사람이 위에 오도록 정렬합니다."""
    _get_post(post_id)
    checked = {c.user_id: c.checked_at for c in store.education_checks.where(("post_id", "==", post_id))}
    members = [
        NoticeReader(
            id=u.id,
            name=u.name,
            phone=u.phone if can_view_phone(viewer) else None,
            role=u.role,
            read_at=checked.get(u.id),
        )
        for u in user_repo.active_members(include_unclaimed=False)
    ]
    members.sort(key=lambda m: (m.read_at is not None, m.name))
    return NoticeReads(total=len(members), read_count=sum(1 for m in members if m.read_at), members=members)


# --- 태그: 관리자가 만들고, 올릴 때 고르면 "태그 번호" 제목이 자동으로 붙습니다 ---
def _tag_out(t) -> TagOut:
    return TagOut(id=t.id, name=t.name, next_title=f"{t.name} {_next_number(t.name)}")


@admin_router.get("/tags", response_model=list[TagOut])
def list_tags():
    tags = sorted(store.education_tags.where(), key=lambda t: (t.created_at, t.id))
    return [_tag_out(t) for t in tags]


@admin_router.post("/tags", response_model=TagOut, status_code=status.HTTP_201_CREATED)
def create_tag(data: TagCreate, admin: User = Depends(require_staff)):
    if store.education_tags.first(("name", "==", data.name)):
        raise HTTPException(status.HTTP_409_CONFLICT, "같은 이름의 태그가 이미 있습니다.")
    return _tag_out(store.education_tags.add(name=data.name, created_by=admin.id, created_at=store.now()))


@admin_router.delete("/tags/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(tag_id: int):
    """태그만 지웁니다. 이미 올린 자료의 제목은 그대로 남습니다."""
    if store.education_tags.get(tag_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "태그를 찾을 수 없습니다.")
    store.education_tags.delete(tag_id)
