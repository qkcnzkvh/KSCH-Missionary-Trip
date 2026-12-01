"""불참 사유 테스트: 제출 검증, 중복 방지, 본인 데이터만 접근, 관리자 확인, 취소 규칙."""
import datetime as dt

from app.core.clock import today
from tests.conftest import API, TEST_NOTICE_PREFIX, new_client


def _d(days: int) -> str:
    return (today() + dt.timedelta(days=days)).isoformat()


def _submit(client, days=3, reason="가족 행사로 참석이 어렵습니다."):
    return client.post(f"{API}/absences", json={"absence_date": _d(days), "reason": reason})


def test_requires_login():
    c = new_client()
    assert c.post(f"{API}/absences", json={"absence_date": _d(1), "reason": "x"}).status_code == 401
    assert c.get(f"{API}/absences/me").status_code == 401
    assert c.get(f"{API}/admin/absences").status_code == 401


def test_submit_and_list_mine(make_member):
    m = make_member()
    r = _submit(m, 3)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "submitted" and body["confirmed_at"] is None and body["meeting_id"] is None

    mine = m.get(f"{API}/absences/me").json()
    assert [a["id"] for a in mine] == [body["id"]]


def test_validation(make_member):
    m = make_member()
    assert _submit(m, 3, reason="  ").status_code == 422  # 사유 필수
    assert _submit(m, 3, reason="가" * 501).status_code == 422  # 500자 제한
    assert m.post(f"{API}/absences", json={"reason": "x"}).status_code == 422  # 날짜 필수
    assert m.post(f"{API}/absences", json={"absence_date": "내일", "reason": "x"}).status_code == 422
    assert _submit(m, -8).status_code == 400  # 일주일 넘게 지난 날짜
    assert _submit(m, 366).status_code == 400  # 1년 넘게 먼 날짜
    assert _submit(m, -7).status_code == 201  # 경계: 일주일 전까지는 허용


def test_duplicate_date_rejected_but_other_users_allowed(make_member):
    a, b = make_member(), make_member()
    assert _submit(a, 4).status_code == 201
    r = _submit(a, 4, reason="다시 제출")
    assert r.status_code == 409 and "이미" in r.json()["detail"]
    assert _submit(a, 5).status_code == 201  # 다른 날짜는 가능
    assert _submit(b, 4).status_code == 201  # 다른 사람은 같은 날짜 가능


def test_links_meeting_on_same_date(admin, make_member):
    r = admin.post(f"{API}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 불참연결", "date": _d(10), "start_time": "14:00"})
    meeting = r.json()
    m = make_member()
    body = _submit(m, 10).json()
    assert body["meeting_id"] == meeting["id"] and body["meeting_title"].endswith("불참연결")

    # 모임을 삭제해도 불참 내역은 남고, 연결만 해제됨
    admin.delete(f"{API}/meetings/{meeting['id']}")
    after = m.get(f"{API}/absences/me").json()[0]
    assert after["meeting_id"] is None and after["reason"]


def test_only_own_data_visible_and_cancellable(make_member):
    a, b = make_member(), make_member()
    absence = _submit(a, 6).json()
    assert b.get(f"{API}/absences/me").json() == []  # 남의 내역은 보이지 않음
    assert b.delete(f"{API}/absences/{absence['id']}").status_code == 404  # 남의 것은 취소 불가
    assert len(a.get(f"{API}/absences/me").json()) == 1


def test_member_cannot_use_admin_api(make_member):
    m = make_member()
    absence = _submit(m, 7).json()
    assert m.get(f"{API}/admin/absences").status_code == 403
    assert m.get(f"{API}/admin/absences/pending-count").status_code == 403
    assert m.patch(f"{API}/admin/absences/{absence['id']}/confirm").status_code == 403
    assert m.get(f"{API}/absences/me").json()[0]["status"] == "submitted"  # 스스로 확인 처리 불가


def test_admin_sees_all_and_confirms(admin, make_member):
    m = make_member("불참자")
    absence = _submit(m, 8).json()

    before = admin.get(f"{API}/admin/absences/pending-count").json()["count"]
    rows = admin.get(f"{API}/admin/absences?status_filter=submitted").json()
    row = next(x for x in rows if x["id"] == absence["id"])
    assert row["user_name"] == "불참자" and row["user_phone"] == m.phone and row["reason"] == absence["reason"]
    assert before >= 1

    r = admin.patch(f"{API}/admin/absences/{absence['id']}/confirm")
    assert r.status_code == 200 and r.json()["status"] == "confirmed" and r.json()["confirmed_at"]
    # 여러 번 눌러도 안전
    assert admin.patch(f"{API}/admin/absences/{absence['id']}/confirm").status_code == 200

    assert admin.get(f"{API}/admin/absences/pending-count").json()["count"] == before - 1
    assert absence["id"] not in [x["id"] for x in admin.get(f"{API}/admin/absences?status_filter=submitted").json()]
    assert absence["id"] in [x["id"] for x in admin.get(f"{API}/admin/absences?status_filter=confirmed").json()]
    assert admin.patch(f"{API}/admin/absences/99999999/confirm").status_code == 404
    assert admin.get(f"{API}/admin/absences?status_filter=bogus").status_code == 422

    # 팀원 화면에도 확인됨으로 보임
    assert m.get(f"{API}/absences/me").json()[0]["status"] == "confirmed"


def test_cancel_rules(admin, make_member):
    m = make_member()
    first, second = _submit(m, 11).json(), _submit(m, 12).json()
    assert m.delete(f"{API}/absences/{first['id']}").status_code == 204  # 확인 전에는 취소 가능
    assert m.delete(f"{API}/absences/{first['id']}").status_code == 404

    admin.patch(f"{API}/admin/absences/{second['id']}/confirm")
    r = m.delete(f"{API}/absences/{second['id']}")
    assert r.status_code == 409  # 확인된 뒤에는 취소 불가
    assert len(m.get(f"{API}/absences/me").json()) == 1

    # 취소한 날짜는 다시 제출할 수 있음
    assert _submit(m, 11).status_code == 201


def test_ordering_by_date_then_pending_first(admin, make_member):
    m1, m2 = make_member(), make_member()
    late, early = _submit(m1, 20).json(), _submit(m1, 15).json()
    admin.patch(f"{API}/admin/absences/{early['id']}/confirm")  # 빠른 날짜는 확인 완료
    ids = [x["id"] for x in admin.get(f"{API}/admin/absences").json()]
    assert ids.index(early["id"]) < ids.index(late["id"])  # 날짜가 우선

    # 같은 날짜 안에서는 미확인이 위
    done, waiting = _submit(m1, 25).json(), _submit(m2, 25).json()
    admin.patch(f"{API}/admin/absences/{done['id']}/confirm")
    ids = [x["id"] for x in admin.get(f"{API}/admin/absences?date={_d(25)}").json()]
    assert ids.index(waiting["id"]) < ids.index(done["id"])


def test_admin_filter_and_confirm_by_date(admin, make_member):
    a, b = make_member(), make_member()
    assert _submit(a, 40).status_code == 201
    assert _submit(b, 40).status_code == 201
    assert _submit(a, 41).status_code == 201

    on_day = admin.get(f"{API}/admin/absences?date={_d(40)}").json()
    assert {x["user_id"] for x in on_day} >= {a.user_id, b.user_id} and all(x["absence_date"] == _d(40) for x in on_day)
    all_items = admin.get(f"{API}/admin/absences").json()
    dates = [x["absence_date"] for x in all_items]
    assert dates == sorted(dates)  # 날짜순

    r = admin.post(f"{API}/admin/absences/confirm-date", json={"date": _d(40)})
    assert r.status_code == 200 and r.json()["confirmed"] >= 2
    assert all(x["status"] == "confirmed" for x in admin.get(f"{API}/admin/absences?date={_d(40)}").json())
    assert any(x["status"] == "submitted" for x in admin.get(f"{API}/admin/absences?date={_d(41)}").json())  # 다른 날짜는 그대로
    assert admin.post(f"{API}/admin/absences/confirm-date", json={"date": _d(40)}).json()["confirmed"] == 0  # 다시 호출해도 안전
    assert a.post(f"{API}/admin/absences/confirm-date", json={"date": _d(41)}).status_code == 403  # 팀원은 불가
