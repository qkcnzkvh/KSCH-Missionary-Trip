from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import get_current_user
from app.core.security import hash_password, verify_password
from app.db import users as user_repo
from app.db.users import User
from app.schemas.user import PasswordChange, ProfileUpdate, UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.patch("/me", response_model=UserOut)
def update_me(data: ProfileUpdate, user: User = Depends(get_current_user)):
    """내 이름만 수정할 수 있습니다. (전화번호는 로그인 ID 라서 변경 불가, 권한·상태도 변경 불가)"""
    if data.name is not None:
        user.name = data.name.strip()
        user_repo.save(user)
    return user


@router.post("/me/password")
def change_password(data: PasswordChange, user: User = Depends(get_current_user)):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "현재 비밀번호가 올바르지 않습니다.")
    user.password_hash = hash_password(data.new_password)
    user_repo.save(user)
    return {"message": "비밀번호가 변경되었습니다."}
