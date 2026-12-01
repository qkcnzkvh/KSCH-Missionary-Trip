from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from app.core import ratelimit
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.security import (
    DUMMY_HASH,
    COOKIE_NAME,
    clear_auth_cookie,
    decode_access_token,
    hash_password,
    set_auth_cookie,
    verify_password,
)
from app.db import users as user_repo
from app.db.users import User
from app.schemas.user import LoginIn, SignupIn, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(data: SignupIn):
    """가입 신청. 계정은 pending 상태로 만들어지며 관리자 승인 후 로그인할 수 있습니다."""
    name = data.name.strip()
    pw_hash = hash_password(data.password)
    # 같은 이름의 '명단만 있는' 팀원이 딱 한 명이면 새 계정을 만들지 않고 그 계정(출석 기록)에 연결합니다.
    # 동명이인이 여러 명이면 잘못 연결하지 않도록 일반 가입으로 처리합니다.
    candidates = user_repo.unclaimed_by_name(name)
    if len(candidates) == 1:
        created = user_repo.claim_placeholder(candidates[0], phone=data.phone, password_hash=pw_hash)
    else:
        created = user_repo.create_user(
            phone=data.phone,
            password_hash=pw_hash,
            name=name,
            role="member",  # 가입으로는 항상 일반 팀원
            status="pending",
        )
    if created is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 가입된 전화번호입니다.")
    return {"message": "가입 신청이 완료되었습니다. 관리자 승인 후 로그인할 수 있습니다."}


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, response: Response):
    if ratelimit.is_locked(data.phone):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "로그인 시도가 너무 많습니다. 잠시 후 다시 시도해 주세요.",
        )

    user = user_repo.get_by_phone(data.phone)
    password_ok = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not password_ok:
        ratelimit.record_failure(data.phone)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "전화번호 또는 비밀번호가 올바르지 않습니다.")

    # 비밀번호가 맞은 경우에만 계정 상태를 알려 줍니다.
    if user.status == "pending":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "관리자 승인 대기 중입니다.")
    if user.status == "disabled":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "비활성화된 계정입니다. 관리자에게 문의하세요.")

    ratelimit.reset(data.phone)
    set_auth_cookie(response, user.id)
    return user


@router.post("/logout")
def logout(response: Response):
    clear_auth_cookie(response)
    return {"message": "로그아웃되었습니다."}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.get("/session", response_model=UserOut | None)
def session(request: Request):
    """화면이 처음 열릴 때 로그인 여부를 확인하는 용도. 로그인하지 않았으면 오류(401) 대신 null 을 돌려줘
    브라우저 콘솔에 빨간 오류가 남지 않게 합니다. 권한이 필요한 API 는 계속 401 을 돌려줍니다."""
    token = request.cookies.get(COOKIE_NAME)
    user_id = decode_access_token(token) if token else None
    user = user_repo.get(user_id) if user_id else None
    return user if user is not None and user.status == "active" else None


@router.get("/demo")
def demo_accounts():
    """데모 계정 안내. DEMO_* 환경변수가 설정된 개발·시연 환경에서만 응답합니다."""
    if not (settings.demo_enabled or settings.demo_admin_enabled):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "데모 계정이 비활성화되어 있습니다.")
    return {
        "member": {"phone": settings.demo_phone, "password": settings.demo_password} if settings.demo_enabled else None,
        "admin": (
            {"phone": settings.demo_admin_phone, "password": settings.demo_admin_password}
            if settings.demo_admin_enabled
            else None
        ),
    }
