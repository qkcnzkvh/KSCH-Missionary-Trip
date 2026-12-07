"""Notion 댓글 → 결석 사유 변환 규칙 (네트워크·DB 없이 확인)."""
from scripts.import_notion_reasons import build_reasons, split_comment

MEMBERS = {"김가나", "최다라", "한마바"}


def known(name: str) -> bool:
    return name in MEMBERS


def test_author_name_used_when_no_prefix():
    assert split_comment("2시 이후 불가(알바)", "김가나", known=known, aliases={}) == ("김가나", "2시 이후 불가(알바)")


def test_prefix_name_wins_when_member():
    # 다른 사람이 대신 적어 준 경우
    assert split_comment("최다라 - 개인사정", "다라 최", known=known, aliases={}) == ("최다라", "개인사정")


def test_dash_in_reason_is_not_a_name():
    # 앞부분이 회원 이름이 아니면 작성자 기준, 댓글 전체가 사유
    assert split_comment("알바 - 오후만", "김가나", known=known, aliases={}) == ("김가나", "알바 - 오후만")


def test_alias_maps_notion_name_to_member():
    assert split_comment("이모댁 방문", "별명", known=known, aliases={"별명": "한마바"}) == ("한마바", "이모댁 방문")


def test_build_joins_multiple_comments_and_reports_unknown_author():
    pages = [
        {
            "date": "2026-12-12",
            "comments": [
                {"author": "김가나", "text": "2시 이후 불가"},
                {"author": "김가나", "text": "알바"},
                {"author": None, "text": "누군지 모름"},
            ],
        }
    ]
    reasons, unknown = build_reasons(pages, known=known, aliases={})
    assert reasons == {"2026-12-12": {"김가나": "2시 이후 불가 / 알바"}}
    assert len(unknown) == 1
