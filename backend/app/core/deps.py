from fastapi import Depends, HTTPException, Request, status

from app.core.security import COOKIE_NAME, decode_access_token
from app.db import users as user_repo
from app.db.users import User


def get_current_user(request: Request) -> User:
    """쿠키의 토큰으로 로그인 사용자를 확인합니다. 매 요청마다 DB 상태를 확인하므로
    관리자가 비활성화한 계정은 즉시 차단됩니다."""
    token = request.cookies.get(COOKIE_NAME)
    user_id = decode_access_token(token) if token else None
    user = user_repo.get(user_id) if user_id else None
    if user is None or user.status != "active":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "로그인이 필요합니다.")
    return user


# 권한: member(일반) < manager(중간 관리자) < admin(마스터) < owner(관리자, 웹에서는 지정 불가·출석부에 안 보임)
def require_staff(user: User = Depends(get_current_user)) -> User:
    """중간 관리자 이상. 공지·모임·출석·교육 자료 등 운영 기능."""
    if user.role not in ("manager", "admin", "owner"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "관리자 권한이 필요합니다.")
    return user


def require_master(user: User = Depends(get_current_user)) -> User:
    """마스터만. 회원 개인정보 열람과 권한·가입 승인 관리."""
    if user.role not in ("admin", "owner"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "마스터 권한이 필요합니다.")
    return user


def can_view_phone(viewer: User) -> bool:
    """전화번호 등 회원 개인정보는 마스터만 볼 수 있습니다."""
    return viewer.role in ("admin", "owner")
