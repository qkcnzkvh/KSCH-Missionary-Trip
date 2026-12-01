import datetime as dt
import json

from fastapi.responses import StreamingResponse
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field

from app.core.clock import today
from app.core.deps import get_current_user, require_staff
from app.db import store
from app.db.users import User
from app.services import assistant_tools as tools
from app.services import documents, popular_questions
from app.services import gemini

router = APIRouter(prefix="/assistant", tags=["assistant"])
admin_router = APIRouter(
    prefix="/admin/assistant", tags=["admin"], dependencies=[Depends(require_staff)]
)

SYSTEM_PROMPT = (
    "당신은 교회 선교팀의 AI 도우미입니다. 한국어로 짧고 친절하게 답합니다. 오늘은 {today} 입니다.\n"
    "- 팀원·출석 질문은 반드시 도구를 호출해 얻은 결과만 근거로 답하세요. 도구 결과에 없는 내용은 추측하지 말고 "
    "'확인할 수 없습니다'라고 답하세요.\n"
    "- 날씨·지역·주의사항 등 교육자료성 질문은 ask_education_documents 도구로 찾고, 결과에 없으면 "
    "'교육자료에서 확인할 수 없습니다'라고만 답하세요. 상식이나 추측으로 보충하지 마세요.\n"
    "- 전화번호·연락처는 어떤 경우에도 알려주지 않습니다.\n"
    "- 사유(불참·지각 이유)가 도구 결과에 없으면 '등록된 사유가 없습니다'라고 하고, 이유를 짐작해서 말하지 마세요.\n"
    "- 출석 상태가 '미기록'인 사람은 출석 여부가 아직 기록되지 않은 것이며 결석이 아닙니다."
)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class ChatOut(BaseModel):
    answer: str
    sources: list[str] = []


@router.post("/chat", response_model=ChatOut)
def chat(data: ChatIn, user: User = Depends(get_current_user)):
    """로그인한 사용자만 사용할 수 있습니다. 권한은 서버가 검사하며 모델에 맡기지 않습니다."""
    message = data.message.strip()
    if not message:
        raise HTTPException(422, "질문을 입력해 주세요.")

    # 1차: 모델을 거치지 않고 서버가 바로 거절
    if tools.PHONE_PATTERN.search(message):
        return ChatOut(answer=tools.PHONE_REFUSAL)

    # 2차: 도구 자체가 전화번호를 반환하지 않습니다
    used: list[str] = []
    try:
        answer = gemini.generate_with_tools(
            message,
            SYSTEM_PROMPT.format(today=today().isoformat()),
            tools.DECLARATIONS,
            lambda name, args: tools.run_tool(user, name, args, used),
        )
    except gemini.GeminiError as e:
        raise HTTPException(e.status_code, e.message)
    popular_questions.record(user.id, message)  # 답변이 나간 질문만 기록
    return ChatOut(answer=answer, sources=list(dict.fromkeys(used)))


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post("/chat/stream")
def chat_stream(data: ChatIn, user: User = Depends(get_current_user)):
    """답변을 생성되는 대로 흘려보냅니다(SSE). 권한 검사는 /chat 과 같습니다.
    이벤트: {"delta": "글자"} … 마지막에 {"done": true, "sources": [...]} 또는 {"error": "메시지"}"""
    message = data.message.strip()
    if not message:
        raise HTTPException(422, "질문을 입력해 주세요.")
    user_id = user.id
    current = user

    def events():
        if tools.PHONE_PATTERN.search(message):  # 1차: 모델을 거치지 않고 서버가 바로 거절
            yield _sse({"delta": tools.PHONE_REFUSAL})
            yield _sse({"done": True, "sources": []})
            return
        used: list[str] = []
        got_text = False
        try:
            for piece in gemini.generate_with_tools_stream(
                message,
                SYSTEM_PROMPT.format(today=today().isoformat()),
                tools.DECLARATIONS,
                lambda name, args: tools.run_tool(current, name, args, used),
            ):
                got_text = True
                yield _sse({"delta": piece})
        except gemini.GeminiError as e:
            yield _sse({"error": e.message})
            return
        if got_text:
            popular_questions.record(user_id, message)
        yield _sse({"done": True, "sources": list(dict.fromkeys(used))})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


class Suggestions(BaseModel):
    fixed: list[str]
    popular: list[str]


@router.get("/suggestions", response_model=Suggestions)
def suggestions(user: User = Depends(get_current_user)):
    """추천 질문(고정)과, 팀원 2명 이상이 물어본 자주 묻는 질문."""
    return Suggestions(fixed=popular_questions.FIXED_SUGGESTIONS, popular=popular_questions.popular())


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    size_bytes: int
    created_at: dt.datetime


@admin_router.get("/documents", response_model=list[DocumentOut])
def list_documents():
    return sorted(store.assistant_documents.where(), key=lambda d: (d.created_at, d.id), reverse=True)


@admin_router.post("/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    title: str = Form(...),
    file: UploadFile = File(...),
    admin: User = Depends(require_staff),
):
    title = title.strip()
    if not 1 <= len(title) <= 100:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "자료 이름은 1자 이상 100자 이하로 입력해 주세요.")
    raw = await file.read(documents.MAX_PDF_BYTES + 1)
    if len(raw) > documents.MAX_PDF_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "PDF는 15MB 이하만 올릴 수 있습니다.")
    if not documents.is_pdf(raw):  # 확장자·Content-Type 은 믿지 않고 내용으로 확인
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "올바른 PDF 파일이 아닙니다.")
    if store.assistant_documents.first(("title", "==", title)):
        raise HTTPException(status.HTTP_409_CONFLICT, "같은 이름의 자료가 이미 있습니다.")

    name = documents.save_pdf(raw)
    try:
        doc = store.assistant_documents.add(
            title=title, file_name=name, size_bytes=len(raw), uploaded_by=admin.id, created_at=store.now()
        )
    except Exception:
        documents.delete_pdf(name)
        raise
    return doc


@admin_router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: int):
    doc = store.assistant_documents.get(doc_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "자료를 찾을 수 없습니다.")
    name = doc.file_name
    store.assistant_documents.delete(doc_id)
    documents.delete_pdf(name)
