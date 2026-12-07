"""Notion 캘린더(결석 사유 적기)의 댓글을 읽어 출석부의 결석 사유(note)로 채워 넣는 도구. 사용법 (backend 폴더 기준):

    python -m scripts.import_notion_reasons                       # 미리 보기(아무것도 저장하지 않음)
    python -m scripts.import_notion_reasons --apply               # 실제로 저장
    python -m scripts.import_notion_reasons --aliases 별칭.json   # Notion 이름이 앱 이름과 다른 사람 연결

필요한 환경변수 (.env 에 직접 넣고, 값은 채팅·git 에 올리지 마세요)
    NOTION_TOKEN        Notion 통합(Integration) 토큰. 통합에 '댓글 읽기' 권한을 켜고,
                        캘린더 데이터베이스를 그 통합에 공유해야 합니다.
    NOTION_DATABASE_ID  캘린더 데이터베이스 ID (페이지 주소의 32자리 값)

이름 규칙
- 댓글 앞부분이 '이름 - 사유' 형태이고 그 이름이 앱 회원이면 그 회원의 사유로 봅니다 (대신 적어 준 경우).
- 아니면 댓글 작성자의 Notion 이름을 씁니다. 앱 회원 이름과 같으면 그대로 연결하고,
  다르면 건너뛰고 '이름 확인 필요' 로 알려 줍니다. 별칭 파일 {"별명": "홍길동"} 로 연결할 수 있습니다.
- 같은 날 같은 사람의 댓글이 여러 개면 작성 순서대로 ' / ' 로 이어 붙입니다.
- 실제 저장은 scripts.import_reasons 와 같습니다: 결석이고 사유가 비어 있는 기록에만 적고, 여러 번 실행해도 안전합니다.
"""
import json
import os
import sys

import httpx

from app.db import users as user_repo
from scripts.import_reasons import apply_reasons

# 변환·API 도구는 서버 동기화와 같은 코드를 씁니다.
from app.services.notion_sync import API, NOTION_VERSION, _paged, build_reasons, split_comment  # noqa: E402,F401


def fetch_pages(token: str, database_id: str) -> list[dict]:
    headers = {"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION}
    pages: list[dict] = []
    with httpx.Client(headers=headers, timeout=30) as client:
        cursor = None
        while True:
            body = {"page_size": 100, **({"start_cursor": cursor} if cursor else {})}
            r = client.post(f"{API}/databases/{database_id}/query", json=body)
            r.raise_for_status()
            data = r.json()
            for page in data["results"]:
                date = next(
                    (p["date"]["start"][:10] for p in page["properties"].values() if p["type"] == "date" and p["date"]),
                    None,
                )
                if not date:
                    continue
                comments = [
                    {
                        "author": (c.get("display_name") or {}).get("resolved_name"),
                        "text": "".join(t["plain_text"] for t in c["rich_text"]),
                    }
                    for c in sorted(_paged(client, "/comments", block_id=page["id"]), key=lambda c: c["created_time"])
                ]
                if comments:
                    pages.append({"date": date, "comments": comments})
            if not data.get("has_more"):
                return pages
            cursor = data["next_cursor"]


def main() -> None:
    apply = "--apply" in sys.argv
    aliases = {}
    if "--aliases" in sys.argv:
        with open(sys.argv[sys.argv.index("--aliases") + 1], encoding="utf-8") as f:
            aliases = json.load(f)
    token, db = os.environ.get("NOTION_TOKEN", ""), os.environ.get("NOTION_DATABASE_ID", "")
    if not token or not db:
        sys.exit("NOTION_TOKEN 과 NOTION_DATABASE_ID 환경변수를 설정하세요.\n\n" + __doc__)

    pages = fetch_pages(token, db)
    reasons, unknown = build_reasons(pages, known=lambda n: len(user_repo.find_by_name(n)) == 1, aliases=aliases)
    print(f"Notion 댓글이 있는 일정 {len(pages)}건 / {'저장' if apply else '미리 보기'}")
    rep = apply_reasons(reasons, dry_run=not apply)
    print(f"  updated: {rep['updated']}  unchanged: {rep['unchanged']}")
    need_name = [s for s in rep["skipped"] if "이름이" in s]
    empty = [s for s in rep["skipped"] if "출석 기록이 없음" in s]  # 출석 체크 전인 모임은 조용히 무시
    for s in rep["skipped"]:
        if s not in need_name and s not in empty:
            print("  건너뜀:", s)
    if empty:
        print(f"  (출석 기록이 비어 있어 무시한 사유 {len(empty)}건)")
    for s in unknown:
        print("  건너뜀:", s)
    if need_name:
        print("\n이름 확인 필요 (앱 회원 이름과 다름 → 별칭 파일에 추가하거나 알려 주세요):")
        for s in need_name:
            print("  ", s)


if __name__ == "__main__":
    main()
