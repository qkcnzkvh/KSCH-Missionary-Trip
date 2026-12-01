"""사역 테스트: 조회는 로그인한 모두, 등록·수정·삭제는 중간 관리자 이상, 입력 검증."""
from tests.conftest import API, new_client


def _make(admin, title="테스트사역", summary="짧은 소개", description="자세한 설명"):
    r = admin.post(f"{API}/ministries", json={"title": title, "summary": summary, "description": description})
    assert r.status_code == 201, r.text
    return r.json()


def test_requires_login():
    c = new_client()
    assert c.get(f"{API}/ministries").status_code == 401
    assert c.get(f"{API}/ministries/1").status_code == 401
    assert c.post(f"{API}/ministries", json={"title": "x", "summary": "y"}).status_code == 401


def test_member_can_read_but_not_write(admin, make_member):
    m = make_member()
    item = _make(admin, "읽기전용사역")
    assert item["title"] == "읽기전용사역"
    assert item["id"] in [x["id"] for x in m.get(f"{API}/ministries").json()]
    detail = m.get(f"{API}/ministries/{item['id']}").json()
    assert detail["description"] == "자세한 설명" and detail["summary"] == "짧은 소개"
    assert m.post(f"{API}/ministries", json={"title": "해킹", "summary": "x"}).status_code == 403
    assert m.patch(f"{API}/ministries/{item['id']}", json={"title": "해킹"}).status_code == 403
    assert m.delete(f"{API}/ministries/{item['id']}").status_code == 403
    assert admin.get(f"{API}/ministries/{item['id']}").json()["title"] == "읽기전용사역"  # 그대로


def test_list_is_in_registration_order_and_card_has_no_description(admin, make_member):
    a, b = _make(admin, "순서A"), _make(admin, "순서B")
    items = make_member().get(f"{API}/ministries").json()
    ids = [x["id"] for x in items]
    assert ids.index(a["id"]) < ids.index(b["id"])
    assert set(items[0].keys()) == {"id", "title", "summary"}  # 카드에는 상세 설명을 보내지 않음


def test_validation_and_update_and_delete(admin):
    for bad in [{"title": " ", "summary": "x"}, {"title": "x", "summary": " "}, {"title": "가" * 101, "summary": "x"},
                {"title": "x", "summary": "가" * 201}, {"title": "x", "summary": "y", "description": "가" * 10001}, {"summary": "y"}]:
        assert admin.post(f"{API}/ministries", json=bad).status_code == 422, bad

    item = _make(admin, "수정전")
    r = admin.patch(f"{API}/ministries/{item['id']}", json={"title": "수정후", "description": ""})
    assert r.status_code == 200 and r.json()["title"] == "수정후" and r.json()["description"] is None
    assert r.json()["summary"] == "짧은 소개"  # 보내지 않은 항목은 그대로
    assert admin.patch(f"{API}/ministries/{item['id']}", json={"title": None}).json()["title"] == "수정후"  # 필수 항목은 지울 수 없음
    assert admin.patch(f"{API}/ministries/99999999", json={"title": "x"}).status_code == 404

    assert admin.delete(f"{API}/ministries/{item['id']}").status_code == 204
    assert admin.get(f"{API}/ministries/{item['id']}").status_code == 404
    assert admin.delete(f"{API}/ministries/{item['id']}").status_code == 404
