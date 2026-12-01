"""교육자료 PDF 저장·질의. 업로드 파일은 PDF 서명을 확인하고 이름은 서버가 새로 정합니다."""
import base64
import re
import uuid
from pathlib import Path

from app.core.config import settings
from app.db import store
from app.services import gemini

MAX_PDF_BYTES = 15 * 1024 * 1024  # 파일 하나
MAX_TOTAL_BYTES = 18 * 1024 * 1024  # 한 번의 질문에 함께 보내는 PDF 총량 (Gemini 요청 한도 대비)
_NAME_RE = re.compile(r"^[0-9a-f]{32}\.pdf$")

DOC_SYSTEM = (
    "당신은 선교팀 교육자료 PDF를 읽고 질문에 답합니다. 반드시 제공된 PDF 안의 내용(텍스트, 표, 이미지·도표 포함)만 "
    "근거로 답하세요. PDF에 없는 내용은 절대 지어내지 말고 found=false 로 답하세요. "
    "answer 는 한국어로 간결하게, used_titles 에는 실제로 근거로 쓴 자료의 제목만 넣으세요."
)
DOC_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "found": {"type": "BOOLEAN"},
        "answer": {"type": "STRING"},
        "used_titles": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["found", "answer", "used_titles"],
}


def is_pdf(raw: bytes) -> bool:
    return raw[:5] == b"%PDF-" and b"%%EOF" in raw[-2048:]


def docs_dir() -> Path:
    p = Path(settings.upload_dir) / "docs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_pdf(raw: bytes) -> str:
    name = f"{uuid.uuid4().hex}.pdf"
    (docs_dir() / name).write_bytes(raw)
    return name


def pdf_path(name: str) -> Path:
    if not _NAME_RE.match(name):
        raise ValueError("invalid file name")
    return docs_dir() / name


def delete_pdf(name: str) -> None:
    try:
        pdf_path(name).unlink(missing_ok=True)
    except (ValueError, OSError):
        pass


def ask_documents(question: str) -> dict:
    """등록된 PDF 를 근거로 답합니다. 총량 한도 안에서 최신 자료부터 사용합니다."""
    docs = sorted(store.assistant_documents.where(), key=lambda d: (d.created_at, d.id), reverse=True)
    if not docs:
        return {"found": False, "message": "등록된 교육자료가 없습니다."}

    parts: list[dict] = []
    total = 0
    for d in docs:
        if total + d.size_bytes > MAX_TOTAL_BYTES:
            continue
        try:
            raw = pdf_path(d.file_name).read_bytes()
        except (OSError, ValueError):
            continue
        total += len(raw)
        parts.append({"text": f"[교육자료: {d.title}]"})
        parts.append({"inlineData": {"mimeType": "application/pdf", "data": base64.b64encode(raw).decode()}})
    if not parts:
        return {"found": False, "message": "읽을 수 있는 교육자료가 없습니다."}
    parts.append({"text": f"질문: {question}"})

    try:
        result = gemini.generate_json(parts, DOC_SYSTEM, DOC_SCHEMA)
    except gemini.GeminiError:
        raise
    titles = {d.title for d in docs}
    used = [t for t in result.get("used_titles", []) if t in titles]  # 존재하지 않는 자료명은 버림
    if not result.get("found") or not used:
        return {"found": False, "message": "등록된 교육자료에서 해당 내용을 찾을 수 없습니다."}
    return {"found": True, "answer": result.get("answer", ""), "used_titles": used}
