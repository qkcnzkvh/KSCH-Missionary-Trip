"""Notion 캘린더(결석 사유 적기)의 댓글을 앞으로 열릴 모임의 '불참 사유 제출'로 옮깁니다.

- 오늘부터 NOTION_SYNC_UNTIL 까지의 일정만 읽습니다. 지난 날짜는 다시 보지 않습니다.
- 모임 날짜가 지나기 전에는 실행할 때마다 다시 확인해서, Notion 에서 고친 댓글을 이 서비스가 만든 불참 사유에 반영합니다.
- 이 서비스가 만든 것(source="notion")이고 아직 관리자가 확인하지 않은(status="submitted") 것만 고칩니다.
  팀원이 앱에서 직접 낸 불참이나 이미 확인된 불참은 건드리지 않습니다.
- 한 사람이 같은 날 댓글을 여러 개 달면 작성 순서대로 ' / ' 로 이어 붙입니다.
- 앱 회원 이름과 같으면 그대로 연결하고, 다르면 건너뛰어 '이름 확인 필요'로 알립니다 (별칭 파일 scripts/notion_aliases.json).
"""
import datetime as dt
import json
import re
from pathlib import Path
from typing import Callable

import httpx

from app.core.config import settings
from app.db import store
from app.db import users as user_repo

NOTION_VERSION = "2022-06-28"
API = "https://api.notion.com/v1"
MAX_REASON = 500  # 불참 사유 최대 글자 수 (schemas.absence.Reason 과 같음)
_PREFIX = re.compile(r"^\s*([^-–—:：\n]{1,30}?)\s*[-–—:：]\s*(.+)$", re.S)
ALIASES_PATH = Path(__file__).resolve().parents[2] / "scripts" / "notion_aliases.json"


def load_aliases() -> dict[str, str]:
    """NOTION_ALIASES_JSON 환경변수가 있으면 그것을, 없으면 scripts/notion_aliases.json (git 에 올리지 않는 로컬 파일)을 읽습니다."""
    if settings.notion_aliases_json.strip():
        return json.loads(settings.notion_aliases_json)
    try:
        return json.loads(ALIASES_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


# ---------- 댓글 → (이름, 사유) ----------
def split_comment(text: str, author: str | None, *, known: Callable[[str], bool], aliases: dict[str, str]):
    """댓글 한 건 → (회원 이름, 사유). 이름을 알 수 없으면 (None, 본문)."""
    text = text.strip()
    m = _PREFIX.match(text)
    if m:
        who = aliases.get(m.group(1).strip(), m.group(1).strip())
        if known(who):
            return who, m.group(2).strip()
    if author:
        return aliases.get(author, author), text
    return None, text


def build_reasons(pages: list[dict], *, known: Callable[[str], bool], aliases: dict[str, str]):
    """pages: [{'date': '2026-12-12', 'comments': [{'author': '김현지', 'text': '...'}]}]
    → ({날짜: {이름: 사유}}, 작성자를 알 수 없어 건너뛴 댓글 목록)"""
    out: dict[str, dict[str, list[str]]] = {}
    unknown: list[str] = []
    for p in pages:
        for c in p["comments"]:
            who, reason = split_comment(c["text"], c.get("author"), known=known, aliases=aliases)
            if not who or not reason:
                unknown.append(f"{p['date']}: 작성자를 알 수 없음 ({c['text'][:30]})")
                continue
            out.setdefault(p["date"], {}).setdefault(who, []).append(reason)
    return {d: {n: " / ".join(rs) for n, rs in people.items()} for d, people in out.items()}, unknown


# ---------- Notion API ----------
def _get(client: httpx.Client, path: str, **params):
    r = client.get(f"{API}{path}", params=params)
    r.raise_for_status()
    return r.json()


def _paged(client: httpx.Client, path: str, **params):
    cursor = None
    while True:
        data = _get(client, path, **params, **({"start_cursor": cursor} if cursor else {}))
        yield from data["results"]
        if not data.get("has_more"):
            return
        cursor = data["next_cursor"]


def fetch_upcoming(token: str, database_id: str, start: dt.date, end: dt.date) -> list[dict]:
    """start~end 사이 일정 중 댓글이 있는 것만. 댓글 작성자는 댓글에 들어 있는 표시 이름."""
    headers = {"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION}
    pages: list[dict] = []
    with httpx.Client(headers=headers, timeout=30) as client:
        schema = _get(client, f"/databases/{database_id}")
        date_prop = next(name for name, p in schema["properties"].items() if p["type"] == "date")
        cursor = None
        while True:
            body = {
                "page_size": 100,
                "filter": {
                    "and": [
                        {"property": date_prop, "date": {"on_or_after": start.isoformat()}},
                        {"property": date_prop, "date": {"on_or_before": end.isoformat()}},
                    ]
                },
                **({"start_cursor": cursor} if cursor else {}),
            }
            r = client.post(f"{API}/databases/{database_id}/query", json=body)
            r.raise_for_status()
            data = r.json()
            for page in data["results"]:
                d = page["properties"][date_prop]["date"]
                if not d:
                    continue
                comments = [
                    {
                        "author": (c.get("display_name") or {}).get("resolved_name"),
                        "text": "".join(t["plain_text"] for t in c["rich_text"]),
                    }
                    for c in sorted(_paged(client, "/comments", block_id=page["id"]), key=lambda c: c["created_time"])
                ]
                if comments:
                    pages.append({"date": d["start"][:10], "comments": comments})
            if not data.get("has_more"):
                return pages
            cursor = data["next_cursor"]


# ---------- 앱에 반영 ----------
def sync_upcoming(pages: list[dict], *, today: dt.date, aliases: dict[str, str], dry_run: bool = False) -> dict:
    from app.routers.meetings import invalidate_summary  # 순환 import 를 피하려고 여기서 불러옴

    rep = {"created": 0, "updated": 0, "unchanged": 0, "kept_existing": 0, "unknown": [], "skipped": []}

    def one(name: str):
        found = user_repo.find_by_name(name)
        return found[0] if len(found) == 1 else None

    reasons, unknown = build_reasons(pages, known=lambda n: one(n) is not None, aliases=aliases)
    rep["unknown"].extend(unknown)
    for ymd, people in sorted(reasons.items()):
        day = dt.date.fromisoformat(ymd)
        if day < today:
            continue
        for name, reason in people.items():
            reason = reason[:MAX_REASON]
            user = one(name)
            if user is None:
                rep["unknown"].append(f"{ymd} {name}: 앱 회원 이름과 다름")
                continue
            mine = store.absences.where(("user_id", "==", user.id), ("absence_date", "==", day))
            if mine:
                a = mine[0]
                if getattr(a, "source", None) != "notion" or a.status != "submitted":
                    rep["kept_existing"] += 1  # 팀원이 직접 냈거나 이미 확인됨
                elif a.reason == reason:
                    rep["unchanged"] += 1
                else:
                    rep["updated"] += 1
                    if not dry_run:
                        store.absences.update(a.id, reason=reason, notion_unseen=True, notion_changed_at=store.now())
                continue
            rep["created"] += 1
            if dry_run:
                continue
            if store.absence_keys.create(f"{user.id}_{ymd}", user_id=user.id) is None:
                rep["created"] -= 1
                rep["skipped"].append(f"{ymd} {name}: 같은 날짜 제출이 동시에 만들어짐")
                continue
            same_day = sorted(store.meetings.where(("date", "==", day)), key=lambda m: (m.start_time, m.id))
            store.absences.add(
                user_id=user.id,
                meeting_id=same_day[0].id if same_day else None,
                absence_date=day,
                reason=reason,
                status="submitted",
                confirmed_by=None,
                confirmed_at=None,
                created_at=store.now(),
                source="notion",
                notion_unseen=True,  # 관리자가 불참 확인 화면에서 볼 때까지 '새 알림'
                notion_changed_at=store.now(),
            )
    if not dry_run and (rep["created"] or rep["updated"]):
        invalidate_summary()
    return rep
