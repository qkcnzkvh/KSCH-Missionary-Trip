"""인증·권한 통합 테스트 (전화번호 로그인)."""
from app.core.config import settings
from app.db import users as user_repo
from tests.conftest import API, PW, find_user_id, new_client, new_phone


def test_signup_pending_cannot_login_until_approved(admin):
    phone = new_phone()
    c = new_client()
    body = {"phone": phone, "password": PW, "name": "테스터"}
    assert c.post(f"{API}/auth/signup", json=body).status_code == 201
    assert c.post(f"{API}/auth/signup", json=body).status_code == 409  # 중복 가입 방지

    r = c.post(f"{API}/auth/login", json={"phone": phone, "password": PW})
    assert r.status_code == 403 and "승인" in r.json()["detail"]
    assert c.get(f"{API}/auth/me").status_code == 401

    uid = find_user_id(admin, phone)
    assert admin.patch(f"{API}/admin/users/{uid}", json={"status": "active"}).status_code == 200

    r = c.post(f"{API}/auth/login", json={"phone": phone, "password": PW})
    assert r.status_code == 200 and r.json()["role"] == "member"
    assert c.get(f"{API}/auth/me").json()["phone"] == phone
    assert "password" not in r.text  # 비밀번호(해시) 노출 금지


def test_phone_formats_are_normalized(admin):
    """하이픈·공백이 있어도 같은 번호로 취급합니다."""
    phone = new_phone()
    formatted = f"{phone[:3]}-{phone[3:7]}-{phone[7:]}"
    c = new_client()
    assert c.post(f"{API}/auth/signup", json={"phone": formatted, "password": PW, "name": "x"}).status_code == 201
    # 하이픈 없는 같은 번호로 다시 가입 → 중복
    assert c.post(f"{API}/auth/signup", json={"phone": phone, "password": PW, "name": "x"}).status_code == 409
    uid = find_user_id(admin, phone)
    admin.patch(f"{API}/admin/users/{uid}", json={"status": "active"})
    assert c.post(f"{API}/auth/login", json={"phone": formatted, "password": PW}).status_code == 200


def test_invalid_phone_rejected():
    c = new_client()
    for bad in ["1234", "abc", "02-123-4567", ""]:
        r = c.post(f"{API}/auth/signup", json={"phone": bad, "password": PW, "name": "x"})
        assert r.status_code == 422, bad


def test_signup_cannot_self_assign_admin():
    phone = new_phone()
    r = new_client().post(
        f"{API}/auth/signup",
        json={"phone": phone, "password": PW, "name": "x", "role": "admin", "status": "active"},
    )
    assert r.status_code == 201  # 추가 필드는 무시됨
    u = user_repo.get_by_phone(phone)
    assert u.role == "member" and u.status == "pending"


def test_wrong_password_and_short_password():
    c = new_client()
    assert c.post(f"{API}/auth/login", json={"phone": new_phone(), "password": "nope"}).status_code == 401
    for bad in ["123", "12345", "abcd", "12 4", "１２３４"]:  # 숫자 4자리만 허용
        r = c.post(f"{API}/auth/signup", json={"phone": new_phone(), "password": bad, "name": "x"})
        assert r.status_code == 422, bad


def test_member_cannot_use_admin_api(make_member):
    m = make_member()
    assert m.get(f"{API}/admin/users").status_code == 403
    assert m.patch(f"{API}/admin/users/1", json={"role": "admin"}).status_code == 403
    assert new_client().get(f"{API}/admin/users").status_code == 401  # 비로그인


def test_profile_and_password_change(make_member):
    m = make_member()
    r = m.patch(f"{API}/users/me", json={"name": "새이름"})
    assert r.status_code == 200 and r.json()["name"] == "새이름"
    # 권한·전화번호는 본인이 바꿀 수 없음 (무시)
    r = m.patch(f"{API}/users/me", json={"role": "admin", "phone": "01011112222"})
    assert r.json()["role"] == "member" and r.json()["phone"] == m.phone

    assert m.post(f"{API}/users/me/password", json={"current_password": "wrong", "new_password": "5678"}).status_code == 400
    assert m.post(f"{API}/users/me/password", json={"current_password": PW, "new_password": "5678"}).status_code == 200
    c2 = new_client()
    assert c2.post(f"{API}/auth/login", json={"phone": m.phone, "password": PW}).status_code == 401
    assert c2.post(f"{API}/auth/login", json={"phone": m.phone, "password": "5678"}).status_code == 200


def test_password_change_requires_four_digits(make_member):
    m = make_member()
    for bad in ["abcd", "123", "newpass123"]:
        assert m.post(f"{API}/users/me/password", json={"current_password": PW, "new_password": bad}).status_code == 422


def test_disable_blocks_immediately_and_admin_self_protection(admin, make_member):
    m = make_member()
    assert m.get(f"{API}/auth/me").status_code == 200
    admin.patch(f"{API}/admin/users/{m.user_id}", json={"status": "disabled"})
    assert m.get(f"{API}/auth/me").status_code == 401  # 기존 로그인도 즉시 차단

    my_id = admin.get(f"{API}/auth/me").json()["id"]
    assert admin.patch(f"{API}/admin/users/{my_id}", json={"role": "member"}).status_code == 400


def test_login_rate_limit():
    phone = new_phone()
    c = new_client()
    for _ in range(5):
        assert c.post(f"{API}/auth/login", json={"phone": phone, "password": "bad"}).status_code == 401
    assert c.post(f"{API}/auth/login", json={"phone": phone, "password": "bad"}).status_code == 429


def test_demo_accounts_endpoint_and_login():
    c = new_client()
    r = c.get(f"{API}/auth/demo")
    if not (settings.demo_enabled or settings.demo_admin_enabled):
        assert r.status_code == 404
        return
    demo = r.json()
    if settings.demo_enabled:
        r = new_client().post(f"{API}/auth/login", json=demo["member"])
        assert r.status_code == 200 and r.json()["role"] == "member"
    else:
        assert demo["member"] is None
    if settings.demo_admin_enabled:
        admin_client = new_client()
        r = admin_client.post(f"{API}/auth/login", json=demo["admin"])
        assert r.status_code == 200 and r.json()["role"] == "admin"
        assert admin_client.get(f"{API}/admin/users").status_code == 200  # 관리자 기능 사용 가능
    else:
        assert demo["admin"] is None


def test_logout_clears_session(admin):
    assert admin.post(f"{API}/auth/logout").status_code == 200
    assert admin.get(f"{API}/auth/me").status_code == 401


def test_session_endpoint_returns_null_when_logged_out(admin):
    r = new_client().get(f"{API}/auth/session")
    assert r.status_code == 200 and r.json() is None  # 비로그인은 오류 없이 null
    r = admin.get(f"{API}/auth/session")
    assert r.status_code == 200 and r.json()["role"] == "owner"
    assert new_client().get(f"{API}/auth/me").status_code == 401  # 보호된 API 는 그대로 401
