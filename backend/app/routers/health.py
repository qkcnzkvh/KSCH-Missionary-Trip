from fastapi import APIRouter, HTTPException

from app.db import store

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    """서버와 DB(Firestore) 연결 상태를 확인합니다."""
    try:
        store.client().collection("_health").document("ping").get()
    except Exception:
        raise HTTPException(503, "DB 에 연결하지 못했습니다.")
    return {"status": "ok", "database": "ok"}
