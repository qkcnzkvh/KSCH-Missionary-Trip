"""가입 전 명단(출석 기록만 있는 팀원): 가져오기, 출석부 표시, 같은 이름으로 가입하면 연결."""
import datetime as dt

from app.core.config import settings
from app.db import store
from app.services.roster_import import import_attendance
from tests.conftest import API, new_client
from tests.conftest import new_phone as random_phone

DAY1, DAY2 = "2026-11-07", "2026-11-08"  # 토, 일


def _data(prefix):
    a, b, c = f"{prefix}가", f"{prefix}나", f"{prefix}다"
    return a, b, c, {
        "names": [a, b, c],
        "dates": {
            DAY1: {"present": [a, b], "reasons": {c: "시험"}},
            DAY2: {"present": [a], "reasons": {}},
        },
    }


def _admin_id(admin):
    return admin.get(f"{API}/auth/me").json()["id"]


def test_import_creates_meetings_roster_and_attendance_and_is_idempotent(admin):
    a, b, c, data = _data("명단시험")
    r = import_attendance(data, _admin_id(admin))
    assert r["placeholders_created"] == 3 and r["records"] == 6 and r["problems"] == []
    r2 = import_attendance(data, _admin_id(admin))  # 다시 해도 중복 없음
    assert r2["placeholders_created"] == 0 and r2["records"] == 0 and r2["skipped"] == 6

    m1 = next(m for m in admin.get(f"{API}/meetings").json() if m["date"] == DAY1)
    book = admin.get(f"{API}/attendance/meeting/{m1['id']}").json()
    rows = {x["name"]: x for x in book["rows"]}
    assert rows[a]["status"] == "present" and rows[b]["status"] == "present"
    assert rows[c]["status"] == "absent" and rows[c]["reason"] == "시험"  # 결석 사유도 보임
    assert "phone" not in str(book)  # 출석부에는 전화번호가 없음


def test_placeholder_cannot_login_and_is_hidden_from_notice_reads(admin):
    a, b, c, data = _data("명단로그인")
    import_attendance(data, _admin_id(admin))
    users = admin.get(f"{API}/admin/users").json()
    ph = next(u for u in users if u["name"] == a)
    assert ph["phone"] is None and ph["unclaimed"] is True and ph["status"] == "active"
    # 로그인 시도 불가 (전화번호 자체가 없음)
    assert new_client().post(f"{API}/auth/login", json={"phone": "01000000000", "password": "1234"}).status_code == 401
    # 공지 확인 현황에는 나오지 않음 (앱을 쓰는 사람만)
    n = admin.post(f"{API}/notices", json={"title": "명단확인공지", "content": "x"}).json()
    reads = admin.get(f"{API}/admin/notices/{n['id']}/reads").json()
    assert a not in [m["name"] for m in reads["members"]]
    # 권한을 올리거나 활성화할 수는 없고, 명단에서 빼는 것만 가능
    assert admin.patch(f"{API}/admin/users/{ph['id']}", json={"role": "manager"}).status_code == 400
    assert admin.patch(f"{API}/admin/users/{ph['id']}", json={"status": "disabled"}).status_code == 200


def test_signup_with_same_name_links_to_the_roster_and_keeps_history(admin):
    a, b, c, data = _data("명단연결")
    import_attendance(data, _admin_id(admin))
    phone = random_phone()
    r = new_client().post(f"{API}/auth/signup", json={"phone": phone, "password": "4321", "name": b})
    assert r.status_code == 201
    users = admin.get(f"{API}/admin/users").json()
    same = [u for u in users if u["name"] == b]
    assert len(same) == 1  # 새 계정이 따로 생기지 않음
    u = same[0]
    assert u["status"] == "pending" and u["linked_roster"] is True and u["unclaimed"] is False and u["phone"] == phone

    # 승인 전에는 로그인 불가, 승인하면 로그인되고 이전 출석 기록이 그대로 있음
    c2 = new_client()
    assert c2.post(f"{API}/auth/login", json={"phone": phone, "password": "4321"}).status_code == 403
    assert admin.patch(f"{API}/admin/users/{u['id']}", json={"status": "active"}).status_code == 200
    assert c2.post(f"{API}/auth/login", json={"phone": phone, "password": "4321"}).status_code == 200
    m1 = next(m for m in admin.get(f"{API}/meetings").json() if m["date"] == DAY1)
    me = next(x for x in admin.get(f"{API}/attendance/meeting/{m1['id']}").json()["rows"] if x["user_id"] == u["id"])
    assert me["status"] == "present"
    # 내 모임 목록에서도 내 출석 상태가 보임
    mine = c2.get(f"{API}/meetings").json()
    assert next(m for m in mine if m["id"] == m1["id"])["my_status"] == "present"


def test_signup_is_ordinary_when_name_is_ambiguous_or_unknown_and_phone_conflicts(admin, make_member):
    a, b, c, data = _data("명단동명")
    import_attendance(data, _admin_id(admin))
    from app.db import users as repo
    repo.create_placeholder(a)  # 같은 이름의 명단이 둘
    before = len([u for u in admin.get(f"{API}/admin/users").json() if u["name"] == a])
    assert new_client().post(f"{API}/auth/signup", json={"phone": random_phone(), "password": "1111", "name": a}).status_code == 201
    after = [u for u in admin.get(f"{API}/admin/users").json() if u["name"] == a]
    assert len(after) == before + 1  # 모호하면 연결하지 않고 새 가입으로 처리

    # 이미 쓰는 전화번호로는 명단에 연결할 수 없음
    taken = make_member()
    r = new_client().post(f"{API}/auth/signup", json={"phone": taken.phone, "password": "1111", "name": c})
    assert r.status_code == 409
    assert [u for u in admin.get(f"{API}/admin/users").json() if u["name"] == c][0]["unclaimed"] is True  # 명단은 그대로


def test_roster_and_summary_include_placeholders(admin):
    a, b, c, data = _data("명단요약")
    import_attendance(data, _admin_id(admin))
    s = admin.get(f"{API}/admin/attendance/summary").json()
    row = next(m for m in s["members"] if m["name"] == a)
    assert row["present"] == 2 and row["absent"] == 0
    row_c = next(m for m in s["members"] if m["name"] == c)
    assert row_c["absent"] >= 1
    book = admin.get(f"{API}/attendance/book").json()
    assert a in [r["name"] for r in book["rows"]]


def test_owner_is_hidden_from_book_summary_and_meeting_book(admin):
    a, b, c, data = _data("마스터숨김")
    import_attendance(data, _admin_id(admin))
    me = admin.get(f"{API}/auth/me").json()
    assert me["role"] == "owner"
    book = admin.get(f"{API}/attendance/book").json()
    assert me["name"] not in [r["name"] for r in book["rows"]] and a in [r["name"] for r in book["rows"]]
    summary = admin.get(f"{API}/admin/attendance/summary").json()
    assert all(m["user_id"] != me["id"] for m in summary["members"])
    mid = book["meetings"][-1]["id"]
    day = admin.get(f"{API}/attendance/meeting/{mid}").json()
    assert all(r["user_id"] != me["id"] for r in day["rows"])


def test_owner_cannot_be_changed_or_assigned_on_the_web_and_master_is_visible(admin, make_member):
    m = make_member()
    assert admin.patch(f"{API}/admin/users/{m.user_id}", json={"role": "owner"}).status_code == 422  # 웹에서 owner 지정 불가
    assert admin.patch(f"{API}/admin/users/{m.user_id}", json={"role": "admin"}).status_code == 200
    book = admin.get(f"{API}/attendance/book")
    # 마스터는 출석부에 보이고(명단에 포함), owner 만 빠진다
    me = admin.get(f"{API}/auth/me").json()
    if book.json()["meetings"]:
        names = [r["user_id"] for r in book.json()["rows"]]
        assert m.user_id in names and me["id"] not in names


def test_only_master_can_edit_attendance_of_past_meetings(admin, make_member):
    a, b, c, data = _data("지난모임")
    import_attendance(data, _admin_id(admin))
    past = next(m for m in admin.get(f"{API}/meetings?scope=past&limit=200").json() if m["date"] == DAY1)
    mgr = make_member()
    assert admin.patch(f"{API}/admin/users/{mgr.user_id}", json={"role": "manager"}).status_code == 200
    body = {"records": [{"user_id": mgr.user_id, "status": "present"}]}
    assert mgr.put(f"{API}/meetings/{past['id']}/attendance", json=body).status_code == 403
    assert admin.put(f"{API}/meetings/{past['id']}/attendance", json=body).status_code == 200
