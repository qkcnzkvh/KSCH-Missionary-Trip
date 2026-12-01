import time
from collections import defaultdict, deque

# 로그인 실패 제한: 이메일 기준 5분 동안 5회 실패하면 잠시 차단.
# 서버 1대(메모리) 기준 구현입니다. 서버를 여러 대로 늘리면 Redis 등으로 교체하세요.
MAX_FAILURES = 5
WINDOW_SECONDS = 300

_failures: dict[str, deque[float]] = defaultdict(deque)


def _prune(key: str) -> deque[float]:
    q = _failures[key]
    cutoff = time.monotonic() - WINDOW_SECONDS
    while q and q[0] < cutoff:
        q.popleft()
    return q


def is_locked(key: str) -> bool:
    return len(_prune(key)) >= MAX_FAILURES


def record_failure(key: str) -> None:
    _prune(key).append(time.monotonic())


def reset(key: str) -> None:
    _failures.pop(key, None)
