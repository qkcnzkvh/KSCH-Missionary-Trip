import logging
import secrets

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """환경변수에서 설정을 읽습니다. 비밀값은 코드에 넣지 않습니다."""

    model_config = SettingsConfigDict(extra="ignore")

    # 데이터 저장소: Google Firestore. 로컬 개발은 에뮬레이터(FIRESTORE_EMULATOR_HOST 가 설정되면 자동 사용),
    # 실제 Firebase 는 서비스 계정 키 파일 경로(GOOGLE_APPLICATION_CREDENTIALS)를 설정합니다.
    firebase_project_id: str = "ksch-dev"
    database_url: str = ""  # (이전 PostgreSQL 설정. 더 이상 사용하지 않음)
    jwt_secret: str = "change-me"
    openai_api_key: str = ""

    # 모임 날짜 계산(오늘/예정/지난 모임)에 쓰는 시간대
    timezone: str = "Asia/Seoul"

    # 인증
    access_token_days: int = 7
    cookie_secure: bool = False  # HTTPS 배포 시 true 로 설정

    # 첫 관리자 계정 (서버 시작 시 없으면 생성). 전화번호가 로그인 ID 입니다.
    admin_phone: str = ""
    admin_password: str = ""
    admin_name: str = "관리자"

    # 데모 계정 (둘 다 설정하면 활성화). 실제 운영 환경에서는 비워 두세요.
    demo_phone: str = ""
    demo_password: str = ""
    demo_name: str = "데모 팀원"

    # 관리자용 데모 계정 (둘 다 설정하면 활성화). 모든 관리 기능을 쓸 수 있으니 운영 환경에서는 반드시 비우세요.
    demo_admin_phone: str = ""
    demo_admin_password: str = ""
    demo_admin_name: str = "데모 관리자"

    # Notion 결석 사유 자동 동기화 (셋 다 설정해야 켜짐). 값은 .env / Render 환경변수에만 넣고 git 에 올리지 마세요.
    notion_token: str = ""
    notion_database_id: str = ""  # 결석 사유 적기 캘린더 데이터베이스
    notion_sync_key: str = ""  # /api/v1/notion/sync 를 호출할 때 X-Sync-Key 헤더로 보내는 비밀값 (긴 랜덤 문자열)
    notion_sync_until: str = "2027-01-31"  # 이 날짜까지의 일정만 읽음
    notion_aliases_json: str = ""  # Notion 표시 이름 → 앱 회원 이름 (예: {"별명": "홍길동"}). 실명이 들어 있어 git 에 올리지 않고 환경변수로 넣음

    @model_validator(mode="after")
    def _no_public_secret(self):
        """저장소가 공개라 예시 비밀값('change-me')은 누구나 압니다. 운영(HTTPS)에서 이 값이 남아 있으면 그대로 쓰지 않고
        실행할 때마다 새 무작위 값으로 바꿉니다. (로그인 쿠키를 위조할 수 없게 하는 안전장치. 이 경우 재시작 때마다 다시 로그인해야 하니
        JWT_SECRET 을 꼭 설정하세요.)"""
        if self.cookie_secure and (self.jwt_secret in ("", "change-me") or len(self.jwt_secret) < 16):
            logging.getLogger("uvicorn.error").error(
                "JWT_SECRET 이 설정되지 않았거나 너무 짧습니다. 임시 무작위 값을 사용합니다. 환경변수 JWT_SECRET 을 긴 랜덤 문자열로 설정하세요."
            )
            self.jwt_secret = secrets.token_urlsafe(48)
        return self

    @property
    def demo_enabled(self) -> bool:
        return bool(self.demo_phone and self.demo_password)

    @property
    def demo_admin_enabled(self) -> bool:
        return bool(self.demo_admin_phone and self.demo_admin_password)


settings = Settings()
