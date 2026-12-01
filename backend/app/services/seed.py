import datetime as dt
import logging
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.core.security import hash_password
from app.db import store
from app.db import users as user_repo
from app.db.users import User
from app.routers.notices import _sort_key
from app.schemas.user import normalize_phone
from app.services import photos as photo_service

log = logging.getLogger("uvicorn.error")

SAMPLE_NOTICES = [
    (
        "선교팀 모임 안내 (필독)",
        "이번 주 일요일 오후 2시, 교육관 2층에서 선교팀 정기 모임이 있습니다.\n\n"
        "- 준비물: 성경, 필기구\n- 참석이 어려우신 분은 '불참 사유'를 미리 제출해 주세요.",
        True,
    ),
    (
        "교육 자료 확인 안내",
        "단기선교 준비를 위한 교육 자료(사진)가 등록될 예정입니다.\n모임 전까지 확인을 완료해 주세요.",
        False,
    ),
    (
        "12월 모임 일정 공유",
        "12월 모임은 매주 일요일 오후 2시에 진행됩니다. 자세한 일정은 모임 메뉴에서 확인하세요.",
        False,
    ),
]


def _phone(raw: str) -> str | None:
    try:
        return normalize_phone(raw)
    except ValueError:
        log.warning("환경변수의 전화번호 형식이 올바르지 않아 건너뜁니다: %s", raw)
        return None


def _create(phone: str, password: str, name: str, role: str, label: str) -> User:
    existing = user_repo.get_by_phone(phone)
    if existing is not None:
        return existing
    user = user_repo.create_user(phone=phone, password_hash=hash_password(password), name=name, role=role, status="active")
    if user is None:  # 동시에 만들어진 경우
        user = user_repo.get_by_phone(phone)
    else:
        log.info("%s 계정을 생성했습니다: %s", label, phone)
    return user


def ensure_admin() -> User | None:
    """환경변수(ADMIN_PHONE / ADMIN_PASSWORD)로 첫 관리자 계정을 만듭니다. 이미 있으면 건드리지 않습니다."""
    if not settings.admin_phone or not settings.admin_password:
        return None
    phone = _phone(settings.admin_phone)
    if phone is None:
        return None
    user = _create(phone, settings.admin_password, settings.admin_name, "owner", "첫 관리자")
    if user is not None and user.role != "owner":  # 예전에 마스터로 만들어진 계정을 최상위 관리자(owner)로 올림
        user.role = "owner"
        user_repo.save(user)
        log.info("첫 관리자 계정을 관리자(owner) 등급으로 올렸습니다: %s", phone)
    return user


def ensure_demo_admin() -> None:
    """관리자 권한을 가진 데모 계정을 만듭니다 (DEMO_ADMIN_PHONE / DEMO_ADMIN_PASSWORD 설정 시)."""
    if not settings.demo_admin_enabled:
        return
    if settings.cookie_secure:
        # HTTPS 로 배포한 환경(운영)으로 보이는데 관리자 데모 계정이 켜져 있으면 크게 경고
        log.warning("운영 환경으로 보이는데 관리자 데모 계정이 켜져 있습니다. DEMO_ADMIN_PHONE/PASSWORD 를 비워 주세요.")
    phone = _phone(settings.demo_admin_phone)
    if phone is None:
        return
    _create(phone, settings.demo_admin_password, settings.demo_admin_name, "admin", "관리자 데모")


def ensure_demo(admin: User | None) -> None:
    """데모용 팀원 계정, 샘플 공지·모임·출석을 만듭니다 (DEMO_PHONE / DEMO_PASSWORD 설정 시)."""
    if not settings.demo_enabled:
        return
    phone = _phone(settings.demo_phone)
    if phone is None:
        return
    demo = _create(phone, settings.demo_password, settings.demo_name, "member", "데모")
    if admin is None:
        return
    if store.notices.count() == 0:
        _seed_notices(admin)
    if store.meetings.count() == 0:
        _seed_meetings(admin, demo)
    if store.absences.count() == 0:
        _seed_absences(admin, demo)
    if store.education_posts.count() == 0:
        _seed_education(admin)


def _seed_notices(admin: User) -> None:
    base = store.now()
    # 목록은 고정 공지 → 최신순이므로, 아래쪽 공지부터 만들어 위쪽이 가장 최근이 되게 함
    for i, (title, content, pinned) in enumerate(reversed(SAMPLE_NOTICES)):
        nid = store.next_id("notices")
        created = base + dt.timedelta(seconds=i)
        store.notices.put(
            str(nid),
            title=title,
            content=content,
            is_pinned=pinned,
            author_id=admin.id,
            created_at=created,
            updated_at=created,
            sort_key=_sort_key(pinned, created, nid),
        )
    log.info("샘플 공지를 생성했습니다.")


def _next_sunday() -> dt.date:
    today = dt.datetime.now(ZoneInfo(settings.timezone)).date()
    return today + dt.timedelta(days=(6 - today.weekday()) % 7)


def _seed_meetings(admin: User, demo: User) -> None:
    """다음 일요일 모임 1개 + 그 전날 토요일 모임 1개 + 지난 일요일 모임 3개(데모 팀원의 출석·지각·결석 기록 포함)."""
    next_sunday = _next_sunday()
    now = store.now()
    store.meetings.add(
        title="주일 선교팀 모임",
        date=next_sunday,
        start_time=dt.time(14, 0),
        location="교육관 2층",
        description="단기선교 준비 상황을 나누고 기도하는 시간입니다. 성경과 필기구를 준비해 주세요.",
        created_by=admin.id,
        created_at=now,
    )
    store.meetings.add(
        title="토요 선교팀 모임",
        date=next_sunday - dt.timedelta(days=1),
        start_time=dt.time(14, 0),
        location="교육관 2층",
        description=None,
        created_by=admin.id,
        created_at=now,
    )
    past = [
        (next_sunday - dt.timedelta(days=7 * n), "present" if n == 1 else "late" if n == 2 else "absent")
        for n in (1, 2, 3)
    ]
    for d, demo_status in past:
        m = store.meetings.add(
            title="주일 선교팀 모임", date=d, start_time=dt.time(14, 0), location="교육관 2층", description=None,
            created_by=admin.id, created_at=now,
        )
        for uid, st in ((demo.id, demo_status), (admin.id, "present")):
            store.attendances.put(
                f"{m.id}_{uid}", meeting_id=m.id, user_id=uid, status=st, note=None, checked_by=admin.id, checked_at=now
            )
    log.info("샘플 모임·출석을 생성했습니다.")


def _seed_absences(admin: User, demo: User) -> None:
    """데모 팀원의 불참 2건: 지난 모임(관리자 확인 완료) + 다음 모임 다음 주(확인 대기)."""
    next_sunday = _next_sunday()
    past_day = next_sunday - dt.timedelta(days=21)
    past_meeting = store.meetings.first(("date", "==", past_day))
    items = [
        (past_day, "감기 몸살로 참석이 어렵습니다.", "confirmed", past_meeting.id if past_meeting else None),
        (next_sunday + dt.timedelta(days=7), "가족 행사가 있어 이번 주는 참석하지 못합니다.", "submitted", None),
    ]
    for day, reason, st, meeting_id in items:
        store.absence_keys.create(f"{demo.id}_{day.isoformat()}", user_id=demo.id)
        store.absences.add(
            user_id=demo.id,
            meeting_id=meeting_id,
            absence_date=day,
            reason=reason,
            status=st,
            confirmed_by=admin.id if st == "confirmed" else None,
            confirmed_at=store.now() if st == "confirmed" else None,
            created_at=store.now(),
        )
    log.info("샘플 불참 내역을 생성했습니다.")


_SAMPLE_COLORS = [("#895C37", "#F0EAE3"), ("#694B2B", "#E8DCCB"), ("#A5463C", "#F3E3DF"), ("#53301C", "#DDD0C4")]


def _sample_image(label: str, idx: int) -> bytes:
    """데모용 안내 이미지를 그림으로 생성합니다 (실제 사진 대신)."""
    import io

    from PIL import Image, ImageDraw, ImageFont

    fg, bg = _SAMPLE_COLORS[idx % len(_SAMPLE_COLORS)]
    img = Image.new("RGB", (1200, 800), bg)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((90, 90, 1110, 710), radius=48, outline=fg, width=10)
    d.ellipse((150, 150, 330, 330), fill=fg)
    for row in range(4):
        d.rounded_rectangle((400, 170 + row * 110, 1020 - row * 90, 220 + row * 110), radius=24, fill=fg)
    d.text((150, 560), label, fill=fg, font=ImageFont.load_default(size=72))
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def _seed_education(admin: User) -> None:
    samples = [
        ("단기선교 준비 교육 (샘플)", "현지 문화와 기본 안전 수칙을 정리한 자료입니다. 사진을 넘겨 가며 확인한 뒤 '확인 완료'를 눌러 주세요.", 3),
        ("현지 언어 기초 표현 (샘플)", "인사말과 감사 표현을 모았습니다. 모임 전까지 한 번씩 읽어 주세요.", 2),
    ]
    for title, description, count in samples:
        post = store.education_posts.add(
            title=title, description=description, created_by=admin.id, created_at=store.now(), photo_count=count, cover_photo_id=None
        )
        cover = None
        for i in range(count):
            img = photo_service.process_image(_sample_image(f"Sample {i + 1}/{count}", i))
            name = photo_service.save_file(img)
            ph = store.education_photos.add(
                post_id=post.id,
                file_name=name,
                content_type=img.content_type,
                size=len(img.data),
                width=img.width,
                height=img.height,
                sort_order=i,
            )
            cover = cover or ph.id
        store.education_posts.update(post.id, cover_photo_id=cover)
    log.info("샘플 교육 자료를 생성했습니다.")
