import datetime as dt
import secrets

from fastapi import APIRouter, Header, HTTPException, status

from app.core import ratelimit
from app.core.clock import today
from app.core.config import settings
from app.services import notion_sync

router = APIRouter(prefix="/notion", tags=["notion"])
_LOCK_KEY = "notion-sync"
MIN_KEY_LENGTH = 32


@router.post("/sync")
def run_sync(x_sync_key: str = Header(default="")):
    """Notion 결석 사유를 앞으로 열릴 모임의 불참 사유로 옮깁니다. 외부 스케줄러가 정해진 시각에 호출합니다.
    NOTION_SYNC_KEY 를 알고 있는 쪽만 호출할 수 있습니다 (설정하지 않으면 이 기능은 꺼져 있음)."""
    # 키가 짧으면 인터넷에서 추측될 수 있으니 기능을 켜지 않습니다 (예: openssl rand -hex 32 → 64자).
    if len(settings.notion_sync_key) < MIN_KEY_LENGTH or not (settings.notion_token and settings.notion_database_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    # 올바른 키는 잠금과 상관없이 통과시킵니다 (틀린 키를 계속 보내 정상 스케줄러를 막는 일을 방지).
    # 그 대신 이 잠금은 추측을 막아 주지 못합니다 (응답 차이로 맞고 틀림을 알 수 있음). 추측을 막는 것은 위의 최소 키 길이입니다.
    if not secrets.compare_digest(x_sync_key.encode(), settings.notion_sync_key.encode()):
        if ratelimit.is_locked(_LOCK_KEY):
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "잠시 후 다시 시도해 주세요.")
        ratelimit.record_failure(_LOCK_KEY)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "허용되지 않은 요청입니다.")

    t = today()
    until = dt.date.fromisoformat(settings.notion_sync_until)
    if until < t:
        return {"skipped": "동기화 기간이 끝났습니다."}
    pages = notion_sync.fetch_upcoming(settings.notion_token, settings.notion_database_id, t, until)
    rep = notion_sync.sync_upcoming(pages, today=t, aliases=notion_sync.load_aliases())
    return {k: (len(v) if isinstance(v, list) else v) for k, v in rep.items()}
