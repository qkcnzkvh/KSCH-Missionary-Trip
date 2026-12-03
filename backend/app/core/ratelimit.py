import time
from collections import deque

# 로그인 실패 제한 (서버 1대 메모리 기준. 서버를 여러 대로 늘리면 Redis 등으로 교체하세요).
#  - 5분 안에 5번 틀리면 잠시 차단
#  - 24시간 안에 15번 이상 틀리면, 이후에는 마지막 실패로부터 1시간이 지나야 다음 시도를 받습니다.
#    (비밀번호가 숫자 4자리라서, 오래 두고 하나씩 넣어 보는 방식도 막기 위함)
MAX_FAILURES = 5
WINDOW_SECONDS = 300
LONG_WINDOW_SECONDS = 24 * 3600
LONG_MAX_FAILURES = 15
LONG_LOCK_SECONDS = 3600
MAX_TRACKED = 10_000  # 서로 다른 번호를 무한히 넣어 메모리를 채우지 못하게 하는 상한

_failures: dict[str, deque[float]] = {}


def _prune(key: str) -> deque[float] | None:
    q = _failures.get(key)
    if q is None:
        return None
    cutoff = time.monotonic() - LONG_WINDOW_SECONDS
    while q and q[0] < cutoff:
        q.popleft()
    if not q:
        del _failures[key]  # 비면 키도 지워 메모리가 쌓이지 않게 함
        return None
    return q


def is_locked(key: str) -> bool:
    q = _prune(key)
    if not q:
        return False
    now = time.monotonic()
    if len(q) >= LONG_MAX_FAILURES and now - q[-1] < LONG_LOCK_SECONDS:
        return True
    recent = sum(1 for t in q if t >= now - WINDOW_SECONDS)
    return recent >= MAX_FAILURES


def record_failure(key: str) -> None:
    q = _prune(key)
    if q is None:
        if len(_failures) >= MAX_TRACKED:  # 가장 오래된 키부터 버림
            _failures.pop(next(iter(_failures)))
        q = _failures.setdefault(key, deque())
    q.append(time.monotonic())


def reset(key: str) -> None:
    _failures.pop(key, None)
