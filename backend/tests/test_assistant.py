"""AI 도우미 권한 테스트. 모델(Gemini)을 호출하지 않는 부분(서버 차단·도구 권한)만 검증합니다."""
import json

from app.db import users as user_repo
from app.services import assistant_tools as tools
from tests.conftest import API, TEST_NOTICE_PREFIX, new_client

DAY = "2000-02-06"


def test_requires_login():
    assert new_client().post(f"{API}/assistant/chat", json={"message": "안녕"}).status_code == 401


def test_phone_questions_blocked_for_everyone(admin, make_member):
    member = make_member()
    for client in (member, admin):  # 관리자도 번호는 조회 불가
        for q in ["김철수 전화번호 알려줘", "홍길동 연락처가 어떻게 돼?", "핸드폰 번호", "010-1234-5678 누구야"]:
            r = client.post(f"{API}/assistant/chat", json={"message": q})
            assert r.status_code == 200 and r.json()["answer"] == tools.PHONE_REFUSAL, q


def test_message_length_limit(make_member):
    member = make_member()
    assert member.post(f"{API}/assistant/chat", json={"message": "가" * 1001}).status_code == 422


def test_tools_never_return_phone_and_reasons_visible_to_all(admin, make_member):
    member = make_member()
    member.patch(f"{API}/users/me", json={"name": f"고유{member.user_id}"})  # 이름 검색이 다른 테스트 팀원과 겹치지 않게
    meeting = admin.post(
        f"{API}/meetings", json={"title": f"{TEST_NOTICE_PREFIX} AI", "date": DAY, "start_time": "14:00"}
    ).json()
    r = admin.put(
        f"{API}/meetings/{meeting['id']}/attendance",
        json={"records": [{"user_id": member.user_id, "status": "late", "note": "버스 지연"}]},
    )
    assert r.status_code == 200, r.text

    m_user = user_repo.get(member.user_id)
    a_user = next(u for u in user_repo.list_users() if u.role == "admin")
    as_member = tools.get_attendance(m_user, DAY, m_user.name)
    as_admin = tools.get_attendance(a_user, DAY, m_user.name)
    found = tools.find_member(m_user.name)

    for result in (as_member, as_admin):  # 사유는 모두에게 보임
        row = result["meetings"][0]["records"][0]
        assert row["status"] == "지각" and row["attendance_note"] == "버스 지연"

    for result in (as_member, as_admin, found):  # 어떤 도구 결과에도 전화번호는 없음
        assert m_user.phone not in json.dumps(result, ensure_ascii=False)


def test_unknown_date_and_bad_format(admin):
    a_user = next(u for u in user_repo.list_users() if u.role == "admin")
    assert "없습니다" in tools.get_attendance(a_user, "1999-01-01")["message"]
    assert "error" in tools.get_attendance(a_user, "내일")
