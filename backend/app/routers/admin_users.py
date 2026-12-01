from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import require_master
from app.db import users as user_repo
from app.db.users import User
from app.schemas.user import AdminUserUpdate, Status, UserOut

# 이 라우터의 모든 API 는 마스터만 호출할 수 있습니다.
router = APIRouter(prefix="/admin/users", tags=["admin"], dependencies=[Depends(require_master)])


@router.get("", response_model=list[UserOut])
def list_users(status_filter: Status | None = None):
    return user_repo.list_users(status_filter)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: AdminUserUpdate, admin: User = Depends(require_master)):
    """회원 승인/비활성화(status), 권한 변경(role)."""
    target = user_repo.get(user_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "회원을 찾을 수 없습니다.")
    if target.id == admin.id:
        # 실수로 자신의 관리자 권한을 잃거나 잠기는 것을 방지
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "본인의 권한과 상태는 변경할 수 없습니다.")
    if target.role == "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "관리자 계정은 웹에서 변경할 수 없습니다.")
    if getattr(target, "unclaimed", False) and (data.role not in (None, "member") or data.status not in (None, "disabled")):
        # 아직 가입하지 않은 명단 계정은 권한을 올리거나 활성화할 수 없고, 명단에서 빼는(비활성화) 것만 가능합니다.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "아직 가입하지 않은 명단입니다. 가입한 뒤에 변경할 수 있습니다.")
    if data.role is not None:
        target.role = data.role
    if data.status is not None:
        target.status = data.status
    user_repo.save(target)
    return target
