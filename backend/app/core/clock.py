import datetime as dt
from zoneinfo import ZoneInfo

from app.core.config import settings


def today() -> dt.date:
    """서버가 아니라 설정된 시간대(기본 한국)의 오늘 날짜."""
    return dt.datetime.now(ZoneInfo(settings.timezone)).date()
