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


def active_members(include_unclaimed: bool = True) -> list[User]:
    """활성 회원 전체 (이름순). 아직 가입하지 않은 '명단만 등록된' 팀원(unclaimed)은 출석부에는 포함하고,
    공지·교육 확인 현황처럼 직접 앱을 쓰는 사람만 보여야 하는 곳에서는 include_unclaimed=False 로 뺍니다."""
    global _active
    with _lock:
        hit = _active
    if hit and time.monotonic() - hit[0] < TTL:
        members = hit[1]
    else:
        members = sorted(store.users.where(("status", "==", "active")), key=lambda u: (u.name, u.id))
        with _lock:
            _active = (time.monotonic(), members)
    return [copy.copy(u) for u in members if include_unclaimed or not getattr(u, "unclaimed", False)]


def delete_user(user_id: int) -> None:
    u = store.users.get(user_id)
    if u:
        if u.phone:
            store.user_phones.delete(u.phone)
        store.users.delete(user_id)
    invalidate()


# --- 가입 전 명단(출석 기록만 있는 팀원) ---------------------------------------------------------
# 예전 출석부(노션 등)를 옮길 때 팀원이 아직 앱에 가입하지 않았어도 이름으로 명단·출석 기록을 먼저 만들어 둡니다.
# 이런 계정은 전화번호·비밀번호가 없어 로그인할 수 없고(unclaimed=True), 같은 이름으로 가입 신청이 들어오면
# 새 계정을 만들지 않고 이 계정에 전화번호·비밀번호를 연결합니다. (마스터 승인 후 활성화)
def create_placeholder(name: str) -> User:
    uid = store.next_id("users")
    user = store.users.put(
        str(uid), phone=None, password_hash="", name=name.strip(), role="member", status="active",
        unclaimed=True, created_at=store.now(),
    )
    invalidate()
    return user


def unclaimed_by_name(name: str) -> list[User]:
    name = name.strip()
    return [u for u in store.users.where(("name", "==", name)) if getattr(u, "unclaimed", False) and u.status == "active"]


def find_by_name(name: str) -> list[User]:
    """이름이 같은 계정(가입한 사람 + 명단만 있는 사람)."""
    return [u for u in store.users.where(("name", "==", name.strip())) if u.status != "disabled"]


def claim_placeholder(placeholder: User, *, phone: str, password_hash: str) -> User | None:
    """명단 계정에 가입 정보를 연결합니다. 전화번호가 이미 쓰이고 있으면 None."""
    if store.user_phones.create(phone, user_id=placeholder.id) is None:
        return None
    placeholder.phone = phone
    placeholder.password_hash = password_hash
    placeholder.status = "pending"  # 마스터 승인 후 로그인
    placeholder.unclaimed = False
    placeholder.linked_roster = True  # 기존 출석 기록과 연결된 가입
    store.users.save(placeholder)
    invalidate()
    return placeholder
