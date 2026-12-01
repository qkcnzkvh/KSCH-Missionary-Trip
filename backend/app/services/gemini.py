"""Gemini API 호출. 키와 모델명은 환경변수에서만 읽고, 오류는 GeminiError 로 정리합니다."""
import json
import time
from collections.abc import Callable

import httpx

from app.core.config import settings

_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_TOOL_ROUNDS = 4


class GeminiError(Exception):
    """사용자에게 보여줘도 되는 메시지와 HTTP 상태 코드를 담습니다."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _raise_for_status(code: int, text: str) -> None:
    if code == 429:
        raise GeminiError("요청이 많아 잠시 쉬고 있습니다. 잠시 후 다시 시도해 주세요.", 429)
    if code in (400, 401, 403, 404):
        # 키 오류·모델명 오류 등은 운영자가 고쳐야 하므로 상세 내용은 서버 로그에만 남깁니다.
        print(f"[gemini] {code}: {text[:300]}")
        raise GeminiError("AI 도우미 설정에 문제가 있습니다. 관리자에게 문의하세요.", 503)
    if code >= 500:
        print(f"[gemini] {code}: {text[:300]}")
        raise GeminiError("AI 서비스가 일시적으로 불안정합니다. 잠시 후 다시 시도해 주세요.", 502)


def _call(body: dict) -> dict:
    if not settings.gemini_api_key:
        raise GeminiError("AI 도우미가 아직 설정되지 않았습니다. 관리자에게 문의하세요.", 503)

    try:
        # 키는 헤더로 보냅니다 (URL 에 넣으면 로그에 남을 수 있음).
        for _ in range(2):
            r = httpx.post(
                _URL.format(model=settings.gemini_model),
                json=body,
                headers={"x-goog-api-key": settings.gemini_api_key},
                timeout=settings.gemini_timeout_seconds,
            )
            if r.status_code != 503:  # 일시적 과부하(503)만 한 번 더 시도
                break
            time.sleep(1.5)
    except httpx.TimeoutException:
        raise GeminiError("응답이 너무 오래 걸립니다. 잠시 후 다시 시도해 주세요.", 504)
    except httpx.HTTPError:
        raise GeminiError("AI 서비스에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.", 502)

    _raise_for_status(r.status_code, r.text)
    try:
        return r.json()
    except ValueError:
        raise GeminiError("답변을 만들지 못했습니다. 질문을 바꿔 다시 시도해 주세요.", 502)


def _parts(data: dict) -> list[dict]:
    try:
        return data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        return []


def _text(parts: list[dict]) -> str:
    return "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()


def generate(prompt: str, system: str | None = None) -> str:
    body: dict = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    text = _text(_parts(_call(body)))
    if not text:
        raise GeminiError("답변을 만들지 못했습니다. 질문을 바꿔 다시 시도해 주세요.", 502)
    return text


def generate_json(parts: list[dict], system: str, schema: dict) -> dict:
    """구조화(JSON) 답변을 받습니다. PDF 같은 파일 파트도 parts 에 넣을 수 있습니다."""
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema},
    }
    text = _text(_parts(_call(body)))
    try:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError
        return data
    except ValueError:
        raise GeminiError("답변을 만들지 못했습니다. 질문을 바꿔 다시 시도해 주세요.", 502)


def generate_with_tools(
    prompt: str,
    system: str,
    declarations: list[dict],
    run_tool: Callable[[str, dict], dict],
) -> str:
    """모델이 도구(함수)를 요청하면 서버가 실행해 결과만 돌려주는 방식입니다.

    도구는 서버 코드이므로 권한 검사와 반환 항목을 서버가 통제합니다. 모델은 도구가
    돌려준 값 밖의 정보(예: 전화번호)에는 접근할 수 없습니다.
    """
    contents: list[dict] = [{"role": "user", "parts": [{"text": prompt}]}]
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "tools": [{"functionDeclarations": declarations}],
    }
    for _ in range(MAX_TOOL_ROUNDS):
        parts = _parts(_call({**body, "contents": contents}))
        calls = [p["functionCall"] for p in parts if "functionCall" in p]
        if not calls:
            text = _text(parts)
            if not text:
                raise GeminiError("답변을 만들지 못했습니다. 질문을 바꿔 다시 시도해 주세요.", 502)
            return text
        contents.append({"role": "model", "parts": parts})
        results = [
            {"functionResponse": {"name": c["name"], "response": run_tool(c["name"], c.get("args") or {})}}
            for c in calls
        ]
        contents.append({"role": "user", "parts": results})
    raise GeminiError("질문을 처리하지 못했습니다. 질문을 더 구체적으로 바꿔 주세요.", 502)


def _stream_call(body: dict):
    """streamGenerateContent(SSE) 응답을 조각(dict)으로 하나씩 돌려줍니다."""
    if not settings.gemini_api_key:
        raise GeminiError("AI 도우미가 아직 설정되지 않았습니다. 관리자에게 문의하세요.", 503)
    url = _URL.format(model=settings.gemini_model).replace(":generateContent", ":streamGenerateContent") + "?alt=sse"
    headers = {"x-goog-api-key": settings.gemini_api_key}
    try:
        for attempt in range(2):
            with httpx.stream("POST", url, json=body, headers=headers, timeout=settings.gemini_timeout_seconds) as r:
                if r.status_code == 503 and attempt == 0:  # 일시적 과부하는 한 번 더 시도 (아직 받은 내용 없음)
                    r.read()
                    time.sleep(1.5)
                    continue
                if r.status_code != 200:
                    r.read()
                    _raise_for_status(r.status_code, r.text)
                    raise GeminiError("답변을 만들지 못했습니다. 질문을 바꿔 다시 시도해 주세요.", 502)
                for line in r.iter_lines():
                    if line.startswith("data:"):
                        try:
                            yield json.loads(line[5:].strip())
                        except ValueError:
                            continue
                return
    except httpx.TimeoutException:
        raise GeminiError("응답이 너무 오래 걸립니다. 잠시 후 다시 시도해 주세요.", 504)
    except httpx.HTTPError:
        raise GeminiError("AI 서비스에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.", 502)


def generate_with_tools_stream(
    prompt: str,
    system: str,
    declarations: list[dict],
    run_tool: Callable[[str, dict], dict],
):
    """generate_with_tools 와 같지만 답변 글자를 생성되는 대로 조금씩 돌려줍니다(yield).
    도구 호출 단계는 서버에서 처리하고, 최종 답변만 스트리밍합니다."""
    contents: list[dict] = [{"role": "user", "parts": [{"text": prompt}]}]
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "tools": [{"functionDeclarations": declarations}],
    }
    produced = False
    for _ in range(MAX_TOOL_ROUNDS):
        all_parts: list[dict] = []
        for chunk in _stream_call({**body, "contents": contents}):
            parts = _parts(chunk)
            all_parts.extend(parts)
            if any("functionCall" in p for p in parts):
                continue
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            if text:
                produced = True
                yield text
        calls = [p["functionCall"] for p in all_parts if "functionCall" in p]
        if not calls:
            if not produced:
                raise GeminiError("답변을 만들지 못했습니다. 질문을 바꿔 다시 시도해 주세요.", 502)
            return
        contents.append({"role": "model", "parts": all_parts})
        results = [
            {"functionResponse": {"name": c["name"], "response": run_tool(c["name"], c.get("args") or {})}}
            for c in calls
        ]
        contents.append({"role": "user", "parts": results})
    raise GeminiError("질문을 처리하지 못했습니다. 질문을 더 구체적으로 바꿔 주세요.", 502)
