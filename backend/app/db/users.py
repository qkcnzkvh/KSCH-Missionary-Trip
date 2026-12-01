"""회원 저장소. 전화번호는 로그인 ID 이므로 user_phones 컬렉션으로 중복 가입을 원자적으로 막습니다."""
import copy
import threading
import time
from typing import Any

from app.db import store
from app.db.store import Doc

User = Doc  # 필드: id, phone, password_hash, name, role, status, created_at

# 읽기 횟수를 줄이기 위한 짧은 메모리 캐시 (Firestore 무료 한도: 하루 읽기 5만 건).
# 이 서버 안에서 회원 정보를 바꾸면 곧바로 비우고, 그 밖의 경우에도 TTL 초 뒤에는 새로 읽습니다.
TTL = 30.0
_lock = threading.Lock()
_by_id: dict[Any, tuple[float, User | None]] = {}
_active: tuple[float, list[User]] | None = None


def invalidate() -> None:
    global _active
    with _lock:
        _by_id.clear()
        _active = None


def create_user(*, phone: str, password_hash: str, name: str, role: str = "member", status: str = "pending") -> User | None:
    """가입. 이미 같은 전화번호가 있으면 None."""
    uid = store.next_id("users")
    if store.user_phones.create(phone, user_id=uid) is None:
        return None
    user = store.users.put(str(uid), phone=phone, password_hash=password_hash, name=name, role=role, status=status, created_at=store.now())
    invalidate()
    return user


def get(user_id: Any) -> User | None:
    key = str(user_id)
    with _lock:
        hit = _by_id.get(key)
    if hit and time.monotonic() - hit[0] < TTL:
        return copy.copy(hit[1])  # 복사본을 줘서 호출한 쪽이 고쳐도 캐시가 오염되지 않음
    user = store.users.get(user_id)
    with _lock:
        _by_id[key] = (time.monotonic(), user)
    return copy.copy(user)


def get_by_phone(phone: str) -> User | None:
    claim = store.user_phones.get(phone)
    return store.users.get(claim.user_id) if claim else None


def save(user: User) -> None:
    store.users.save(user)
    invalidate()


def list_users(status: str | None = None) -> list[User]:
    conds = [("status", "==", status)] if status else []
    return sorted(store.users.where(*conds), key=lambda u: (u.created_at, u.id), reverse=True)


def active_members() -> list[User]:
    """활성 회원 전체 (이름순)."""
    global _active
    with _lock:
        hit = _active
    if hit and time.monotonic() - hit[0] < TTL:
        return [copy.copy(u) for u in hit[1]]
    members = sorted(store.users.where(("status", "==", "active")), key=lambda u: (u.name, u.id))
    with _lock:
        _active = (time.monotonic(), members)
    return [copy.copy(u) for u in members]


def delete_user(user_id: int) -> None:
    u = store.users.get(user_id)
    if u:
        store.user_phones.delete(u.phone)
        store.users.delete(user_id)
    invalidate()
