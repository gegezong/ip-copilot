import asyncio
import time
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import ROOT_DIR, settings
from app.core.logging import logger, setup_logging
from app.db.session import SessionLocal
from datetime import date

from app.services import (
    audit_service,
    auth_service,
    notify_service,
    overdue_cleanup_service,
    permission_service,
    todo_service,
)


async def _notify_loop() -> None:
    """定时推送循环：每分钟轻扫到期闹钟，按策略间隔推送常规汇总，并每日兜底补建期限待办。"""
    last_scan_date: date | None = None
    last_dispatch_at = 0.0
    while True:
        try:
            with SessionLocal() as db:
                policy = notify_service.get_policy(db)
                interval = max(60, int(policy.get("interval_minutes", 30)) * 60)
                now = time.monotonic()
                if (
                    policy.get("enabled")
                    and policy.get("auto_dispatch")
                    and now - last_dispatch_at >= interval
                ):
                    notify_service.dispatch(db)
                    last_dispatch_at = now
                # 到期闹钟按具体时刻精确触发，每分钟轻量扫描一次（内部有 ref_key 幂等去重）
                notify_service.dispatch_alarm_reminders(db)
                # 每日一次兜底清理；不自动补建期限/待办，所有期限与待办均由用户手动设置
                today = date.today()
                if last_scan_date != today:
                    # 先清理逾期过久的未处理记录，避免当天生成的待办反复被清理又重建
                    overdue_cleanup_service.run_if_due(db)
                    # 复核记录已决策但任务仍活跃的历史数据，自动归档
                    todo_service.reconcile_review_todos(db)
                    last_scan_date = today
        except Exception:
            # 通知失败不能影响主服务，下一轮继续尝试
            logger.exception("定时推送失败，本轮跳过")
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_runtime_dirs()
    setup_logging()
    if settings.is_development:
        logger.warning("开发模式：会话 Cookie 未启用 Secure，生产部署请设置 DEVELOPMENT=false")
    task = asyncio.create_task(_notify_loop())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-AI-Report", "Content-Disposition"],
)


# 无需登录即可访问的接口
PUBLIC_PATHS = {
    "/api/v1/auth/login",
    "/api/v1/auth/providers",
    "/api/v1/auth/dingtalk/login-url",
    "/api/v1/auth/dingtalk/callback",
    "/api/v1/health",
    "/api/v1/ready",
}
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# 这些前缀的写操作由路由内显式记录审计，中间件不再重复记录
EXPLICIT_AUDIT_PREFIXES = ("/api/v1/auth/", "/api/v1/backup")
# 敏感读操作也需要留痕
AUDITED_READ_PREFIXES = ("/api/v1/assets/export",)


@app.middleware("http")
async def auth_guard(request: Request, call_next):
    """统一鉴权：接口需登录；写操作按功能权限校验（管理类仅管理员，AI/登出/改密始终允许）。"""
    path = request.url.path
    # OPTIONS 预检不带 Cookie，必须放行，否则跨域部署下前端请求全部失败
    if (
        request.method == "OPTIONS"
        or not path.startswith("/api/v1/")
        or path in PUBLIC_PATHS
    ):
        return await call_next(request)

    with SessionLocal() as db:
        try:
            user = auth_service.current_user(request, db)
        except Exception as exc:
            detail = getattr(exc, "detail", "请先登录")
            status_code = getattr(exc, "status_code", 401)
            return JSONResponse(status_code=status_code, content={"detail": detail})

        request.state.user = user
        request.state.client_ip = audit_service.client_ip(request)

        # 首次登录或密码被重置后：除改密与登出外，不允许任何写操作
        if (
            request.method in WRITE_METHODS
            and getattr(user, "must_change_password", False)
            and not path.startswith(
                ("/api/v1/auth/change-password", "/api/v1/auth/logout")
            )
        ):
            return JSONResponse(
                status_code=403,
                content={"detail": "首次登录或密码被重置后，请先修改初始密码"},
            )

        if user.role != "admin":
            policy = permission_service.effective_policy(db, user)
            request.state.permission_policy = policy
            if request.method in WRITE_METHODS:
                feature = permission_service.required_feature(request.method, path)
                if feature is not None and feature not in policy["features"]:
                    return JSONResponse(
                        status_code=403,
                        content={
                            "detail": permission_service.denied_message(
                                feature, user.role
                            )
                        },
                    )
            else:
                page = permission_service.required_page(request.method, path)
                if page is not None and page not in policy["pages"]:
                    return JSONResponse(
                        status_code=403,
                        content={
                            "detail": permission_service.denied_message(page=page)
                        },
                    )

    return await call_next(request)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid4().hex
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


def _should_audit(request: Request, status_code: int) -> bool:
    if status_code >= 400:
        return False
    path = request.url.path
    if not path.startswith("/api/v1/") or path.startswith(EXPLICIT_AUDIT_PREFIXES):
        return False
    return request.method in WRITE_METHODS or path.startswith(AUDITED_READ_PREFIXES)


def _entity_of(path: str) -> tuple[str, str]:
    """从 /api/v1/assets/12/transition 这类路径里取出资源名与对象 ID。"""
    segments = [item for item in path.split("/") if item][2:]
    entity_type = segments[0] if segments else ""
    entity_id = next((item for item in segments[1:] if item.isdigit()), "")
    return entity_type, entity_id


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    """请求日志 + 写操作审计留痕。"""
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000
    request_id = getattr(request.state, "request_id", "") or response.headers.get(
        "X-Request-ID", ""
    )
    user = getattr(request.state, "user", None)
    actor_name = user.display_name if user is not None else ""
    logger.info(
        "%s %s -> %s %.0fms user=%s rid=%s",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
        actor_name or "-",
        request_id,
    )
    if _should_audit(request, response.status_code):
        entity_type, entity_id = _entity_of(request.url.path)
        with SessionLocal() as db:
            audit_service.record(
                db,
                action=f"{request.method} {request.url.path}",
                actor_name=actor_name,
                actor_id=user.id if user is not None else None,
                entity_type=entity_type,
                entity_id=entity_id,
                summary=f"{request.method} {request.url.path} -> {response.status_code}",
                client_ip=getattr(request.state, "client_ip", ""),
                request_id=request_id,
            )
            db.commit()
    return response


app.include_router(api_router, prefix="/api/v1")


# ---------------------------------------------------------------------------
# 单端口部署：后端同时托管前端构建产物（frontend/dist）。
# 静态资源走 /assets，其余非 /api 路径回退到 index.html，交给前端 history 路由。
# ---------------------------------------------------------------------------
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

if (FRONTEND_DIST / "index.html").is_file():
    if (FRONTEND_DIST / "assets").is_dir():
        app.mount(
            "/assets",
            StaticFiles(directory=str(FRONTEND_DIST / "assets")),
            name="assets",
        )

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def serve_frontend(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        if full_path:
            target = (FRONTEND_DIST / full_path).resolve()
            try:
                target.relative_to(FRONTEND_DIST.resolve())
            except ValueError:
                return JSONResponse(status_code=404, content={"detail": "Not Found"})
            if target.is_file():
                return FileResponse(target)
        return FileResponse(FRONTEND_DIST / "index.html")
