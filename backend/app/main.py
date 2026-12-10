import asyncio
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.session import SessionLocal
from app.services import auth_service, notify_service


async def _notify_loop() -> None:
    """按策略定时扫描并推送提醒。策略关闭或没有渠道时自动空转。"""
    while True:
        interval = 30
        try:
            with SessionLocal() as db:
                policy = notify_service.get_policy(db)
                interval = max(5, int(policy.get("interval_minutes", 30)))
                if policy.get("enabled") and policy.get("auto_dispatch"):
                    notify_service.dispatch(db)
        except Exception:
            # 通知失败不能影响主服务，下一轮继续尝试
            pass
        await asyncio.sleep(interval * 60)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_runtime_dirs()
    task = asyncio.create_task(_notify_loop())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-AI-Report", "Content-Disposition"],
)


# 无需登录即可访问的接口
PUBLIC_PATHS = {
    "/api/v1/auth/login",
    "/api/v1/health",
    "/api/v1/ready",
}
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# 只读用户仍可使用 AI 助手、数据导出（只读操作）、登出与修改自己的密码
READONLY_ALLOWED_WRITE_PREFIXES = (
    "/api/v1/ai/",
    "/api/v1/auth/logout",
    "/api/v1/auth/change-password",
    "/api/v1/assets/export",
)


@app.middleware("http")
async def auth_guard(request: Request, call_next):
    """统一鉴权：接口需登录；写操作仅管理员可执行（AI 助手除外）。"""
    path = request.url.path
    if not path.startswith("/api/v1/") or path in PUBLIC_PATHS:
        return await call_next(request)

    with SessionLocal() as db:
        try:
            user = auth_service.current_user(request, db)
        except Exception as exc:
            detail = getattr(exc, "detail", "请先登录")
            status_code = getattr(exc, "status_code", 401)
            return JSONResponse(status_code=status_code, content={"detail": detail})

        if request.method in WRITE_METHODS and not path.startswith(READONLY_ALLOWED_WRITE_PREFIXES):
            if user.role != "admin":
                return JSONResponse(
                    status_code=403, content={"detail": "只读账号无权执行此操作"}
                )

    return await call_next(request)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(api_router, prefix="/api/v1")
