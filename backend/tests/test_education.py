"""교육 사진 테스트: 권한, 업로드 검증(형식·용량·개수), 메타데이터 제거, 확인 완료, 삭제 시 파일 정리."""
import io

from PIL import Image

from app.services import photos as photo_service
from tests.conftest import API, TEST_NOTICE_PREFIX, new_client


def _img(fmt="PNG", size=(120, 80), color="#895C37") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


def _files(*items):
    """items: (파일명, 바이트, content-type)"""
    return [("files", (name, data, ctype)) for name, data, ctype in items]


def _png(name="a.png", **kw):
    return (name, _img("PNG", **kw), "image/png")


def _create(admin, title="자료", files=None, description="설명"):
    r = admin.post(
        f"{API}/education",
        data={"title": f"{TEST_NOTICE_PREFIX} {title}", "description": description},
        files=_files(*(files or [_png("1.png"), _png("2.png")])),
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_requires_login():
    c = new_client()
    assert c.get(f"{API}/education").status_code == 401
    assert c.get(f"{API}/education/1").status_code == 401
    assert c.get(f"{API}/education/photos/1").status_code == 401  # 사진 주소를 알아도 로그인 필요
    assert c.put(f"{API}/education/1/check").status_code == 401


def test_member_cannot_manage(admin, make_member):
    post = _create(admin)
    m = make_member()
    r = m.post(f"{API}/education", data={"title": "x"}, files=_files(_png()))
    assert r.status_code == 403
    assert m.post(f"{API}/education/{post['id']}/photos", files=_files(_png())).status_code == 403
    assert m.patch(f"{API}/education/{post['id']}", json={"title": "해킹"}).status_code == 403
    assert m.delete(f"{API}/education/{post['id']}").status_code == 403
    assert m.delete(f"{API}/education/{post['id']}/photos/{post['photos'][0]['id']}").status_code == 403
    assert m.get(f"{API}/admin/education/{post['id']}/checks").status_code == 403
    assert admin.get(f"{API}/education/{post['id']}").json()["title"].endswith("자료")  # 그대로


def test_create_list_detail_and_photo_file(admin, make_member):
    post = _create(admin, files=[_png("1.png", size=(300, 200)), _png("2.png")])
    assert post["photo_count"] == 2 and post["is_checked"] is False
    assert (post["photos"][0]["width"], post["photos"][0]["height"]) == (300, 200)  # 화면 배치용 크기 정보

    m = make_member()
    listed = next(x for x in m.get(f"{API}/education").json() if x["id"] == post["id"])
    assert listed["cover_photo_id"] == post["photos"][0]["id"] and listed["photo_count"] == 2

    r = m.get(f"{API}/education/photos/{post['photos'][0]['id']}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.headers["x-content-type-options"] == "nosniff"
    Image.open(io.BytesIO(r.content)).verify()  # 실제로 열리는 이미지
    assert m.get(f"{API}/education/photos/99999999").status_code == 404
    assert m.get(f"{API}/education/99999999").status_code == 404


def test_rejects_non_images_and_wrong_formats(admin):
    def attempt(*items):
        return admin.post(f"{API}/education", data={"title": "x"}, files=_files(*items))

    # 확장자·Content-Type 이 이미지여도 내용이 이미지가 아니면 거절
    assert attempt(("fake.png", b"this is not an image", "image/png")).status_code == 400
    assert attempt(("evil.html.png", b"<script>alert(1)</script>", "image/png")).status_code == 400
    assert attempt(("a.gif", _img("GIF"), "image/gif")).status_code == 400  # 허용하지 않는 형식
    assert attempt(("a.bmp", _img("BMP"), "image/bmp")).status_code == 400
    # 하나라도 나쁘면 전체 거절 → 저장된 것이 없어야 함
    before = len(admin.get(f"{API}/education").json())
    assert attempt(_png("ok.png"), ("bad.png", b"nope", "image/png")).status_code == 400
    assert len(admin.get(f"{API}/education").json()) == before


def test_size_and_count_limits(admin):
    too_big = b"\x89PNG" + b"0" * photo_service.MAX_BYTES  # 10MB 초과
    r = admin.post(f"{API}/education", data={"title": "x"}, files=_files(("big.png", too_big, "image/png")))
    assert r.status_code == 413

    many = [_png(f"{i}.png", size=(20, 20)) for i in range(photo_service.MAX_PHOTOS_PER_POST + 1)]
    assert admin.post(f"{API}/education", data={"title": "x"}, files=_files(*many)).status_code == 400
    assert admin.post(f"{API}/education", data={"title": "x"}).status_code == 422  # 사진 없음


def test_title_validation(admin):
    r = admin.post(f"{API}/education", data={"title": "가" * 101}, files=_files(_png()))
    assert r.status_code == 400
    for title in ["", "   "]:  # 제목은 선택: 비우면 날짜로 자동 생성
        r = admin.post(f"{API}/education", data={"title": title}, files=_files(_png()))
        assert r.status_code == 201 and r.json()["title"].startswith("교육 자료 "), title
    r = admin.post(f"{API}/education", files=_files(_png()))  # 제목 항목 자체가 없어도 사진만으로 등록
    assert r.status_code == 201
    r = admin.post(f"{API}/education", data={"title": f"{TEST_NOTICE_PREFIX} t", "description": "가" * 2001}, files=_files(_png()))
    assert r.status_code == 400


def test_exif_removed_and_large_image_resized(admin, make_member):
    # 위치정보(GPS) 같은 EXIF 가 들어 있는 큰 JPEG
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraMaker"  # Make
    exif[0x8825] = {1: "N", 2: (37.0, 33.0, 0.0)}  # GPS IFD
    buf = io.BytesIO()
    Image.new("RGB", (3000, 1500), "#53301C").save(buf, "JPEG", exif=exif)
    assert len(Image.open(io.BytesIO(buf.getvalue())).getexif()) > 0  # 입력에는 EXIF 가 있음

    post = _create(admin, files=[("big.jpg", buf.getvalue(), "image/jpeg")])
    photo = post["photos"][0]
    assert max(photo["width"], photo["height"]) == photo_service.MAX_SIDE  # 긴 변 2000px 로 축소

    r = make_member().get(f"{API}/education/photos/{photo['id']}")
    stored = Image.open(io.BytesIO(r.content))
    assert len(stored.getexif()) == 0  # 메타데이터가 제거됨
    assert b"SecretCameraMaker" not in r.content


def test_check_and_read_status(admin, make_member):
    post = _create(admin)
    reader, lurker = make_member("확인한사람"), make_member("안한사람")
    assert reader.put(f"{API}/education/{post['id']}/check").status_code == 200
    assert reader.put(f"{API}/education/{post['id']}/check").status_code == 200  # 여러 번 눌러도 안전
    assert reader.get(f"{API}/education/{post['id']}").json()["is_checked"] is True
    assert lurker.get(f"{API}/education/{post['id']}").json()["is_checked"] is False  # 사용자별로 독립
    assert reader.put(f"{API}/education/99999999/check").status_code == 404

    data = admin.get(f"{API}/admin/education/{post['id']}/checks").json()
    by = {m["id"]: m for m in data["members"]}
    assert by[reader.user_id]["read_at"] is not None and by[lurker.user_id]["read_at"] is None
    order = [m["id"] for m in data["members"]]
    assert order.index(lurker.user_id) < order.index(reader.user_id)  # 미확인이 위
    assert data["read_count"] >= 1 and data["total"] == len(data["members"])


def test_update_add_and_delete_photos(admin):
    post = _create(admin, files=[_png("1.png")])
    r = admin.patch(f"{API}/education/{post['id']}", json={"title": f"{TEST_NOTICE_PREFIX} 수정", "description": ""})
    assert r.json()["title"].endswith("수정") and r.json()["description"] is None

    r = admin.post(f"{API}/education/{post['id']}/photos", files=_files(_png("2.png"), _png("3.png")))
    assert r.status_code == 201 and r.json()["photo_count"] == 3

    first = r.json()["photos"][0]["id"]
    r = admin.delete(f"{API}/education/{post['id']}/photos/{first}")
    assert r.status_code == 200 and r.json()["photo_count"] == 2
    assert admin.get(f"{API}/education/photos/{first}").status_code == 404

    # 한 자료의 최대 장수를 넘길 수 없음
    over = [_png(f"{i}.png", size=(20, 20)) for i in range(photo_service.MAX_PHOTOS_PER_POST)]
    assert admin.post(f"{API}/education/{post['id']}/photos", files=_files(*over)).status_code == 400


def test_cannot_delete_last_photo(admin):
    post = _create(admin, files=[_png("only.png")])
    r = admin.delete(f"{API}/education/{post['id']}/photos/{post['photos'][0]['id']}")
    assert r.status_code == 400 and "마지막" in r.json()["detail"]
    assert admin.delete(f"{API}/education/{post['id']}/photos/99999999").status_code == 404


def test_delete_post_removes_files_from_disk(admin, make_member):
    post = _create(admin, files=[_png("1.png"), _png("2.png")])
    from app.db import store

    names = [ph.file_name for ph in store.education_photos.where(("post_id", "==", post["id"]))]
    assert len(names) == 2 and all(photo_service.file_exists(n) for n in names)

    m = make_member()
    m.put(f"{API}/education/{post['id']}/check")
    assert admin.delete(f"{API}/education/{post['id']}").status_code == 204
    assert not any(photo_service.file_exists(n) for n in names)  # 저장된 파일도 삭제
    assert admin.get(f"{API}/education/{post['id']}").status_code == 404
    assert m.get(f"{API}/education/photos/{post['photos'][0]['id']}").status_code == 404
    assert admin.delete(f"{API}/education/{post['id']}").status_code == 404


def test_file_names_cannot_escape_upload_dir():
    for bad in ["../etc/passwd", "a/b.png", "x.png", "G" * 32 + ".png", "0" * 32 + ".exe"]:
        try:
            photo_service.read_file(bad)
            raise AssertionError(f"accepted: {bad}")
        except ValueError:
            pass


def test_auto_titles_are_distinct_on_the_same_day(admin):
    titles = [admin.post(f"{API}/education", files=_files(_png())).json()["title"] for _ in range(3)]
    assert len(set(titles)) == 3 and all(t.startswith("교육 자료 ") for t in titles)  # 앞선 테스트가 만든 자료가 있어도 겹치지 않음
    assert all(t.endswith(")") for t in titles[1:]) or titles[0].endswith(")")


def _tag(admin, name):
    r = admin.post(f"{API}/admin/education/tags", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def _upload_with_tag(admin, tag_id, **extra):
    return admin.post(f"{API}/education", data={"tag_id": str(tag_id), **extra}, files=_files(_png()))


def test_tags_are_staff_only_and_unique(admin, make_member):
    m = make_member()
    assert m.get(f"{API}/admin/education/tags").status_code == 403
    assert m.post(f"{API}/admin/education/tags", json={"name": "해킹"}).status_code == 403
    t = _tag(admin, "태그권한시험")
    assert m.delete(f"{API}/admin/education/tags/{t['id']}").status_code == 403
    assert admin.post(f"{API}/admin/education/tags", json={"name": "태그권한시험"}).status_code == 409  # 중복 이름
    assert admin.post(f"{API}/admin/education/tags", json={"name": "  "}).status_code == 422
    assert admin.post(f"{API}/admin/education/tags", json={"name": "가" * 21}).status_code == 422
    assert t["id"] in [x["id"] for x in admin.get(f"{API}/admin/education/tags").json()]
    assert admin.delete(f"{API}/admin/education/tags/{t['id']}").status_code == 204
    assert admin.delete(f"{API}/admin/education/tags/{t['id']}").status_code == 404


def test_tag_numbers_titles_automatically(admin):
    tag = _tag(admin, "기후시험")
    assert tag["next_title"] == "기후시험 1"
    first = _upload_with_tag(admin, tag["id"]).json()
    second = _upload_with_tag(admin, tag["id"]).json()
    assert (first["title"], second["title"]) == ("기후시험 1", "기후시험 2")
    other = _tag(admin, "음식시험")
    assert _upload_with_tag(admin, other["id"]).json()["title"] == "음식시험 1"  # 태그마다 번호가 따로

    # 중간 자료를 지워도 번호가 겹치지 않고 이어서 매겨짐
    admin.delete(f"{API}/education/{first['id']}")
    assert _upload_with_tag(admin, tag["id"]).json()["title"] == "기후시험 3"
    # 목록의 다음 제목도 맞게 보임
    nxt = next(x for x in admin.get(f"{API}/admin/education/tags").json() if x["id"] == tag["id"])
    assert nxt["next_title"] == "기후시험 4"


def test_tag_title_can_be_edited_later_and_does_not_break_numbering(admin):
    tag = _tag(admin, "수정시험")
    post = _upload_with_tag(admin, tag["id"]).json()
    r = admin.patch(f"{API}/education/{post['id']}", json={"title": "직접 바꾼 제목"})
    assert r.status_code == 200 and r.json()["title"] == "직접 바꾼 제목"
    assert _upload_with_tag(admin, tag["id"]).json()["title"] == "수정시험 2"  # 제목을 바꿔도 번호는 이어짐


def test_deleting_tag_keeps_posts_and_bad_tag_rejected(admin):
    tag = _tag(admin, "삭제시험")
    post = _upload_with_tag(admin, tag["id"]).json()
    admin.delete(f"{API}/admin/education/tags/{tag['id']}")
    assert admin.get(f"{API}/education/{post['id']}").json()["title"] == "삭제시험 1"  # 자료는 그대로
    assert _upload_with_tag(admin, 99999999).status_code == 404
    # 같은 이름 태그를 다시 만들면 이어서 번호가 붙음
    again = _tag(admin, "삭제시험")
    assert _upload_with_tag(admin, again["id"]).json()["title"] == "삭제시험 2"
    # 태그 없이 올리면 날짜 제목, 제목을 직접 주면 그 제목
    assert _upload_with_tag(admin, again["id"], title="내 제목").json()["title"] == "내 제목"


def test_members_can_list_tags_and_posts_carry_their_tag(admin, make_member):
    tag = _tag(admin, "분류시험")
    post = _upload_with_tag(admin, tag["id"]).json()
    m = make_member()
    assert tag["id"] in [t["id"] for t in m.get(f"{API}/education/tags").json()]
    listed = {p["id"]: p for p in m.get(f"{API}/education").json()}
    assert listed[post["id"]]["tag"] == "분류시험"
    assert m.get(f"{API}/education/{post['id']}").json()["tag"] == "분류시험"
