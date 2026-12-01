"""공지사항 테스트: 조회/작성 권한, 확인 여부, 고정 정렬, 확인 현황."""
from tests.conftest import API, TEST_NOTICE_PREFIX, new_client


def _create(admin, title="공지", content="내용", pinned=False):
    r = admin.post(f"{API}/notices", json={"title": f"{TEST_NOTICE_PREFIX} {title}", "content": content, "is_pinned": pinned})
    assert r.status_code == 201, r.text
    return r.json()


def test_requires_login():
    c = new_client()
    assert c.get(f"{API}/notices").status_code == 401
    assert c.get(f"{API}/notices/unread-count").status_code == 401
    assert c.post(f"{API}/notices/1/read").status_code == 401


def test_member_cannot_write(admin, make_member):
    n = _create(admin)
    m = make_member()
    body = {"title": "x", "content": "y"}
    assert m.post(f"{API}/notices", json=body).status_code == 403
    assert m.patch(f"{API}/notices/{n['id']}", json={"title": "해킹"}).status_code == 403
    assert m.delete(f"{API}/notices/{n['id']}").status_code == 403
    assert m.get(f"{API}/admin/notices/{n['id']}/reads").status_code == 403
    # 원본은 그대로
    assert admin.get(f"{API}/notices/{n['id']}").json()["title"].endswith("공지")


def test_admin_crud_and_validation(admin):
    assert admin.post(f"{API}/notices", json={"title": "  ", "content": "x"}).status_code == 422
    assert admin.post(f"{API}/notices", json={"title": "t", "content": ""}).status_code == 422
    assert admin.post(f"{API}/notices", json={"title": "t" * 201, "content": "x"}).status_code == 422

    n = _create(admin, "수정전", "본문")
    assert n["author_name"] == "관리자" and n["is_pinned"] is False

    r = admin.patch(f"{API}/notices/{n['id']}", json={"title": f"{TEST_NOTICE_PREFIX} 수정후", "is_pinned": True})
    assert r.status_code == 200
    assert r.json()["title"].endswith("수정후") and r.json()["is_pinned"] is True
    assert r.json()["content"] == "본문"  # 보내지 않은 필드는 유지

    assert admin.delete(f"{API}/notices/{n['id']}").status_code == 204
    assert admin.get(f"{API}/notices/{n['id']}").status_code == 404
    assert admin.delete(f"{API}/notices/{n['id']}").status_code == 404


def test_read_tracking_and_unread_count(admin, make_member):
    n = _create(admin, "읽음확인")
    m = make_member()

    before = m.get(f"{API}/notices/unread-count").json()["count"]
    assert before >= 1
    item = next(x for x in m.get(f"{API}/notices").json() if x["id"] == n["id"])
    assert item["is_read"] is False

    # 상세 조회만으로는 읽음 처리되지 않고, read API 호출 시 처리 (여러 번 호출해도 안전)
    assert m.get(f"{API}/notices/{n['id']}").json()["is_read"] is False
    assert m.post(f"{API}/notices/{n['id']}/read").status_code == 200
    assert m.post(f"{API}/notices/{n['id']}/read").status_code == 200
    assert m.get(f"{API}/notices/{n['id']}").json()["is_read"] is True
    assert m.get(f"{API}/notices/unread-count").json()["count"] == before - 1

    # 확인 여부는 사용자별로 독립
    other = make_member()
    assert other.get(f"{API}/notices/{n['id']}").json()["is_read"] is False
    assert m.post(f"{API}/notices/999999/read").status_code == 404


def test_pinned_first(admin, make_member):
    normal = _create(admin, "일반")
    pinned = _create(admin, "고정", pinned=True)
    m = make_member()
    ids = [x["id"] for x in m.get(f"{API}/notices").json()]
    assert ids.index(pinned["id"]) < ids.index(normal["id"])
    # 고정 공지가 최신 일반 공지보다도 앞에 와야 함
    assert m.get(f"{API}/notices").json()[0]["is_pinned"] is True


def test_admin_sees_read_status(admin, make_member):
    n = _create(admin, "현황")
    reader, lurker = make_member("읽은사람"), make_member("안읽은사람")
    reader.post(f"{API}/notices/{n['id']}/read")

    data = admin.get(f"{API}/admin/notices/{n['id']}/reads").json()
    by_id = {m["id"]: m for m in data["members"]}
    assert by_id[reader.user_id]["read_at"] is not None
    assert by_id[lurker.user_id]["read_at"] is None
    assert data["total"] == len(data["members"]) and data["read_count"] >= 1
    # 안 읽은 사람이 읽은 사람보다 먼저
    order = [m["id"] for m in data["members"]]
    assert order.index(lurker.user_id) < order.index(reader.user_id)
    assert admin.get(f"{API}/admin/notices/999999/reads").status_code == 404


def test_deleting_notice_removes_reads(admin, make_member):
    n = _create(admin, "삭제")
    m = make_member()
    m.post(f"{API}/notices/{n['id']}/read")
    assert admin.delete(f"{API}/notices/{n['id']}").status_code == 204
    assert m.post(f"{API}/notices/{n['id']}/read").status_code == 404
