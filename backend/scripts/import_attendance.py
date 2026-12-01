"""예전 출석부를 가져오는 실행 도구. 사용법 (backend 폴더 기준):

    python -m scripts.import_attendance 출석.json            # 미리 보기(아무것도 저장하지 않음)
    python -m scripts.import_attendance 출석.json --apply    # 실제로 저장

JSON 형식과 동작은 app/services/roster_import.py 를 보세요. 접속 대상(에뮬레이터/실제 Firebase)은
FIRESTORE_EMULATOR_HOST, FIREBASE_PROJECT_ID, FIREBASE_KEY_B64 환경변수가 정합니다.
"""
import json
import os
import sys

from app.db import store
from app.services.roster_import import import_attendance


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    apply = "--apply" in sys.argv
    if not args:
        sys.exit(__doc__)
    data = json.load(open(args[0], encoding="utf-8"))
    target = "에뮬레이터" if os.environ.get("FIRESTORE_EMULATOR_HOST") else "실제 Firebase"
    print(f"대상: {target} / 프로젝트 {store.client().project} / {'저장' if apply else '미리 보기'}")
    admins = sorted(store.users.where(("role", "==", "admin")), key=lambda u: u.id)
    if not admins:
        sys.exit("마스터 계정이 없습니다.")
    report = import_attendance(data, admins[0].id, dry_run=not apply)
    for k, v in report.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
