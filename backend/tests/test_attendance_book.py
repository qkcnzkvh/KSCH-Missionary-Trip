"""출석부: 모든 로그인 사용자가 볼 수 있고, 사유가 보이며, 전화번호는 없습니다."""
from tests.conftest import API, TEST_NOTICE_PREFIX, new_client


def test_book_requires_login():
    assert new_client().get(f"{API}/attendance/book").status_code == 401


def test_book_shows_reasons_to_member_without_phone(admin, make_member):
    member = make_member()
    member.patch(f"{API}/users/me", json={"name": f"출석부{member.user_id}"})
    m = admin.post(f"{API}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 출석부", "date": "2000-04-02", "start_time": "10:00"}).json()
    assert admin.put(
        f"{API}/meetings/{m['id']}/attendance",
        json={"records": [{"user_id": member.user_id, "status": "absent", "note": "가족 행사"}]},
    ).status_code == 200

    r = member.get(f"{API}/attendance/book")  # 일반 팀원도 조회·사유 열람 가능
    assert r.status_code == 200
    book = r.json()
    assert "phone" not in r.text and member.phone not in r.text
    idx = next(i for i, x in enumerate(book["meetings"]) if x["id"] == m["id"])
    row = next(x for x in book["rows"] if x["name"] == f"출석부{member.user_id}")
    assert len(row["cells"]) == len(book["meetings"])
    assert row["cells"][idx] == {"status": "absent", "reason": "가족 행사"}
    dates = [x["date"] for x in book["meetings"]]
    assert dates == sorted(dates)  # 왼쪽이 오래된 모임


def test_meeting_book_single_date(admin, make_member):
    member = make_member()
    member.patch(f"{API}/users/me", json={"name": f"모임별{member.user_id}"})
    m1 = admin.post(f"{API}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 하루", "date": "2000-05-07", "start_time": "10:00"}).json()
    m2 = admin.post(f"{API}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 다른날", "date": "2000-05-14", "start_time": "10:00"}).json()
    admin.put(f"{API}/meetings/{m1['id']}/attendance", json={"records": [{"user_id": member.user_id, "status": "late", "note": "차량 정체"}]})
    admin.put(f"{API}/meetings/{m2['id']}/attendance", json={"records": [{"user_id": member.user_id, "status": "present"}]})

    r = member.get(f"{API}/attendance/meeting/{m1['id']}")  # 일반 팀원도 가능
    assert r.status_code == 200 and "phone" not in r.text and member.phone not in r.text
    body = r.json()
    assert body["meeting"]["id"] == m1["id"] and body["meeting"]["date"] == "2000-05-07"
    row = next(x for x in body["rows"] if x["name"] == f"모임별{member.user_id}")
    assert row == {"user_id": member.user_id, "name": row["name"], "status": "late", "reason": "차량 정체"}  # 그 날짜 기록만
    assert member.get(f"{API}/attendance/meeting/99999999").status_code == 404
    assert new_client().get(f"{API}/attendance/meeting/{m1['id']}").status_code == 401


def test_submitted_absence_counts_as_absent_and_navigation(admin, make_member):
    member = make_member()
    member.patch(f"{API}/users/me", json={"name": f"불참결석{member.user_id}"})
    from app.core.clock import today
    import datetime as dt
    d1, d2 = today() + dt.timedelta(days=60), today() + dt.timedelta(days=67)
    m1 = admin.post(f"{API}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 이동1", "date": d1.isoformat(), "start_time": "10:00"}).json()
    m2 = admin.post(f"{API}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 이동2", "date": d2.isoformat(), "start_time": "10:00"}).json()
    assert member.post(f"{API}/absences", json={"absence_date": d1.isoformat(), "reason": "출장"}).status_code == 201

    book = member.get(f"{API}/attendance/meeting/{m1['id']}").json()
    row = next(x for x in book["rows"] if x["name"] == f"불참결석{member.user_id}")
    assert row["status"] == "absent" and row["reason"] == "출장"  # 기록이 없어도 사유를 냈으면 결석
    other = member.get(f"{API}/attendance/meeting/{m2['id']}").json()
    assert next(x for x in other["rows"] if x["name"] == row["name"])["status"] is None  # 다른 날짜는 그대로

    # 출석 체크 기록이 있으면 그 기록이 우선
    admin.put(f"{API}/meetings/{m1['id']}/attendance", json={"records": [{"user_id": member.user_id, "status": "present"}]})
    row = next(x for x in member.get(f"{API}/attendance/meeting/{m1['id']}").json()["rows"] if x["name"] == row["name"])
    assert row["status"] == "present"

    # 날짜 이동: 이전/다음 모임
    assert book["next"]["id"] == m2["id"] and other["prev"]["id"] == m1["id"] and other["next"] is None


def test_unrecorded_in_checked_meeting_counts_as_absent_but_late_does_not(admin, make_member):
    """지난 모임에서 기록이 없는 팀원은 사유 없는 결석(체크 전 모임도 포함), 지각은 지각 그대로."""
    from tests.conftest import API as A
    late, silent = make_member(), make_member()
    late.patch(f"{A}/users/me", json={"name": f"지각자{late.user_id}"})
    silent.patch(f"{A}/users/me", json={"name": f"무기록{silent.user_id}"})
    checked = admin.post(f"{A}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 체크됨", "date": "2000-06-04", "start_time": "10:00"}).json()
    untouched = admin.post(f"{A}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 체크전", "date": "2000-06-11", "start_time": "10:00"}).json()
    admin.put(f"{A}/meetings/{checked['id']}/attendance", json={"records": [{"user_id": late.user_id, "status": "late"}]})

    rows = {x["name"]: x for x in silent.get(f"{A}/attendance/meeting/{checked['id']}").json()["rows"]}
    assert rows[f"지각자{late.user_id}"]["status"] == "late"  # 지각은 결석이 아님
    assert rows[f"무기록{silent.user_id}"]["status"] == "absent" and rows[f"무기록{silent.user_id}"]["reason"] is None
    rows2 = {x["name"]: x for x in silent.get(f"{A}/attendance/meeting/{untouched['id']}").json()["rows"]}
    assert rows2[f"무기록{silent.user_id}"]["status"] == "absent"  # 지난 모임은 아무도 체크하지 않았어도 미기록이 결석

    summary = {m["user_id"]: m for m in silent.get(f"{A}/attendance/summary").json()["members"]}
    assert summary[late.user_id]["late"] == 1
    assert summary[silent.user_id]["absent"] >= 1 and summary[silent.user_id]["late"] == 0
    days = silent.get(f"{A}/attendance/summary/{silent.user_id}/absences").json()
    assert any(d["title"].endswith("체크됨") and d["reason"] is None for d in days)


def test_summary_counts_today_only_after_attendance_saved(admin, make_member):
    """집계 대상 = 오늘 이전 모임 + 출석 체크를 저장한 오늘 모임. 체크 전의 오늘 모임은 빼고, 팀원마다 출석+지각+결석 = 모임 수."""
    from app.core.clock import today
    from app.routers import meetings as mt
    from tests.conftest import API as A

    m = make_member()
    s0 = m.get(f"{A}/attendance/summary").json()["total_meetings"]
    now_meeting = admin.post(
        f"{A}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 오늘", "date": today().isoformat(), "start_time": "23:00"}
    ).json()
    past = admin.post(f"{A}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 집계", "date": "2000-07-02", "start_time": "10:00"}).json()
    admin.put(f"{A}/meetings/{past['id']}/attendance", json={"records": [{"user_id": m.user_id, "status": "present"}]})

    mt.invalidate_summary()
    data = m.get(f"{A}/attendance/summary").json()
    assert data["total_meetings"] == s0 + 1  # 체크 전의 오늘 모임은 늘리지 않고, 지난 모임만 늘어남
    for row in data["members"]:
        assert row["present"] + row["late"] + row["absent"] == data["total_meetings"]

    # 오늘 모임의 출석 체크를 저장하면 바로 집계에 들어감 (기록 없는 팀원은 결석)
    admin.put(f"{A}/meetings/{now_meeting['id']}/attendance", json={"records": [{"user_id": m.user_id, "status": "present"}]})
    data = m.get(f"{A}/attendance/summary").json()
    assert data["total_meetings"] == s0 + 2
    mine = next(r for r in data["members"] if r["user_id"] == m.user_id)
    assert mine["present"] == 2
    for row in data["members"]:
        assert row["present"] + row["late"] + row["absent"] == data["total_meetings"]
