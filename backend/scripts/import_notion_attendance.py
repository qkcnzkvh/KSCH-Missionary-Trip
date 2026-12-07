"""Notion 출석부(날짜별 '명단' 표의 출석 체크)를 앱 출석부로 옮기는 도구. 사용법 (backend 폴더 기준):

    python -m scripts.import_notion_attendance --aliases scripts/notion_aliases.json            # 미리 보기
    python -m scripts.import_notion_attendance --aliases scripts/notion_aliases.json --apply    # 실제로 저장

환경변수: NOTION_TOKEN, NOTION_ATTENDANCE_DB_ID (출석부 달력 데이터베이스 ID. 없으면 아래 기본값)
통합(Integration)을 Notion '출석부' 페이지에 연결해야 읽을 수 있습니다.

규칙
- --since(기본 2026-10-01) 이후 날짜만 봅니다.
- 그 날 명단에 출석 체크가 한 명도 없으면 아직 출석 체크 전인 '빈 출석부'로 보고 무시합니다.
- 체크한 사람은 출석, 체크 안 한 사람은 결석(결석 사유가 있으면 함께)으로 기록합니다.
- 앱에 같은 이름의 회원이 있을 때만 기록합니다. 없는 이름은 만들지 않고 '이름 확인 필요'로 알립니다 (별칭 파일로 연결).
- 앱에 그 날짜의 모임이 없으면 건너뜁니다 (모임 수가 바뀌면 출석률이 달라지므로). --create-meetings 를 주면 만듭니다.
- 이미 기록이 있는 (모임, 회원)은 건드리지 않습니다. 여러 번 실행해도 안전합니다.
"""
import datetime as dt
import json
import os
import sys

import httpx

from app.db import store
from app.db import users as user_repo
from scripts.import_notion_reasons import API, NOTION_VERSION, _paged

DEFAULT_DB = "3c719838-cb5a-809b-852c-cb7a853c5ab2"


def build_days(raw: list[dict], *, since: dt.date, aliases: dict[str, str]):
    """raw: [{'date': '2026-12-05', 'rows': [{'name','present','reason'}]}] → ({날짜: [(이름, 출석, 사유)]}, 빈 출석부 날짜들)"""
    days: dict[str, list[tuple[str, bool, str]]] = {}
    empty: list[str] = []
    for d in sorted(raw, key=lambda d: d["date"]):
        if dt.date.fromisoformat(d["date"]) < since:
            continue
        if not any(r["present"] for r in d["rows"]):
            empty.append(d["date"])
            continue
        days[d["date"]] = [(aliases.get(r["name"], r["name"]), r["present"], r["reason"]) for r in d["rows"]]
    return days, empty


def fetch_raw(token: str, db_id: str) -> list[dict]:
    headers = {"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION}
    out = []
    with httpx.Client(headers=headers, timeout=30) as c:
        rows, cur = [], None
        while True:
            r = c.post(f"{API}/databases/{db_id}/query", json={"page_size": 100, **({"start_cursor": cur} if cur else {})})
            r.raise_for_status()
            data = r.json()
            rows += data["results"]
            if not data.get("has_more"):
                break
            cur = data["next_cursor"]
        for page in rows:
            date = next((p["date"]["start"][:10] for p in page["properties"].values() if p["type"] == "date" and p["date"]), None)
            if not date:
                continue
            blocks = list(_paged(c, f"/blocks/{page['id']}/children"))
            table = next((b for b in blocks if b["type"] == "child_database"), None)
            if not table:
                continue
            members = []
            cur = None
            while True:
                r = c.post(f"{API}/databases/{table['id']}/query", json={"page_size": 100, **({"start_cursor": cur} if cur else {})})
                r.raise_for_status()
                data = r.json()
                for row in data["results"]:
                    pr = row["properties"]
                    members.append(
                        {
                            "name": "".join(t["plain_text"] for t in pr["이름"]["title"]).strip(),
                            "present": bool(pr["출석"]["checkbox"]),
                            "reason": "".join(t["plain_text"] for t in pr["결석 사유"]["rich_text"]).strip(),
                        }
                    )
                if not data.get("has_more"):
                    break
                cur = data["next_cursor"]
            out.append({"date": date, "rows": [m for m in members if m["name"]]})
    return out


def apply_days(days: dict, *, dry_run: bool, create_meetings: bool, author_id: int) -> dict:
    rep = {"records": 0, "skipped_existing": 0, "no_meeting": [], "unknown": {}, "differs": []}
    by_name: dict[str, object | None] = {}

    def member(name):
        if name not in by_name:
            found = user_repo.find_by_name(name)
            by_name[name] = found[0] if len(found) == 1 else None
        return by_name[name]

    for ymd, people in days.items():
        day = dt.date.fromisoformat(ymd)
        meetings = sorted(store.meetings.where(("date", "==", day)), key=lambda m: m.id)
        if not meetings and not create_meetings:
            rep["no_meeting"].append(ymd)
            continue
        if not meetings:
            from app.services.roster_import import _meeting_for

            meeting = None if dry_run else _meeting_for(day, author_id)[0]
        else:
            meeting = meetings[0]
        for name, present, reason in people:
            u = member(name)
            if u is None:
                rep["unknown"].setdefault(name, []).append(ymd)
                continue
            if meeting is None:  # 미리 보기에서 새로 만들 모임
                rep["records"] += 1
                continue
            key = f"{meeting.id}_{u.id}"
            old = store.attendances.get(key)
            if old is not None:
                rep["skipped_existing"] += 1
                if (old.status == "present") != present:
                    rep["differs"].append(f"{ymd} {name}: 앱 '{old.status}' / Notion '{'present' if present else 'absent'}'")
                continue
            rep["records"] += 1
            if not dry_run:
                store.attendances.put(
                    key, meeting_id=meeting.id, user_id=u.id,
                    status="present" if present else "absent",
                    note=None if present else (reason or None),
                    checked_by=author_id, checked_at=store.now(),
                )
    if not dry_run:
        from app.routers.meetings import invalidate_summary

        invalidate_summary()
    return rep


def main() -> None:
    args = sys.argv[1:]
    apply = "--apply" in args
    aliases = {}
    if "--aliases" in args:
        with open(args[args.index("--aliases") + 1], encoding="utf-8") as f:
            aliases = json.load(f)
    since = dt.date.fromisoformat(args[args.index("--since") + 1]) if "--since" in args else dt.date(2026, 10, 1)
    token, db = os.environ.get("NOTION_TOKEN", ""), os.environ.get("NOTION_ATTENDANCE_DB_ID", DEFAULT_DB)
    if not token:
        sys.exit("NOTION_TOKEN 환경변수를 설정하세요.\n\n" + __doc__)
    admins = sorted(store.users.where(("role", "==", "admin")), key=lambda u: u.id)
    if not admins:
        sys.exit("마스터 계정이 없습니다.")
    days, empty = build_days(fetch_raw(token, db), since=since, aliases=aliases)
    target = "에뮬레이터" if os.environ.get("FIRESTORE_EMULATOR_HOST") else "실제 Firebase"
    print(f"대상: {target} / {since} 이후 출석 체크된 날짜 {len(days)}일, 빈 출석부 {len(empty)}일 무시 / {'저장' if apply else '미리 보기'}")
    rep = apply_days(days, dry_run=not apply, create_meetings="--create-meetings" in args, author_id=admins[0].id)
    print(f"  새로 기록: {rep['records']}  이미 기록 있어 건너뜀: {rep['skipped_existing']}")
    if rep["no_meeting"]:
        print("  앱에 모임이 없어 건너뜀:", ", ".join(rep["no_meeting"]))
    for s in rep["differs"]:
        print("  앱과 다름(건드리지 않음):", s)
    if rep["unknown"]:
        print("\n이름 확인 필요 (앱 회원 이름과 다름 → 별칭 파일에 추가하거나 알려 주세요):")
        for n, ds in rep["unknown"].items():
            print(f"   {n}: {', '.join(ds)}")


if __name__ == "__main__":
    main()
