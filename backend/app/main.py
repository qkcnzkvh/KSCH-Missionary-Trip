from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routers import absences, admin_users, auth, education, health, home, meetings, ministries, notices, notion_sync, users
from app.services.seed import ensure_admin, ensure_demo, ensure_demo_admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    admin = ensure_admin()
    ensure_demo(admin)
    ensure_demo_admin()
    yield


app = FastAPI(title="선교팀 관리 API", version="0.6.0", lifespan=lifespan)

# 기능별 라우터는 여기에 한 줄씩 추가합니다. (모든 API는 /api/v1 아래)
app.include_router(health.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(admin_users.router, prefix="/api/v1")
app.include_router(notices.router, prefix="/api/v1")
app.include_router(notices.admin_router, prefix="/api/v1")
app.include_router(meetings.router, prefix="/api/v1")
app.include_router(meetings.attendance_router, prefix="/api/v1")
app.include_router(meetings.admin_router, prefix="/api/v1")
app.include_router(absences.router, prefix="/api/v1")
app.include_router(absences.admin_router, prefix="/api/v1")
app.include_router(education.router, prefix="/api/v1")
app.include_router(education.admin_router, prefix="/api/v1")
app.include_router(ministries.router, prefix="/api/v1")
app.include_router(home.router, prefix="/api/v1")
app.include_router(notion_sync.router, prefix="/api/v1")
