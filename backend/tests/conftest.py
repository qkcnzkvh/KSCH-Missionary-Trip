"""테스트 공통 도구. 개발 데이터와 섞이지 않도록 별도의 Firestore 프로젝트(ksch-test) 에뮬레이터 데이터를 쓰며,
시작과 끝에 그 데이터를 모두 비웁니다.

실행: docker compose exec backend pytest -q   (firestore 에뮬레이터가 켜져 있어야 합니다)
"""
import os

# 앱을 불러오기 전에 테스트 전용 프로젝트로 바꿉니다 (개발용 ksch-dev 데이터는 건드리지 않음)
os.environ["FIREBASE_PROJECT_ID"] = "ksch-test"

import random

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db import store
from app.main import app
from app.services import documents as doc_service
from app.services import photos as photo_service

API = "/api/v1"
PW = "1234"
TEST_PHONE_PREFIX = "0199"  # 실제 회원과 겹치지 않는 테스트 전용 번호 대역
TEST_NOTICE_PREFIX = "[테스트]"


def new_phone() -> str:
    return TEST_PHONE_PREFIX + f"{random.randint(0, 9999999):07d}"


def new_client() -> TestClient:
    return TestClient(app)


def _clear_emulator() -> None:
    host = os.environ["FIRESTORE_EMULATOR_HOST"]
    httpx.delete(f"http://{host}/emulator/v1/projects/{settings.firebase_project_id}/databases/(default)/documents", timeout=30)


def _delete_files() -> None:
    photo_service.delete_files([p.file_name for p in store.education_photos.where()])
    for d in store.assistant_documents.where():
        doc_service.delete_pdf(d.file_name)


@pytest.fixture(scope="session", autouse=True)
def _cleanup():
    assert settings.firebase_project_id == "ksch-test"
    _clear_emulator()
    yield
    _delete_files()  # 사진·PDF 는 DB 에 있어 에뮬레이터 정리로 함께 지워짐
    _clear_emulator()


@pytest.fixture()
def admin():
    with TestClient(app) as c:  # lifespan 실행 → 첫 관리자 시드
        r = c.post(f"{API}/auth/login", json={"phone": settings.admin_phone, "password": settings.admin_password})
        assert r.status_code == 200, "ADMIN_PHONE/ADMIN_PASSWORD 로 관리자 로그인 실패"
        yield c


def find_user_id(admin: TestClient, phone: str) -> int:
    users = admin.get(f"{API}/admin/users").json()
    return next(u["id"] for u in users if u["phone"] == phone)


@pytest.fixture()
def make_member(admin):
    """가입 → 관리자 승인 → 로그인까지 끝낸 팀원 클라이언트를 만들어 줍니다."""

    def make(name: str = "테스터"):
        phone = new_phone()
        c = new_client()
        assert c.post(f"{API}/auth/signup", json={"phone": phone, "password": PW, "name": name}).status_code == 201
        uid = find_user_id(admin, phone)
        assert admin.patch(f"{API}/admin/users/{uid}", json={"status": "active"}).status_code == 200
        assert c.post(f"{API}/auth/login", json={"phone": phone, "password": PW}).status_code == 200
        c.phone, c.user_id = phone, uid  # type: ignore[attr-defined]
        return c

    return make
