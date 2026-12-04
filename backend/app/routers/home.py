from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.deps import get_current_user
from app.db.users import User
from app.routers import meetings, notices
from app.schemas.meeting import MeetingOut
from app.schemas.notice import NoticeSummary

router = APIRouter(prefix="/home", tags=["home"])

# 홈 화면에 필요한 조회는 서로 기다릴 필요가 없으니 동시에 실행합니다.
_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="home")


class HomeOut(BaseModel):
    notices: list[NoticeSummary]
    upcoming: list[MeetingOut]
    past: list[MeetingOut]
    unread_count: int


@router.get("", response_model=HomeOut)
def home(user: User = Depends(get_current_user)):
    """홈 화면용 묶음 조회: 요청 1번(로그인 확인 1번)으로 최근 공지·예정 모임·지난 모임·안 읽은 공지 수를 돌려줍니다."""
    f_notices = _pool.submit(notices.list_notices, 3, 0, user)
    f_upcoming = _pool.submit(meetings.list_meetings, "upcoming", 200, user)
    f_past = _pool.submit(meetings.list_meetings, "past", 200, user)
    f_unread = _pool.submit(notices.unread_count, user)
    return HomeOut(
        notices=f_notices.result(),
        upcoming=f_upcoming.result(),
        past=f_past.result(),
        unread_count=f_unread.result().count,
    )
