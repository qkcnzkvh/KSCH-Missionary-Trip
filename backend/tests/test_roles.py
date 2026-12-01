"""권한 3단계(일반 < 중간 관리자 < 마스터) 테스트. 중간 관리자는 회원 개인정보를 볼 수 없습니다."""
from tests.conftest import API, TEST_NOTICE_PREFIX


def _manager(admin, make_member):
    m = make_member()
    assert admin.patch(f"{API}/admin/users/{m.user_id}", json={"role": "manager"}).status_code == 200
    return m


def test_manager_can_operate_but_not_manage_members(admin, make_member):
    mgr = _manager(admin, make_member)
    # 운영 기능은 가능
    r = mgr.post(f"{API}/notices", json={"title": f"{TEST_NOTICE_PREFIX} 중간관리자", "content": "내용", "pinned": False})
    assert r.status_code == 201, r.text
    assert mgr.get(f"{API}/admin/absences").status_code == 200
    assert mgr.get(f"{API}/admin/attendance/summary").status_code == 200
    # 회원 관리(개인정보·권한·승인)는 마스터 전용
    assert mgr.get(f"{API}/admin/users").status_code == 403
    assert mgr.patch(f"{API}/admin/users/{mgr.user_id}", json={"role": "admin"}).status_code == 403
    assert mgr.patch(f"{API}/admin/users/1", json={"status": "disabled"}).status_code == 403


def test_manager_never_sees_phone_numbers(admin, make_member):
    mgr = _manager(admin, make_member)
    member = make_member()
    phones = {mgr.phone, member.phone}

    meeting = admin.post(f"{API}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} 역할", "date": "2000-03-05", "start_time": "10:00"}).json()
    notice = admin.post(f"{API}/notices", json={"title": f"{TEST_NOTICE_PREFIX} 공지", "content": "x", "pinned": False}).json()
    post = admin.get(f"{API}/education").json()

    urls = [
        f"{API}/meetings/{meeting['id']}/attendance",
        f"{API}/admin/attendance/summary",
        f"{API}/admin/notices/{notice['id']}/reads",
        f"{API}/admin/absences",
    ]
    if post:
        urls.append(f"{API}/admin/education/{post[0]['id']}/checks")
    for url in urls:
        as_manager = mgr.get(url)
        assert as_manager.status_code == 200, url
        assert not any(p in as_manager.text for p in phones), url  # 응답 어디에도 번호가 없음

    # 마스터는 번호를 볼 수 있음
    assert member.phone in admin.get(f"{API}/meetings/{meeting['id']}/attendance").text


def test_member_cannot_use_staff_api(make_member):
    m = make_member()
    assert m.post(f"{API}/notices", json={"title": "x", "content": "y", "pinned": False}).status_code == 403
    assert m.get(f"{API}/admin/absences").status_code == 403


def test_master_can_set_and_unset_manager_but_not_self(admin, make_member):
    m = make_member()
    r = admin.patch(f"{API}/admin/users/{m.user_id}", json={"role": "manager"})
    assert r.status_code == 200 and r.json()["role"] == "manager"
    assert admin.patch(f"{API}/admin/users/{m.user_id}", json={"role": "member"}).json()["role"] == "member"
    assert m.get(f"{API}/admin/absences").status_code == 403  # 강등 즉시 반영
    assert admin.patch(f"{API}/admin/users/{m.user_id}", json={"role": "superuser"}).status_code == 422
