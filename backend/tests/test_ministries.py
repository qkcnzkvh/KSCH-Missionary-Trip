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


# --- 스토리보드: 컷 이미지·전체 대본 ---
def _png_file(name="a.png", size=(120, 80)):
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", size, "#895C37").save(buf, "PNG")
    return ("files", (name, buf.getvalue(), "image/png"))


def test_script_and_cuts_default_to_empty(admin):
    item = _make(admin, "컷없는사역")
    assert item["cuts"] == [] and item["script"] is None


def test_script_can_be_set_and_cleared(admin):
    r = admin.post(f"{API}/ministries", json={"title": "대본사역", "summary": "x", "script": "1) 안녕\n<지문>"})
    assert r.status_code == 201 and r.json()["script"] == "1) 안녕\n<지문>"
    mid = r.json()["id"]
    assert admin.patch(f"{API}/ministries/{mid}", json={"script": ""}).json()["script"] is None
    assert admin.patch(f"{API}/ministries/{mid}", json={"title": "이름만"}).json()["script"] is None  # 보내지 않으면 그대로
    over = admin.post(f"{API}/ministries", json={"title": "x", "summary": "y", "script": "가" * 30001})
    assert over.status_code == 422


def test_cut_permissions(admin, make_member):
    m = make_member()
    item = _make(admin, "컷권한")
    assert m.post(f"{API}/ministries/{item['id']}/cuts", files=[_png_file()]).status_code == 403
    r = admin.post(f"{API}/ministries/{item['id']}/cuts", files=[_png_file()])
    assert r.status_code == 201
    cut = r.json()["cuts"][0]
    assert m.get(f"{API}/ministries/{item['id']}").json()["cuts"][0]["id"] == cut["id"]  # 팀원은 볼 수 있음
    assert m.put(f"{API}/ministries/{item['id']}/cuts/order", json={"ids": [cut["id"]]}).status_code == 403
    assert m.delete(f"{API}/ministries/{item['id']}/cuts/{cut['id']}").status_code == 403
    assert new_client().get(f"{API}/ministries/cuts/{cut['id']}").status_code == 401  # 로그인 필요


def test_cuts_upload_order_serve_and_delete(admin, make_member):
    item = _make(admin, "컷사역")
    r = admin.post(
        f"{API}/ministries/{item['id']}/cuts",
        files=[_png_file("1.png", (300, 200)), _png_file("2.png"), _png_file("3.png")],
    )
    assert r.status_code == 201
    cuts = r.json()["cuts"]
    assert len(cuts) == 3 and cuts[0]["width"] == 300  # 올린 순서대로
    ids = [c["id"] for c in cuts]

    img = make_member().get(f"{API}/ministries/cuts/{ids[0]}")
    assert img.status_code == 200 and img.headers["content-type"].startswith("image/")

    r = admin.put(f"{API}/ministries/{item['id']}/cuts/order", json={"ids": list(reversed(ids))})
    assert r.status_code == 200 and [c["id"] for c in r.json()["cuts"]] == list(reversed(ids))
    assert admin.put(f"{API}/ministries/{item['id']}/cuts/order", json={"ids": ids[:2]}).status_code == 400  # 전체를 보내야 함

    r = admin.delete(f"{API}/ministries/{item['id']}/cuts/{ids[0]}")
    assert r.status_code == 200 and ids[0] not in [c["id"] for c in r.json()["cuts"]]
    assert admin.get(f"{API}/ministries/cuts/{ids[0]}").status_code == 404
    assert admin.delete(f"{API}/ministries/{item['id']}/cuts/{ids[0]}").status_code == 404

    # 사역을 지우면 남은 컷 이미지도 함께 지워짐
    assert admin.delete(f"{API}/ministries/{item['id']}").status_code == 204
    assert admin.get(f"{API}/ministries/cuts/{ids[1]}").status_code == 404


def test_cuts_reject_bad_files_and_limit(admin):
    item = _make(admin, "컷검증")
    bad = admin.post(f"{API}/ministries/{item['id']}/cuts", files=[("files", ("a.txt", b"hello", "text/plain"))])
    assert bad.status_code == 400
    assert admin.post(f"{API}/ministries/99999999/cuts", files=[_png_file()]).status_code == 404
    from app.routers.ministries import MAX_CUTS

    for _ in range(MAX_CUTS // 10):
        assert admin.post(f"{API}/ministries/{item['id']}/cuts", files=[_png_file() for _ in range(10)]).status_code == 201
    assert admin.post(f"{API}/ministries/{item['id']}/cuts", files=[_png_file()]).status_code == 400  # 상한 초과
