"""AI 도우미가 사용할 수 있는 조회 도구.

권한은 모델이 아니라 이 파일(서버 코드)이 정합니다.
- 전화번호: 어떤 도구도 반환하지 않습니다 (관리자 포함).
- 불참·지각 사유: 로그인한 모든 사용자에게 반환합니다.
"""
import datetime as dt
import re

from app.core.clock import today
from app.db import store
from app.db import users as user_repo
from app.db.users import User
from app.services import documents

STATUS_KO = {"present": "출석", "late": "지각", "absent": "결석"}
ROLE_KO = {"admin": "마스터", "manager": "중간 관리자", "member": "팀원"}

# 질문 단계에서 먼저 걸러내는 패턴 (모델을 거치지 않고 서버가 바로 거절)
PHONE_PATTERN = re.compile(r"전화|연락처|핸드폰|휴대폰|휴대전화|폰\s*번호|\b01[0-9][\s-]?\d{3,4}")

PHONE_REFUSAL = "개인정보 보호를 위해 AI 도우미에서는 전화번호를 알려드릴 수 없습니다."

DECLARATIONS = [
    {
        "name": "find_member",
        "description": "이름으로 선교팀 팀원을 찾습니다. 이름과 역할만 돌려줍니다.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"name": {"type": "STRING", "description": "찾을 이름(일부 가능)"}},
            "required": ["name"],
        },
    },
    {
        "name": "ask_education_documents",
        "description": (
            "관리자가 올린 교육자료 PDF에서 답을 찾습니다. 날씨·기후, 지역 정보, 주의사항, 준비물 등 "
            "교육자료에 있을 법한 질문에 사용합니다. 결과에 found=false 면 자료에 없다고 답하세요."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {"question": {"type": "STRING", "description": "교육자료에 물어볼 질문"}},
            "required": ["question"],
        },
    },
    {
        "name": "get_attendance",
        "description": (
            "모임 출석 현황(출석·지각·결석·미기록)을 조회합니다. date 를 생략하면 오늘 모임, "
            "오늘 모임이 없으면 가장 최근에 열린 모임을 조회합니다."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "date": {"type": "STRING", "description": "YYYY-MM-DD (선택)"},
                "name": {"type": "STRING", "description": "특정 팀원만 볼 때 이름(선택)"},
            },
        },
    },
]


def find_member(name: str) -> dict:
    name = (name or "").strip()
    if not name:
        return {"error": "이름이 비어 있습니다."}
    found = [{"name": u.name, "role": ROLE_KO.get(u.role, "팀원")} for u in user_repo.active_members() if name in u.name]
    return {"members": found} if found else {"members": [], "message": "해당 이름의 팀원을 찾지 못했습니다."}


def _meetings_on(day: dt.date) -> list:
    return sorted(store.meetings.where(("date", "==", day)), key=lambda m: (m.start_time, m.id))


def get_attendance(user: User, date: str | None = None, name: str | None = None) -> dict:
    if date:
        try:
            day = dt.date.fromisoformat(date)
        except ValueError:
            return {"error": "날짜 형식이 올바르지 않습니다. YYYY-MM-DD 로 입력하세요."}
        meetings = _meetings_on(day)
    else:
        day = today()
        meetings = _meetings_on(day)
        if not meetings:
            last = store.meetings.where(("date", "<", day), order="date", desc=True, limit=1)
            if last:
                day = last[0].date
                meetings = _meetings_on(day)
    if not meetings:
        return {"message": "해당 날짜의 모임이 없습니다."}

    members = [u for u in user_repo.active_members() if not name or name.strip() in u.name]
    if not members:
        return {"message": "해당 이름의 팀원을 찾지 못했습니다."}
    absences = {a.user_id: a.reason for a in store.absences.where(("absence_date", "==", day))}

    out = []
    for m in meetings:
        records = {a.user_id: a for a in store.attendances.where(("meeting_id", "==", m.id))}
        rows = []
        for u in members:
            rec = records.get(u.id)
            # 기록이 없고 그 날짜에 불참 사유를 제출했다면 결석으로 처리 (출석부와 같은 규칙)
            row = {"name": u.name, "status": STATUS_KO[rec.status] if rec else ("결석" if u.id in absences else "미기록")}
            row["attendance_note"] = rec.note if rec and rec.note else None
            row["submitted_absence_reason"] = absences.get(u.id)
            rows.append(row)
        out.append({"meeting": m.title, "date": m.date.isoformat(), "records": rows})
    return {"meetings": out}


def run_tool(user: User, name: str, args: dict, used: list[str]) -> dict:
    if name == "find_member":
        used.append("팀원 명단")
        return find_member(str(args.get("name", "")))
    if name == "get_attendance":
        used.append("출석 기록")
        return get_attendance(user, args.get("date"), args.get("name"))
    if name == "ask_education_documents":
        result = documents.ask_documents(str(args.get("question", "")))
        if result.get("found"):
            used.extend(f"교육자료: {t}" for t in result["used_titles"])
        return result
    return {"error": "알 수 없는 도구입니다."}
