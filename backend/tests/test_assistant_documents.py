"""교육자료 PDF 업로드 권한·검증 테스트 (Gemini 호출 없음)."""
from pathlib import Path

from app.db import store
from app.services import documents
from tests.conftest import API, TEST_NOTICE_PREFIX, new_client

MIN_PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"
)
URL = f"{API}/admin/assistant/documents"


def _upload(c, title, data=MIN_PDF, name="a.pdf", ctype="application/pdf"):
    return c.post(URL, data={"title": title}, files={"file": (name, data, ctype)})


def test_member_and_anonymous_blocked(make_member):
    assert new_client().get(URL).status_code == 401
    m = make_member()
    assert m.get(URL).status_code == 403
    assert _upload(m, f"{TEST_NOTICE_PREFIX} x").status_code == 403
    assert m.delete(f"{URL}/1").status_code == 403


def test_upload_validation_and_delete(admin):
    title = f"{TEST_NOTICE_PREFIX} PDF"
    # 확장자·Content-Type 이 PDF 여도 내용이 PDF 가 아니면 거절
    assert _upload(admin, title, b"<html>not pdf</html>").status_code == 400
    assert _upload(admin, title, b"MZ\x90\x00" + b"0" * 100, name="evil.pdf").status_code == 400
    assert _upload(admin, "  ").status_code == 400
    assert _upload(admin, title, b"%PDF-" + b"0" * (documents.MAX_PDF_BYTES + 10)).status_code == 413

    r = _upload(admin, title, name="../../etc/passwd.pdf")  # 파일명은 무시됨
    assert r.status_code == 201, r.text
    doc = r.json()
    assert "file_name" not in doc  # 서버 내부 파일명은 노출하지 않음
    assert _upload(admin, title).status_code == 409  # 같은 이름 중복

    file_name = store.assistant_documents.get(doc["id"]).file_name
    assert documents.pdf_exists(file_name) and documents.read_pdf(file_name) == MIN_PDF

    assert any(d["id"] == doc["id"] for d in admin.get(URL).json())
    assert admin.delete(f"{URL}/{doc['id']}").status_code == 204
    assert not documents.pdf_exists(file_name)  # 삭제하면 저장된 파일도 지움
    assert admin.delete(f"{URL}/{doc['id']}").status_code == 404
