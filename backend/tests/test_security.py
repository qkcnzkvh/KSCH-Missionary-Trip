import datetime as dt

from app.core import ratelimit
from app.core.config import Settings
from tests.conftest import API, PW, new_client, new_phone


def _past_meeting(admin):
    day = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    r = admin.post(f"{API}/meetings", json={"title": "보안시험 지난 모임", "date": day, "start_time": "11:00"})
    assert r.status_code == 201, r.text
    return r.json()


def _manager(admin, make_member):
    mgr = make_member()
    assert admin.patch(f"{API}/admin/users/{mgr.user_id}", json={"role": "manager"}).status_code == 200
    return mgr


def test_manager_cannot_move_or_delete_past_meetings(admin, make_member):
    m = _past_meeting(admin)
    mgr = _manager(admin, make_member)
    future = (dt.date.today() + dt.timedelta(days=7)).isoformat()
    assert mgr.patch(f"{API}/meetings/{m['id']}", json={"date": future}).status_code == 403
    assert mgr.delete(f"{API}/meetings/{m['id']}").status_code == 403
    assert mgr.patch(f"{API}/meetings/{m['id']}", json={"title": "제목만 수정"}).status_code == 200  # 제목 수정은 허용
    assert admin.patch(f"{API}/meetings/{m['id']}", json={"date": future}).status_code == 200  # 마스터는 가능
    assert admin.delete(f"{API}/meetings/{m['id']}").status_code == 204


def test_any_member_can_see_attendance_summary_without_phones(admin, make_member):
    m = make_member()
    r = m.get(f"{API}/attendance/summary")
    assert r.status_code == 200
    assert all(x["phone"] is None for x in r.json()["members"])
    assert admin.get(f"{API}/admin/attendance/summary").status_code == 200  # 예전 주소도 동작
    assert new_client().get(f"{API}/attendance/summary").status_code == 401


def test_password_change_signs_out_other_sessions(make_member):
    a = make_member()
    other = new_client()
    assert other.post(f"{API}/auth/login", json={"phone": a.phone, "password": PW}).status_code == 200
    assert other.get(f"{API}/auth/me").status_code == 200
    assert a.post(f"{API}/users/me/password", json={"current_password": PW, "new_password": "5678"}).status_code == 200
    assert other.get(f"{API}/auth/me").status_code == 401  # 다른 기기는 로그아웃됨
    assert a.get(f"{API}/auth/me").status_code == 200  # 비밀번호를 바꾼 기기는 유지


def test_login_limiter_escalates_and_frees_memory(monkeypatch):
    key = new_phone()
    for _ in range(5):
        ratelimit.record_failure(key)
    assert ratelimit.is_locked(key)
    ratelimit.reset(key)
    assert not ratelimit.is_locked(key)

    # 오래 두고 15번 틀리면 5분이 지나도 1시간은 잠김
    t = [1000.0]
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: t[0])
    for _ in range(15):
        t[0] += 400  # 5분 창을 벗어나게 간격을 둠
        ratelimit.record_failure(key)
    t[0] += 400
    assert ratelimit.is_locked(key)
    t[0] += ratelimit.LONG_LOCK_SECONDS
    assert not ratelimit.is_locked(key)

    # 기록이 모두 만료되면 키가 지워짐
    t[0] += ratelimit.LONG_WINDOW_SECONDS + 1
    assert not ratelimit.is_locked(key)
    assert key not in ratelimit._failures


def test_public_default_jwt_secret_is_replaced_in_production():
    s = Settings(cookie_secure=True, jwt_secret="change-me")
    assert s.jwt_secret != "change-me" and len(s.jwt_secret) >= 32
    assert Settings(cookie_secure=True, jwt_secret="x" * 40).jwt_secret == "x" * 40
    assert Settings(cookie_secure=False, jwt_secret="change-me").jwt_secret == "change-me"  # 개발 환경은 그대로


def test_member_absence_dates_listed_for_summary_modal(admin, make_member):
    m = _past_meeting(admin)
    target = make_member("결석목록")
    other = make_member()
    body = {"records": [{"user_id": target.user_id, "status": "absent", "note": "가족 행사"}]}
    assert admin.put(f"{API}/meetings/{m['id']}/attendance", json=body).status_code == 200
    rows = other.get(f"{API}/attendance/summary/{target.user_id}/absences").json()  # 다른 팀원도 볼 수 있음
    hit = [r for r in rows if r["date"] == m["date"]]
    assert hit and hit[0]["reason"] == "가족 행사" and hit[0]["title"] == m["title"]
    # 출석으로 바꾸면 목록에서 빠짐
    body = {"records": [{"user_id": target.user_id, "status": "present"}]}
    assert admin.put(f"{API}/meetings/{m['id']}/attendance", json=body).status_code == 200
    assert not [r for r in other.get(f"{API}/attendance/summary/{target.user_id}/absences").json() if r["date"] == m["date"]]
    assert other.get(f"{API}/attendance/summary/999999999/absences").status_code == 404
    assert new_client().get(f"{API}/attendance/summary/{target.user_id}/absences").status_code == 401
