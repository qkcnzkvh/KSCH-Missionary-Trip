"""추천·자주 묻는 질문 테스트 (Gemini 호출 없음)."""

from app.db import store
from app.services import popular_questions as pq
from tests.conftest import API, new_client


def _log(user_id, q):
    pq.record(user_id, q)


def test_suggestions_require_login():
    assert new_client().get(f"{API}/assistant/suggestions").status_code == 401


def test_popular_needs_two_distinct_askers_and_hides_pii(make_member):
    a, b = make_member(), make_member()
    q_ok, q_one, q_pii, q_long = "테스트전용질문 비자 필요해?", "테스트전용질문 혼자 물어봄", "테스트전용 01099991234 누구야", "테스트전용" + "가" * 80
    _log(a.user_id, q_ok); _log(a.user_id, q_ok)          # 같은 사람이 두 번 → 1명으로 계산
    _log(a.user_id, q_one)
    for q in (q_pii, q_long):
        _log(a.user_id, q); _log(b.user_id, q)
    assert q_ok not in pq.popular()                       # 아직 1명
    _log(b.user_id, q_ok.replace(" ", "  "))              # 공백이 달라도 같은 질문
    popular = pq.popular()
    assert q_ok in popular or q_ok.replace(" ", "  ") in popular
    assert q_one not in popular
    assert all(q_pii != p and q_long != p for p in popular)  # 번호·긴 문장은 공유하지 않음

    r = a.get(f"{API}/assistant/suggestions").json()
    assert r["fixed"][0].startswith("반갑습니다") and isinstance(r["popular"], list)
