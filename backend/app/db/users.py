"""회원 저장소. 전화번호는 로그인 ID 이므로 user_phones 컬렉션으로 중복 가입을 원자적으로 막습니다."""
from typing import Any

from app.db import store
from app.db.store import Doc

User = Doc  # 필드: id, phone, password_hash, name, role, status, created_at


def create_user(*, phone: str, password_hash: str, name: str, role: str = "member", status: str = "pending") -> User | None:
    """가입. 이미 같은 전화번호가 있으면 None."""
    uid = store.next_id("users")
    if store.user_phones.create(phone, user_id=uid) is None:
        return None
    return store.users.put(str(uid), phone=phone, password_hash=password_hash, name=name, role=role, status=status, created_at=store.now())


def get(user_id: Any) -> User | None:
    return store.users.get(user_id)


def get_by_phone(phone: str) -> User | None:
    claim = store.user_phones.get(phone)
    return store.users.get(claim.user_id) if claim else None


def save(user: User) -> None:
    store.users.save(user)


def list_users(status: str | None = None) -> list[User]:
    conds = [("status", "==", status)] if status else []
    return sorted(store.users.where(*conds), key=lambda u: (u.created_at, u.id), reverse=True)


def active_members() -> list[User]:
    """활성 회원 전체 (이름순)."""
    return sorted(store.users.where(("status", "==", "active")), key=lambda u: (u.name, u.id))


def delete_user(user_id: int) -> None:
    u = store.users.get(user_id)
    if u:
        store.user_phones.delete(u.phone)
        store.users.delete(user_id)
