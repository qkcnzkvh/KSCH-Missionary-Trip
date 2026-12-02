"""이미 기록된 결석에 사유(note)만 채워 넣는 도구. 사용법 (backend 폴더 기준):

    python -m scripts.import_reasons 사유.json            # 미리 보기(아무것도 저장하지 않음)
    python -m scripts.import_reasons 사유.json --apply    # 실제로 저장
    ... | python -m scripts.import_reasons -              # 파일 대신 표준입력

JSON 형식: {"2026-01-03": {"홍길동": "가족 행사"}, "2026-01-04": {"김가나": "출장"}}

- 그 날짜의 모임에서 이름이 같은 회원(가입 전 명단 포함)의 기록을 찾습니다.
- 결석이고 사유가 비어 있는 기록에만 사유를 적습니다. 이미 사유가 있거나 출석으로 기록된 사람은 건드리지 않고 알려 줍니다.
- 여러 번 실행해도 안전합니다.
"""
import datetime as dt
import json
import os
import sys

from app.db import store
from app.db import users as user_repo


def apply_reasons(data: dict, *, dry_run: bool) -> dict:
    rep = {"updated": 0, "unchanged": 0, "skipped": []}
    for ymd, people in sorted(data.items()):
        day = dt.date.fromisoformat(ymd)
        meetings = sorted(store.meetings.where(("date", "==", day)), key=lambda m: m.id)
        if not meetings:
            rep["skipped"].append(f"{ymd}: 그 날짜의 모임이 없음")
            continue
        for name, reason in people.items():
            users = user_repo.find_by_name(name)
            if len(users) != 1:
                rep["skipped"].append(f"{ymd} {name}: 이름이 {'없음' if not users else '여러 명'}")
                continue
            done = False
            for m in meetings:
                a = store.attendances.get(f"{m.id}_{users[0].id}")
                if a is None:
                    continue
                if a.status != "absent":
                    rep["skipped"].append(f"{ymd} {name}: 이미 '{a.status}'로 기록되어 있어 건드리지 않음")
                elif a.note:
                    rep["unchanged"] += 1
                    rep["skipped"].append(f"{ymd} {name}: 이미 사유가 있음 ({a.note})")
                else:
                    print(f"  {ymd} {name}: 결석 → 사유 '{reason}'")
                    if not dry_run:
                        store.attendances.update(a.id, note=reason)
                    rep["updated"] += 1
                done = True
                break
            if not done:
                rep["skipped"].append(f"{ymd} {name}: 출석 기록이 없음")
    return rep


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--") or a == "-"]
    apply = "--apply" in sys.argv
    if not args:
        sys.exit(__doc__)
    raw = sys.stdin.read() if args[0] == "-" else open(args[0], encoding="utf-8").read()
    target = "에뮬레이터" if os.environ.get("FIRESTORE_EMULATOR_HOST") else "실제 Firebase"
    print(f"대상: {target} / 프로젝트 {store.client().project} / {'저장' if apply else '미리 보기'}")
    rep = apply_reasons(json.loads(raw), dry_run=not apply)
    print(f"  updated: {rep['updated']}  unchanged: {rep['unchanged']}")
    for s in rep["skipped"]:
        print("  건너뜀:", s)


if __name__ == "__main__":
    main()
