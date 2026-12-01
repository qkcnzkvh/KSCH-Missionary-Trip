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

    # AI 도우미 (Google Gemini). 키는 서버에서만 사용하며 브라우저로 보내지 않습니다.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    gemini_timeout_seconds: float = 30.0

    # 모임 날짜 계산(오늘/예정/지난 모임)에 쓰는 시간대
    timezone: str = "Asia/Seoul"

    # 업로드한 교육 사진을 저장하는 폴더 (Docker 에서는 볼륨으로 연결)
    upload_dir: str = "./uploads"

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

    @property
    def demo_enabled(self) -> bool:
        return bool(self.demo_phone and self.demo_password)

    @property
    def demo_admin_enabled(self) -> bool:
        return bool(self.demo_admin_phone and self.demo_admin_password)


settings = Settings()
