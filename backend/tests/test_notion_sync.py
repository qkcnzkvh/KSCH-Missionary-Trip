"""Notion 결석 사유 → 불참 사유 제출 동기화: 새로 만들기, 고친 댓글 반영, 직접 낸 불참·확인된 불참 보호, 지난 날짜 무시, 접근 제어."""
import datetime as dt
import random

from app.core.clock import today
from app.core.config import settings
from app.db import store
from app.services import notion_sync
from tests.conftest import API, new_client


def _d(days: int) -> str:
    return (today() + dt.timedelta(days=days)).isoformat()


def _name() -> str:
    return "노션" + "".join(random.choices("가나다라마바사아자차카타파하", k=6))


def _page(days: int, *comments: tuple[str, str]):
    return {"date": _d(days), "comments": [{"author": a, "text": t} for a, t in comments]}


def _mine(user_id: int):
    return store.absences.where(("user_id", "==", user_id))


def test_creates_updates_and_keeps_protected(make_member):
    a, b, c = make_member(_name()), make_member(_name()), make_member(_name())
    na, nb, nc = (store.users.get(m.user_id).name for m in (a, b, c))

    # 처음: 새로 만들어짐 (같은 사람의 두 댓글은 이어 붙음)
    pages = [_page(3, (na, "알바"), (na, "2시 이후 불가"), (nb, "시험"))]
    rep = notion_sync.sync_upcoming(pages, today=today(), aliases={})
    assert rep["created"] == 2
    ra = _mine(a.user_id)
    assert len(ra) == 1 and ra[0].reason == "알바 / 2시 이후 불가" and ra[0].status == "submitted" and ra[0].source == "notion"

    # 다시 실행: 변화 없음
    assert notion_sync.sync_upcoming(pages, today=today(), aliases={})["unchanged"] == 2

    # Notion 에서 고침 → 확인 전이면 반영
    rep = notion_sync.sync_upcoming([_page(3, (na, "알바 취소"), (nb, "시험"))], today=today(), aliases={})
    assert rep["updated"] == 1 and _mine(a.user_id)[0].reason == "알바 취소"

    # 관리자가 확인한 뒤에는 건드리지 않음
    store.absences.update(_mine(b.user_id)[0].id, status="confirmed")
    rep = notion_sync.sync_upcoming([_page(3, (nb, "시험 연기"))], today=today(), aliases={})
    assert rep["kept_existing"] == 1 and _mine(b.user_id)[0].reason == "시험"

    # 팀원이 앱에서 직접 낸 불참은 건드리지 않음
    assert c.post(f"{API}/absences", json={"absence_date": _d(4), "reason": "직접 제출"}).status_code == 201
    rep = notion_sync.sync_upcoming([_page(4, (nc, "노션 댓글"))], today=today(), aliases={})
    assert rep["kept_existing"] == 1 and _mine(c.user_id)[0].reason == "직접 제출"


def test_dry_run_past_dates_and_unknown_names(make_member):
    m = make_member(_name())
    n = store.users.get(m.user_id).name
    rep = notion_sync.sync_upcoming([_page(2, (n, "여행"))], today=today(), aliases={}, dry_run=True)
    assert rep["created"] == 1 and _mine(m.user_id) == []  # 미리 보기는 저장하지 않음

    # 어제 날짜는 읽지 않음
    assert notion_sync.sync_upcoming([_page(-1, (n, "여행"))], today=today(), aliases={})["created"] == 0
    # 오늘은 포함
    assert notion_sync.sync_upcoming([_page(0, (n, "오늘 결석"))], today=today(), aliases={})["created"] == 1
    # 앱에 없는 이름은 만들지 않고 알림, 별칭이 있으면 연결
    rep = notion_sync.sync_upcoming([_page(5, ("없는사람", "사유"))], today=today(), aliases={})
    assert rep["created"] == 0 and len(rep["unknown"]) == 1
    rep = notion_sync.sync_upcoming([_page(5, ("별명", "사유"))], today=today(), aliases={"별명": n})
    assert rep["created"] == 1


def test_endpoint_access_control(monkeypatch, make_member):
    c = new_client()
    monkeypatch.setattr(settings, "notion_sync_key", "")
    assert c.post(f"{API}/notion/sync").status_code == 404  # 설정 전에는 꺼져 있음

    monkeypatch.setattr(settings, "notion_sync_key", "short")
    monkeypatch.setattr(settings, "notion_token", "t")
    monkeypatch.setattr(settings, "notion_database_id", "d")
    assert c.post(f"{API}/notion/sync", headers={"X-Sync-Key": "short"}).status_code == 404  # 짧은 키는 기능을 켜지 않음

    monkeypatch.setattr(settings, "notion_sync_key", "k" * 40)
    monkeypatch.setattr(settings, "notion_token", "t")
    monkeypatch.setattr(settings, "notion_database_id", "d")
    assert c.post(f"{API}/notion/sync", headers={"X-Sync-Key": "wrong"}).status_code == 403
    assert c.post(f"{API}/notion/sync").status_code == 403

    for _ in range(8):  # 틀린 키를 계속 보내 잠금 상태로 만들어도
        c.post(f"{API}/notion/sync", headers={"X-Sync-Key": "wrong"})
    assert c.post(f"{API}/notion/sync", headers={"X-Sync-Key": "wrong"}).status_code == 429

    m = make_member(_name())
    n = store.users.get(m.user_id).name
    monkeypatch.setattr(notion_sync, "fetch_upcoming", lambda *a, **k: [_page(2, (n, "여행"))])
    r = c.post(f"{API}/notion/sync", headers={"X-Sync-Key": "k" * 40})  # 올바른 키는 통과
    assert r.status_code == 200 and r.json()["created"] == 1


def test_new_notion_reasons_notify_admin_until_seen(admin, make_member):
    """동기화가 만들거나 고친 사유는 관리자에게 '새 알림'으로 보이고, 본 뒤에는 꺼진다."""
    m = make_member(_name())
    n = store.users.get(m.user_id).name
    base = admin.get(f"{API}/admin/absences/notion-new-count").json()["count"]

    notion_sync.sync_upcoming([_page(6, (n, "시험"))], today=today(), aliases={})
    assert admin.get(f"{API}/admin/absences/notion-new-count").json()["count"] == base + 1
    row = next(a for a in admin.get(f"{API}/admin/absences").json() if a["user_id"] == m.user_id)
    assert row["from_notion"] is True and row["notion_new"] is True

    # 본 것으로 표시하면 알림이 꺼짐
    assert admin.post(f"{API}/admin/absences/notion-seen", json={"ids": [row["id"]]}).json()["cleared"] == 1
    assert admin.get(f"{API}/admin/absences/notion-new-count").json()["count"] == base
    # 변화 없는 재실행은 알림을 다시 켜지 않음
    notion_sync.sync_upcoming([_page(6, (n, "시험"))], today=today(), aliases={})
    assert admin.get(f"{API}/admin/absences/notion-new-count").json()["count"] == base
    # Notion 에서 고치면 다시 알림
    notion_sync.sync_upcoming([_page(6, (n, "시험 연기"))], today=today(), aliases={})
    assert admin.get(f"{API}/admin/absences/notion-new-count").json()["count"] == base + 1


def test_notion_notification_endpoints_need_staff(make_member):
    m = make_member(_name())
    assert m.get(f"{API}/admin/absences/notion-new-count").status_code == 403
    assert m.post(f"{API}/admin/absences/notion-seen", json={"ids": [1]}).status_code == 403
    assert new_client().get(f"{API}/admin/absences/notion-new-count").status_code == 401
