"""자주 묻는 질문. 개인정보 보호를 위해 아래 조건을 모두 만족하는 질문만 다른 사람에게 보여줍니다.
- 서로 다른 팀원 2명 이상이 (같은 내용으로) 물어본 질문
- 최근 30일 이내
- 숫자가 4자리 이상 이어지지 않고(전화번호 등), 60자 이하
- 전화번호 관련 질문이 아님
"""
import datetime as dt
import re

from app.db import store
from app.services.assistant_tools import PHONE_PATTERN

MIN_ASKERS = 2
WINDOW_DAYS = 30
MAX_LEN = 60
LIMIT = 5

FIXED_SUGGESTIONS = [
    "반갑습니다는 인도네시아어로 어떻게 말하나요?",
    "교육자료에 나온 주의사항을 알려줘",
    "가장 최근 모임에서 지각한 사람은 누구야?",
    "오늘 누가 안 왔어?",
]


def normalize(q: str) -> str:
    return re.sub(r"[\s\W_]+", "", q.lower())


def _shareable(q: str) -> bool:
    return len(q) <= MAX_LEN and not re.search(r"\d{4,}", q) and not PHONE_PATTERN.search(q)


def record(user_id: int, question: str) -> None:
    store.assistant_question_logs.add(
        user_id=user_id, question=question[:1000], normalized=normalize(question)[:1000], created_at=store.now()
    )


def popular() -> list[str]:
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=WINDOW_DAYS)
    groups: dict[str, dict] = {}
    for log in store.assistant_question_logs.where(("created_at", ">=", since)):
        if not log.normalized:
            continue
        g = groups.setdefault(log.normalized, {"askers": set(), "last_id": 0, "question": ""})
        g["askers"].add(log.user_id)
        if log.id > g["last_id"]:
            g["last_id"], g["question"] = log.id, log.question
    ranked = sorted(
        (g for g in groups.values() if len(g["askers"]) >= MIN_ASKERS),
        key=lambda g: (len(g["askers"]), g["last_id"]),
        reverse=True,
    )
    out: list[str] = []
    for g in ranked:
        q = g["question"]
        if _shareable(q) and q not in FIXED_SUGGESTIONS:
            out.append(q)
        if len(out) >= LIMIT:
            break
    return out
