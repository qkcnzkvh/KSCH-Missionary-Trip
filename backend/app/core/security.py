from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Response

from app.core.config import settings

COOKIE_NAME = "access_token"
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


# 존재하지 않는 이메일로 로그인해도 응답 시간이 비슷하도록 사용하는 더미 해시
DUMMY_HASH = hash_password("dummy-password-for-timing")


def create_access_token(user_id: int, version: int = 0) -> str:
    exp = datetime.now(timezone.utc) + timedelta(days=settings.access_token_days)
    # tv: 비밀번호를 바꿀 때마다 올라가는 번호. 번호가 다른 예전 토큰은 쓸 수 없습니다.
    return jwt.encode({"sub": str(user_id), "tv": version, "exp": exp}, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> tuple[int, int] | None:
    """(회원 ID, 토큰 버전). 'tv' 가 없는 예전 토큰은 버전 0 으로 봅니다."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        return int(payload["sub"]), int(payload.get("tv", 0))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None


def set_auth_cookie(response: Response, user_id: int, version: int = 0) -> None:
    # httpOnly: JS 에서 읽을 수 없음(XSS 방어) / SameSite=Lax: 타 사이트 요청에 쿠키 미전송(CSRF 방어)
    response.set_cookie(
        COOKIE_NAME,
        create_access_token(user_id, version),
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.access_token_days * 86400,
        path="/",
    )


def clear_auth_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")
