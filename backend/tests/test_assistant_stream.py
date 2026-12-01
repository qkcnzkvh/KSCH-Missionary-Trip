"""스트리밍 응답 테스트. Gemini 는 호출하지 않고 가짜 조각으로 조립 로직과 이벤트 형식을 검증합니다."""
import json

from app.services import gemini
from tests.conftest import API, new_client


def _fake_stream(rounds):
    it = iter(rounds)
    return lambda body: iter(next(it))


def _chunk(*parts):
    return {"candidates": [{"content": {"parts": list(parts)}}]}


def test_text_arrives_in_pieces(monkeypatch):
    monkeypatch.setattr(gemini, "_stream_call", _fake_stream([[_chunk({"text": "안"}), _chunk({"text": "녕"}), _chunk({"text": "하세요"})]]))
    pieces = list(gemini.generate_with_tools_stream("q", "s", [], lambda n, a: {}))
    assert pieces == ["안", "녕", "하세요"]


def test_tool_round_then_streamed_answer(monkeypatch):
    call = {"functionCall": {"name": "find_member", "args": {"name": "x"}}}
    monkeypatch.setattr(gemini, "_stream_call", _fake_stream([[_chunk(call)], [_chunk({"text": "결과"}), _chunk({"text": "입니다"})]]))
    used = []
    pieces = list(gemini.generate_with_tools_stream("q", "s", [], lambda n, a: used.append((n, a)) or {"ok": 1}))
    assert used == [("find_member", {"name": "x"})] and "".join(pieces) == "결과입니다"


def test_empty_answer_is_error(monkeypatch):
    monkeypatch.setattr(gemini, "_stream_call", _fake_stream([[_chunk({"text": "", "thought": True})]]))
    try:
        list(gemini.generate_with_tools_stream("q", "s", [], lambda n, a: {}))
        raise AssertionError("오류가 나야 함")
    except gemini.GeminiError as e:
        assert e.status_code == 502


def test_endpoint_requires_login_and_blocks_phone(make_member):
    assert new_client().post(f"{API}/assistant/chat/stream", json={"message": "안녕"}).status_code == 401
    m = make_member()
    r = m.post(f"{API}/assistant/chat/stream", json={"message": "홍길동 전화번호 알려줘"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = [json.loads(l[5:]) for l in r.text.splitlines() if l.startswith("data:")]
    assert "전화번호" in events[0]["delta"] and events[-1] == {"done": True, "sources": []}
