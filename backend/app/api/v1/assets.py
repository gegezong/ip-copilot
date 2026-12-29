import mimetypes
import re
import tempfile
import time
import urllib.parse
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal, get_db
from app.models.ip import Activity, CommunicationLog, IpAsset, IpDocument, ProgressEvent
from app.schemas.ip import AssetExportRequest
from app.services import export_service, ip_service, lifecycle_service, permission_service
from app.schemas.ip import (
    AssetCreate,
    AssetSelectionExportRequest,
    AssetUpdate,
    BatchTransitionCreate,
    ImportCommitPayload,
    LifecycleEventCreate,
    OverdueHandle,
    ProgressEventCreate,
    ProgressEventUpdate,
    TransitionCreate,
)
from app.services import import_service, ip_service
from app.services.ip_service import OverdueError, TransitionError
from app.services.lifecycle_service import LifecycleEventError

router = APIRouter(prefix="/assets", tags=["assets"])

MAX_UPLOAD_BYTES = settings.max_upload_bytes
MAX_IMPORT_BYTES = settings.max_import_bytes


def _safe_filename(raw: str) -> str:
    name = Path(raw or "attachment").name.strip() or "attachment"
    name = re.sub(r'[\\/:*?"<>|]', "_", name)
    return name[:120]


def _unique_path(directory: Path, filename: str) -> Path:
    candidate = directory / filename
    if not candidate.exists():
        return candidate
    stem = candidate.stem
    suffix = candidate.suffix
    for index in range(1, 500):
        candidate = directory / f"{stem}({index}){suffix}"
        if not candidate.exists():
            return candidate
    return directory / f"{stem}-{int(time.time())}{suffix}"


@router.get("")
def list_assets(
    request: Request,
    search: str = "",
    stage: str = "",
    ip_type: str = "",
    company: str = "",
    center: str = "",
    owner: str = "",
    agency: str = "",
    legal_status: str = "",
    date_field: str = "",
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=200),
    order_by: str = Query("", max_length=32),
    order_dir: str = Query("desc", pattern="^(asc|desc)$"),
    conditions: str = Query("", max_length=4000),
    sort_rules: str = Query("", max_length=2000),
    search_text: str = Query("", max_length=200),
    search_fields: str = Query("", max_length=400),
    db: Session = Depends(get_db),
) -> dict:
    user = getattr(request.state, "user", None)
    policy = getattr(request.state, "permission_policy", None)
    if user is not None and policy is None:
        policy = permission_service.effective_policy(db, user)
    limit = (policy or {}).get("case_list_limit", 0)
    effective_page = page
    effective_size = page_size
    if limit > 0:
        effective_size = min(page_size, limit)
        max_page = max(1, (limit + effective_size - 1) // effective_size)
        effective_page = min(page, max_page)
    result = ip_service.list_assets(
        db,
        search=search,
        stage=stage,
        ip_type=ip_type,
        company=company,
        center=center,
        owner=owner,
        agency=agency,
        legal_status=legal_status,
        date_field=date_field,
        date_from=date_from,
        date_to=date_to,
        page=effective_page,
        page_size=effective_size,
        order_by=order_by,
        order_dir=order_dir,
        conditions=conditions,
        sort_rules=sort_rules,
        search_text=search_text,
        search_fields=search_fields,
    )
    if limit > 0:
        overflow = max(0, (effective_page - 1) * effective_size)
        result["items"] = result["items"][: max(0, limit - overflow)]
        result["total"] = min(result["total"], limit)
        result["page"] = effective_page
        result["page_size"] = effective_size
        result["case_list_limit"] = limit
    if user is not None and policy is not None:
        result["items"] = [
            permission_service.apply_case_field_policy(user, item, policy=policy)
            for item in result["items"]
        ]
        result["case_fields"] = policy["case_fields"]
        result["case_masked_fields"] = policy["case_masked_fields"]
    return result


@router.get("/ids")
def list_asset_ids(
    search: str = "",
    stage: str = "",
    ip_type: str = "",
    company: str = "",
    center: str = "",
    owner: str = "",
    agency: str = "",
    legal_status: str = "",
    date_field: str = "",
    date_from: date | None = None,
    date_to: date | None = None,
    conditions: str = Query("", max_length=4000),
    search_text: str = Query("", max_length=200),
    search_fields: str = Query("", max_length=400),
    db: Session = Depends(get_db),
) -> dict:
    """按当前筛选条件返回全部案件 ID（不分页），供批量处理「全选列表」使用。

    必须声明在 /{asset_id} 之前，否则会被详情路由吞掉。
    """
    return ip_service.list_asset_ids(
        db,
        search=search,
        stage=stage,
        ip_type=ip_type,
        company=company,
        center=center,
        owner=owner,
        agency=agency,
        legal_status=legal_status,
        date_field=date_field,
        date_from=date_from,
        date_to=date_to,
        conditions=conditions,
        search_text=search_text,
        search_fields=search_fields,
    )


@router.post("", status_code=201)
def create_asset(payload: AssetCreate, request: Request, db: Session = Depends(get_db)) -> dict:
    try:
        return ip_service.create_asset(db, payload, operator=_event_operator(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/batch-transition")
def batch_transition(payload: BatchTransitionCreate, db: Session = Depends(get_db)) -> dict:
    """专利管理员批量变更案件阶段 / 法律状态（单件失败不影响其它案件）。"""
    try:
        return ip_service.batch_transition(db, payload)
    except TransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/export")
async def export_assets(
    payload: AssetExportRequest, request: Request, db: Session = Depends(get_db)
) -> Response:
    """按所选字段导出 ZIP：Excel（含原生图表）+ 可视化报告 HTML + AI 分析（可选）+ 图表 PNG。

    导出属于只读操作，只读账号同样可用；导出字段受用户可见案件字段限制。
    仅 use_ai 开启时调用大模型；AI 分析失败时优雅降级，不影响导出。
    """
    user = getattr(request.state, "user", None)
    if user is not None:
        policy = getattr(request.state, "permission_policy", None) or permission_service.effective_policy(db, user)
        visible = set(policy["case_fields"]) | permission_service.ALWAYS_VISIBLE_FIELDS
        source = payload.fields or list(export_service.FIELD_CATALOG)
        payload.fields = [
            key for key in source
            if (key in visible or key.startswith("cf_")) and (key in export_service.FIELD_CATALOG or key.startswith("cf_"))
        ] or ["name"]
    analysis = await export_service.generate_analysis(db, payload) if payload.use_ai else None

    # 打包涉及 openpyxl / matplotlib 等重 CPU 与文件 IO 的同步逻辑，
    # 放到线程池执行以免阻塞事件循环；线程内使用独立数据库会话。
    def _build() -> tuple[bytes, str]:
        with SessionLocal() as export_db:
            return export_service.export_assets(export_db, payload, analysis)

    content, filename = await run_in_threadpool(_build)
    quoted = urllib.parse.quote(filename)
    return Response(
        content=content,
        media_type="application/zip",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quoted}",
            "X-AI-Report": "1" if analysis else "0",
            "X-AI-Model": urllib.parse.quote((analysis or {}).get("model") or ""),
        },
    )


@router.post("/export-selection")
async def export_selection_assets(
    payload: AssetSelectionExportRequest, request: Request, db: Session = Depends(get_db)
) -> Response:
    """局部导出：仅导出勾选案件的纯 Excel 表格（无图表与 AI 分析），只读账号可用。"""
    user = getattr(request.state, "user", None)
    if user is not None:
        policy = getattr(request.state, "permission_policy", None) or permission_service.effective_policy(db, user)
        visible = set(policy["case_fields"]) | permission_service.ALWAYS_VISIBLE_FIELDS
        source = payload.fields or list(export_service.FIELD_CATALOG)
        payload.fields = [
            key for key in source
            if (key in visible or key.startswith("cf_")) and (key in export_service.FIELD_CATALOG or key.startswith("cf_"))
        ] or ["name"]

    def _build() -> tuple[bytes, str]:
        with SessionLocal() as export_db:
            return export_service.export_selection(export_db, payload.ids, payload.fields)

    try:
        content, filename = await run_in_threadpool(_build)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    quoted = urllib.parse.quote(filename)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quoted}"},
    )


@router.get("/{asset_id}/transitions")
def list_transitions(asset_id: int, db: Session = Depends(get_db)) -> dict:
    if db.get(IpAsset, asset_id) is None:
        raise HTTPException(status_code=404, detail="案件不存在")
    return {"items": ip_service.list_transitions(db, asset_id)}


@router.get("/{asset_id}/lifecycle-events")
def list_lifecycle_events(asset_id: int, db: Session = Depends(get_db)) -> dict:
    """事件账本（append-only）+ 当前状态下可执行的下一步处置动作。"""
    asset = db.get(IpAsset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="案件不存在")
    return {
        "items": lifecycle_service.list_events(db, asset_id),
        "actions": lifecycle_service.next_actions(db, asset),
        "summary": lifecycle_service.summary(db, asset),
    }


@router.post("/{asset_id}/lifecycle-events", status_code=201)
def create_lifecycle_event(
    asset_id: int,
    payload: LifecycleEventCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """登记一条生命周期事件；operator 取自登录态，不接受客户端伪造。"""
    payload.operator = _event_operator(request)
    try:
        return lifecycle_service.record_event(
            db, asset_id, payload, operator=payload.operator
        )
    except LifecycleEventError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/{asset_id}/transitions", status_code=201)
def apply_transition(
    asset_id: int, payload: TransitionCreate, db: Session = Depends(get_db)
) -> dict:
    """执行一次状态 / 工作流流转，返回更新后的案件详情。"""
    try:
        detail = ip_service.apply_transition(db, asset_id, payload)
    except TransitionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if detail is None:
        raise HTTPException(status_code=404, detail="案件不存在")
    return detail


def _save_temp_import(file: UploadFile) -> Path:
    """校验上传文件并落到临时路径（调用方负责删除）。"""
    filename = _safe_filename(file.filename or "import.xls")
    suffix = Path(filename).suffix.lower()
    if suffix not in (".xls", ".xlsx", ".xlt", ".xltx"):
        raise HTTPException(
            status_code=400, detail="仅支持 .xls / .xlsx / .xlt / .xltx 格式的 Excel 文件"
        )
    content = file.file.read()
    if len(content) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=400, detail="文件超过 20 MB 限制")
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    try:
        tmp.write(content)
        tmp.close()
    except Exception:
        tmp.close()
        Path(tmp.name).unlink(missing_ok=True)
        raise
    return Path(tmp.name)


@router.post("/import/preview")
def preview_import(file: UploadFile = File(...), db: Session = Depends(get_db)) -> dict:
    """解析 Excel 生成逐行预览与分表汇总，不写入资产库。"""
    tmp = _save_temp_import(file)
    try:
        try:
            return import_service.parse_excel(tmp, db)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=f"Excel 解析失败：{exc}") from exc
    finally:
        tmp.unlink(missing_ok=True)


@router.post("/import/commit")
def commit_import(payload: ImportCommitPayload, db: Session = Depends(get_db)) -> dict:
    """写入前端勾选的行，返回提交/成功/跳过统计与逐行失败明细。"""
    try:
        return import_service.commit_rows(db, payload.rows, payload.on_duplicate)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=400, detail=f"导入失败：{exc}") from exc


@router.post("/import")
def import_assets(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    filename = _safe_filename(file.filename or "import.xls")
    suffix = Path(filename).suffix.lower()
    if suffix not in (".xls", ".xlsx"):
        raise HTTPException(status_code=400, detail="仅支持 .xls 或 .xlsx 格式的 Excel 文件")

    content = file.file.read()
    if len(content) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=400, detail="文件超过 20 MB 限制")
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")

    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    try:
        tmp.write(content)
        tmp.close()
        try:
            return import_service.import_excel(db, Path(tmp.name))
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            raise HTTPException(status_code=400, detail=f"Excel 解析失败：{exc}") from exc
    finally:
        Path(tmp.name).unlink(missing_ok=True)


@router.get("/{asset_id}")
def get_asset(asset_id: int, request: Request, db: Session = Depends(get_db)) -> dict:
    detail = ip_service.get_asset(db, asset_id)
    if not detail:
        raise HTTPException(status_code=404, detail="案件不存在")
    user = getattr(request.state, "user", None)
    if user is not None:
        policy = getattr(request.state, "permission_policy", None) or permission_service.effective_policy(db, user)
        detail = permission_service.apply_case_field_policy(user, detail, policy=policy)
        detail["case_fields"] = policy["case_fields"]
        detail["case_masked_fields"] = policy["case_masked_fields"]
    return detail


@router.patch("/{asset_id}")
def update_asset(
    asset_id: int, payload: AssetUpdate, request: Request, db: Session = Depends(get_db)
) -> dict:
    try:
        detail = ip_service.update_asset(db, asset_id, payload, operator=_event_operator(request))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not detail:
        raise HTTPException(status_code=404, detail="案件不存在")
    return detail


@router.post("/{asset_id}/overdue-handle")
def handle_overdue_asset(
    asset_id: int,
    payload: OverdueHandle,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """逾期处理闭环：延期 / 标记已处理 / 转失效 / 指派跟进，返回更新后的案件详情。"""
    current = getattr(request.state, "user", None)
    operator = (
        payload.operator
        or getattr(current, "display_name", "")
        or getattr(current, "username", "")
        or ""
    ).strip()[:64]
    payload.operator = operator
    try:
        detail = ip_service.handle_overdue(db, asset_id, payload)
    except OverdueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if detail is None:
        raise HTTPException(status_code=404, detail="案件不存在")
    return detail


@router.delete("/{asset_id}", status_code=204)
def delete_asset(asset_id: int, db: Session = Depends(get_db)) -> None:
    ok = ip_service.delete_asset(db, asset_id)
    if not ok:
        raise HTTPException(status_code=404, detail="案件不存在")


@router.post("/{asset_id}/documents", status_code=201)
async def upload_document(
    asset_id: int,
    request: Request,
    file: UploadFile = File(...),
    category: str = Form("技术交底书"),
    db: Session = Depends(get_db),
) -> dict:
    asset = db.get(IpAsset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="案件不存在")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="单个文件不能超过 50 MB")

    directory = settings.upload_dir / str(asset_id)
    directory.mkdir(parents=True, exist_ok=True)
    filename = _safe_filename(file.filename or "attachment")
    target = _unique_path(directory, filename)
    target.write_bytes(content)

    document = IpDocument(
        asset_id=asset.id,
        name=target.name,
        category=category.strip() or "附件",
        version="v1",
        size_bytes=len(content),
    )
    db.add(document)
    current = getattr(request.state, "user", None)
    db.add(
        Activity(
            asset_id=asset.id,
            title="上传文档",
            detail=f"{document.category}：{document.name}"[:240],
            operator=(getattr(current, "username", "") or "")[:64],
        )
    )
    db.commit()
    db.refresh(document)
    return {
        "id": document.id,
        "name": document.name,
        "category": document.category,
        "version": document.version,
        "size_bytes": document.size_bytes,
        "created_at": document.created_at,
    }


@router.delete("/{asset_id}/documents/{document_id}", status_code=204)
def delete_document(asset_id: int, document_id: int, db: Session = Depends(get_db)) -> None:
    document = db.get(IpDocument, document_id)
    if not document or document.asset_id != asset_id:
        raise HTTPException(status_code=404, detail="文件不存在")
    stored = settings.upload_dir / str(asset_id) / document.name
    if stored.exists():
        stored.unlink()
    db.delete(document)
    db.commit()


@router.get("/{asset_id}/documents/{document_id}")
def download_document(asset_id: int, document_id: int, db: Session = Depends(get_db)) -> FileResponse:
    document = db.get(IpDocument, document_id)
    if not document or document.asset_id != asset_id:
        raise HTTPException(status_code=404, detail="文件不存在")

    stored = (settings.upload_dir / str(asset_id) / document.name).resolve()
    # 安全校验：防止路径穿越，确保文件在 upload_dir 之下
    try:
        stored.relative_to(settings.upload_dir.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="非法文件路径")
    if not stored.exists() or not stored.is_file():
        raise HTTPException(status_code=404, detail="文件不存在或已被移除")

    media_type, _ = mimetypes.guess_type(document.name)
    media_type = media_type or "application/octet-stream"

    # 只用 RFC5987 的 filename* 避免 latin-1 编码失败
    encoded = urllib.parse.quote(document.name)
    disposition = f"attachment; filename*=UTF-8''{encoded}"

    return FileResponse(
        path=str(stored),
        media_type=media_type,
        headers={"Content-Disposition": disposition},
        filename=None,
    )


# ---------- 沟通留痕：聊天记录 / 截图 ----------

COMM_KINDS = ("微信", "钉钉", "邮件", "电话", "其他")


def _comm_dict(row: CommunicationLog) -> dict:
    return {
        "id": row.id,
        "kind": row.kind,
        "contact": row.contact,
        "happened_on": row.happened_on,
        "summary": row.summary,
        "content": row.content,
        "file_name": row.file_name,
        "mime_type": row.mime_type,
        "size_bytes": row.size_bytes,
        "created_by": row.created_by,
        "created_at": row.created_at,
    }


def _comm_file_path(asset_id: int, row: CommunicationLog) -> Path:
    stored = (settings.upload_dir / str(asset_id) / row.file_name).resolve()
    try:
        stored.relative_to(settings.upload_dir.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="非法文件路径")
    return stored


@router.get("/{asset_id}/communications")
def list_communications(asset_id: int, db: Session = Depends(get_db)) -> dict:
    if not db.get(IpAsset, asset_id):
        raise HTTPException(status_code=404, detail="案件不存在")
    rows = db.scalars(
        select(CommunicationLog)
        .where(CommunicationLog.asset_id == asset_id)
        .order_by(CommunicationLog.happened_on.desc(), CommunicationLog.id.desc())
    ).all()
    return {"items": [_comm_dict(row) for row in rows]}


@router.post("/{asset_id}/communications", status_code=201)
async def create_communication(
    asset_id: int,
    request: Request,
    kind: str = Form("微信"),
    contact: str = Form(""),
    happened_on: str = Form(""),
    summary: str = Form(""),
    content: str = Form(""),
    created_by: str = Form(""),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
) -> dict:
    if not db.get(IpAsset, asset_id):
        raise HTTPException(status_code=404, detail="案件不存在")
    try:
        happened = date.fromisoformat((happened_on or "").strip()[:10])
    except ValueError:
        happened = date.today()

    target: Path | None = None
    mime_type = ""
    size_bytes = 0
    if file is not None and file.filename:
        payload = await file.read()
        if len(payload) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="单个文件不能超过 50 MB")
        directory = settings.upload_dir / str(asset_id)
        directory.mkdir(parents=True, exist_ok=True)
        target = _unique_path(directory, f"comm-{_safe_filename(file.filename)}")
        target.write_bytes(payload)
        mime_type = file.content_type or mimetypes.guess_type(target.name)[0] or ""
        size_bytes = len(payload)

    row = CommunicationLog(
        asset_id=asset_id,
        kind=(kind or "其他").strip()[:24],
        contact=(contact or "").strip()[:64],
        happened_on=happened,
        summary=(summary or "").strip()[:200],
        content=content or "",
        file_name=target.name if target else "",
        mime_type=mime_type,
        size_bytes=size_bytes,
        created_by=(created_by or "").strip()[:64],
    )
    db.add(row)
    current = getattr(request.state, "user", None)
    comm_detail = f"{row.kind}：{row.summary or row.contact or '已登记沟通记录'}"
    db.add(
        Activity(
            asset_id=asset_id,
            title="新增沟通留痕",
            detail=comm_detail[:240],
            operator=(getattr(current, "username", "") or row.created_by or "")[:64],
        )
    )
    db.commit()
    return _comm_dict(row)


@router.delete("/{asset_id}/communications/{log_id}", status_code=204)
def delete_communication(asset_id: int, log_id: int, db: Session = Depends(get_db)) -> None:
    row = db.get(CommunicationLog, log_id)
    if not row or row.asset_id != asset_id:
        raise HTTPException(status_code=404, detail="留痕记录不存在")
    if row.file_name:
        stored = _comm_file_path(asset_id, row)
        if stored.exists() and stored.is_file():
            try:
                stored.unlink()
            except OSError:
                pass
    db.delete(row)
    db.commit()


@router.get("/{asset_id}/communications/{log_id}/file")
def download_communication_file(
    asset_id: int, log_id: int, db: Session = Depends(get_db)
) -> FileResponse:
    row = db.get(CommunicationLog, log_id)
    if not row or row.asset_id != asset_id or not row.file_name:
        raise HTTPException(status_code=404, detail="文件不存在")
    stored = _comm_file_path(asset_id, row)
    if not stored.exists() or not stored.is_file():
        raise HTTPException(status_code=404, detail="文件不存在或已被移除")

    media_type = row.mime_type or mimetypes.guess_type(row.file_name)[0] or "application/octet-stream"
    encoded = urllib.parse.quote(row.file_name)
    disposition = f"inline; filename*=UTF-8''{encoded}"
    return FileResponse(
        path=str(stored),
        media_type=media_type,
        headers={"Content-Disposition": disposition},
        filename=None,
    )


# ---------------------------------------------------------------------------
# 进展地图：自主进展事件（自由表单，不绑定固定阶段模板）
# ---------------------------------------------------------------------------


def _event_operator(request: Request) -> str:
    current = getattr(request.state, "user", None)
    return (
        getattr(current, "display_name", "")
        or getattr(current, "username", "")
        or ""
    ).strip()[:64]


@router.get("/{asset_id}/progress-events")
def list_progress_events(asset_id: int, db: Session = Depends(get_db)) -> dict:
    if db.get(IpAsset, asset_id) is None:
        raise HTTPException(status_code=404, detail="案件不存在")
    return {"items": ip_service.list_progress_events(db, asset_id)}


@router.post("/{asset_id}/progress-events", status_code=201)
def create_progress_event(
    asset_id: int,
    payload: ProgressEventCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return ip_service.create_progress_event(
            db, asset_id, payload, operator=_event_operator(request)
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{asset_id}/progress-events/{event_id}")
def update_progress_event(
    asset_id: int,
    event_id: int,
    payload: ProgressEventUpdate,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    # 校验事件归属，避免跨案件改写
    row = db.get(ProgressEvent, event_id)
    if row is None or row.asset_id != asset_id:
        raise HTTPException(status_code=404, detail="进展事件不存在")
    try:
        return ip_service.update_progress_event(
            db, event_id, payload, operator=_event_operator(request)
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{asset_id}/progress-events/{event_id}", status_code=204)
def delete_progress_event(
    asset_id: int, event_id: int, db: Session = Depends(get_db)
) -> Response:
    row = db.get(ProgressEvent, event_id)
    if row is None or row.asset_id != asset_id:
        raise HTTPException(status_code=404, detail="进展事件不存在")
    try:
        ip_service.delete_progress_event(db, event_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)
