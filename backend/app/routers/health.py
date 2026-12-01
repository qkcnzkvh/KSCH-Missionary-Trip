import logging

from fastapi import APIRouter, HTTPException

from app.db import store

log = logging.getLogger("uvicorn.error")
router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    """서버와 DB(Firestore) 연결 상태를 확인합니다."""
    try:
        store.client().collection("_health").document("ping").get()
    except Exception as e:
        log.error("DB 연결 실패: %s: %s", type(e).__name__, str(e)[:300])  # 원인을 로그에 남김 (비밀값은 포함되지 않음)
        raise HTTPException(503, "DB 에 연결하지 못했습니다.")
    return {"status": "ok", "database": "ok"}
