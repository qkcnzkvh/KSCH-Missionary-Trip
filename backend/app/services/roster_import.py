"""예전 출석부(노션 등)를 옮겨 오는 도구.

입력 형식:
  {"names": ["김가나", ...],                               # 명단 전체
   "dates": {"2026-11-01": {"present": ["김가나", ...],      # 출석한 사람
                             "reasons": {"이다라": "사유"}}}}  # 결석 사유 (출석 체크가 없는 사람)

- 모임이 없으면 만들고(토요일 11:00 / 주일 16:30, 장소 유년부실), 이미 있으면 그대로 씁니다.
- 이름이 같은 가입 회원이 있으면 그 계정에, 없으면 '가입 전 명단'(전화번호 없음)을 만들어 출석을 기록합니다.
  나중에 같은 이름으로 가입하면 auth.signup 이 그 명단에 연결합니다.
- 출석 체크에 없는 사람은 결석으로 기록하고, 사유가 있으면 함께 남깁니다.
- 여러 번 실행해도 안전합니다. 이미 기록이 있는 (모임, 사람)은 건드리지 않습니다.
"""
import datetime as dt

from app.db import store
from app.db import users as user_repo


def _meeting_for(day: dt.date, author_id: int):
    existing = [m for m in store.meetings.where(("date", "==", day))]
    if existing:
        return sorted(existing, key=lambda m: m.id)[0], False
    if day.weekday() == 5:
        title, start = "토요 선교팀 모임", dt.time(11, 0)
    else:
        title, start = "주일 선교팀 모임", dt.time(16, 30)
    m = store.meetings.add(
        title=title, date=day, start_time=start, location="유년부실", description=None,
        created_by=author_id, created_at=store.now(),
    )
    return m, True


def import_attendance(data: dict, author_id: int, *, dry_run: bool = False) -> dict:
    report = {"meetings_created": 0, "placeholders_created": 0, "linked_existing": 0, "records": 0, "skipped": 0, "problems": []}

    # 1. 명단: 이름 → 계정
    by_name: dict[str, object] = {}
    for name in data["names"]:
        same = user_repo.find_by_name(name)
        if len(same) > 1:
            report["problems"].append(f"이름이 겹치는 계정이 여러 개라 건너뜀: {name}")
            continue
        if same:
            by_name[name] = same[0]
            report["linked_existing"] += 1
        else:
            report["placeholders_created"] += 1
            by_name[name] = None if dry_run else user_repo.create_placeholder(name)

    # 2. 모임·출석
    for ymd, day_data in sorted(data["dates"].items()):
        day = dt.date.fromisoformat(ymd)
        present, reasons = set(day_data["present"]), day_data.get("reasons", {})
        unknown = (present | set(reasons)) - set(data["names"])
        if unknown:
            report["problems"].append(f"{ymd}: 명단에 없는 이름 {sorted(unknown)}")
        if dry_run:
            report["meetings_created"] += 0 if store.meetings.where(("date", "==", day)) else 1
            continue
        meeting, created = _meeting_for(day, author_id)
        report["meetings_created"] += int(created)
        for name, user in by_name.items():
            if user is None:
                continue
            key = f"{meeting.id}_{user.id}"
            if store.attendances.get(key) is not None:
                report["skipped"] += 1
                continue
            is_present = name in present
            store.attendances.put(
                key, meeting_id=meeting.id, user_id=user.id,
                status="present" if is_present else "absent",
                note=None if is_present else (reasons.get(name) or None),
                checked_by=author_id, checked_at=store.now(),
            )
            report["records"] += 1
    from app.routers.meetings import invalidate_summary  # 출석 현황 기억값 비우기 (순환 import 피하려고 여기서 불러옴)

    invalidate_summary()
    return report
