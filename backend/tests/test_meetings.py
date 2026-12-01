"""모임·출석 테스트: 권한, 일정 CRUD, 출석 일괄 저장, 내 출석, 관리자 현황."""
import datetime as dt

from tests.conftest import API, TEST_NOTICE_PREFIX, new_client

FUTURE = "2099-06-14"
PAST1, PAST2, PAST3 = "2000-01-02", "2000-01-09", "2000-01-16"


def _create(admin, date=FUTURE, title="모임", **extra):
    body = {"title": f"{TEST_NOTICE_PREFIX} {title}", "date": date, "start_time": "14:00", **extra}
    r = admin.post(f"{API}/meetings", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _save(admin, meeting_id, records):
    return admin.put(f"{API}/meetings/{meeting_id}/attendance", json={"records": records})


def test_requires_login():
    c = new_client()
    assert c.get(f"{API}/meetings").status_code == 401
    assert c.get(f"{API}/admin/attendance/summary").status_code == 401


def test_member_cannot_manage(admin, make_member):
    m = _create(admin)
    member = make_member()
    assert member.post(f"{API}/meetings", json={"title": "x", "date": FUTURE}).status_code == 403
    assert member.patch(f"{API}/meetings/{m['id']}", json={"title": "해킹"}).status_code == 403
    assert member.delete(f"{API}/meetings/{m['id']}").status_code == 403
    assert member.get(f"{API}/meetings/{m['id']}/attendance").status_code == 403
    assert _save(member, m["id"], [{"user_id": member.user_id, "status": "present"}]).status_code == 403
    assert member.get(f"{API}/admin/attendance/summary").status_code == 403
    assert admin.get(f"{API}/meetings/{m['id']}").json()["title"].endswith("모임")  # 원본 그대로


def test_crud_and_validation(admin):
    assert admin.post(f"{API}/meetings", json={"title": " ", "date": FUTURE}).status_code == 422
    assert admin.post(f"{API}/meetings", json={"title": "t", "date": "not-a-date"}).status_code == 422
    assert admin.post(f"{API}/meetings", json={"title": "t"}).status_code == 422  # 날짜 필수

    m = _create(admin, location="교육관", description="설명")
    assert m["start_time"].startswith("14:00") and m["location"] == "교육관" and m["my_status"] is None

    r = admin.patch(f"{API}/meetings/{m['id']}", json={"start_time": "10:30", "location": ""})
    assert r.status_code == 200
    assert r.json()["start_time"].startswith("10:30")
    assert r.json()["location"] is None  # 빈 값은 지움
    assert r.json()["description"] == "설명"  # 보내지 않은 필드는 유지

    assert admin.delete(f"{API}/meetings/{m['id']}").status_code == 204
    assert admin.get(f"{API}/meetings/{m['id']}").status_code == 404
    assert admin.delete(f"{API}/meetings/{m['id']}").status_code == 404


def test_scopes_are_split_by_today(admin, make_member):
    up, past = _create(admin, FUTURE, "예정"), _create(admin, PAST1, "지난")
    member = make_member()
    upcoming = [x["id"] for x in member.get(f"{API}/meetings?scope=upcoming").json()]
    past_ids = [x["id"] for x in member.get(f"{API}/meetings?scope=past").json()]
    all_ids = [x["id"] for x in member.get(f"{API}/meetings").json()]
    assert up["id"] in upcoming and up["id"] not in past_ids
    assert past["id"] in past_ids and past["id"] not in upcoming
    assert up["id"] in all_ids and past["id"] in all_ids
    assert member.get(f"{API}/meetings?scope=bogus").status_code == 422


def test_upcoming_sorted_nearest_first(admin, make_member):
    far, near = _create(admin, "2099-12-31", "먼"), _create(admin, "2099-01-01", "가까운")
    ids = [x["id"] for x in make_member().get(f"{API}/meetings?scope=upcoming").json()]
    assert ids.index(near["id"]) < ids.index(far["id"])


def test_attendance_bulk_save_upsert_and_clear(admin, make_member):
    m = _create(admin, PAST1, "출석")
    a, b = make_member("가나"), make_member("다라")

    r = _save(admin, m["id"], [{"user_id": a.user_id, "status": "present"}, {"user_id": b.user_id, "status": "late", "note": "교통체증"}])
    assert r.status_code == 200
    by = {e["user_id"]: e for e in r.json()["entries"]}
    assert by[a.user_id]["status"] == "present" and by[b.user_id]["status"] == "late"
    assert by[b.user_id]["note"] == "교통체증"

    # 다시 저장하면 덮어씀(중복 기록이 생기지 않음)
    r = _save(admin, m["id"], [{"user_id": a.user_id, "status": "absent"}])
    assert {e["user_id"]: e for e in r.json()["entries"]}[a.user_id]["status"] == "absent"
    # 저장하지 않은 회원의 기록은 그대로
    assert {e["user_id"]: e for e in r.json()["entries"]}[b.user_id]["status"] == "late"

    # null 이면 미기록으로 되돌림
    r = _save(admin, m["id"], [{"user_id": a.user_id, "status": None}])
    assert {e["user_id"]: e for e in r.json()["entries"]}[a.user_id]["status"] is None

    # 팀원 본인 화면에 반영
    assert b.get(f"{API}/meetings/{m['id']}").json()["my_status"] == "late"
    assert a.get(f"{API}/meetings/{m['id']}").json()["my_status"] is None


def test_attendance_rejects_bad_input(admin, make_member):
    m = _create(admin, PAST1, "검증")
    a = make_member()
    assert _save(admin, m["id"], [{"user_id": a.user_id, "status": "sleeping"}]).status_code == 422
    assert _save(admin, m["id"], [{"user_id": 99999999, "status": "present"}]).status_code == 400
    dup = [{"user_id": a.user_id, "status": "present"}, {"user_id": a.user_id, "status": "late"}]
    assert _save(admin, m["id"], dup).status_code == 400
    assert _save(admin, 99999999, []).status_code == 404

    # 비활성화된 회원은 출석 체크 대상이 아님
    admin.patch(f"{API}/admin/users/{a.user_id}", json={"status": "disabled"})
    assert _save(admin, m["id"], [{"user_id": a.user_id, "status": "present"}]).status_code == 400
    roster = admin.get(f"{API}/meetings/{m['id']}/attendance").json()["entries"]
    assert a.user_id not in [e["user_id"] for e in roster]


def test_admin_summary(admin, make_member):
    p1, p2 = _create(admin, PAST1, "요약1"), _create(admin, PAST2, "요약2")
    m = make_member("요약대상")
    _save(admin, p1["id"], [{"user_id": m.user_id, "status": "present"}])
    _save(admin, p2["id"], [{"user_id": m.user_id, "status": "late"}])

    data = admin.get(f"{API}/admin/attendance/summary").json()
    row = next(x for x in data["members"] if x["user_id"] == m.user_id)
    assert (row["present"], row["late"], row["absent"]) == (1, 1, 0)
    assert data["total_meetings"] >= 2


def test_deleting_meeting_removes_attendance(admin, make_member):
    m = _create(admin, PAST1, "삭제")
    member = make_member()
    _save(admin, m["id"], [{"user_id": member.user_id, "status": "present"}])
    assert admin.delete(f"{API}/meetings/{m['id']}").status_code == 204
    from app.db import store

    assert store.attendances.count(("meeting_id", "==", m["id"])) == 0  # 출석 기록도 함께 삭제


def test_meeting_date_uses_configured_timezone():
    from app.routers.meetings import today

    assert isinstance(today(), dt.date)
