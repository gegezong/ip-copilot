"""备份与恢复：SQLite 在线快照 + 附件目录打包。

设计要点：
- 用 SQLite 官方 backup API 做在线快照，不阻塞正在运行的服务，也不需要停机拷贝文件；
- 恢复同样走 backup API 覆盖在线库，避免运行中替换数据库文件导致连接失效；
- 备份包为 zip，内含 database/ip_copilot.db 与 uploads/ 全量附件；
- 所有文件名都做路径穿越校验，只允许操作 backup_dir 下的 .zip。
"""

import shutil
import sqlite3
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.logging import logger
from app.core.time import utcnow

DB_ARCNAME = "database/ip_copilot.db"
UPLOAD_PREFIX = "uploads/"
BACKUP_PREFIX = "ip_copilot_backup_"
BACKUP_SUFFIX = ".zip"


class BackupError(Exception):
    """备份/恢复失败，消息直接展示给管理员。"""


def _db_path() -> Path:
    url = make_url(settings.sqlalchemy_url)
    if not url.database:
        raise BackupError("仅支持 SQLite 文件数据库的备份")
    path = Path(url.database)
    if not path.exists():
        raise BackupError("数据库文件不存在，无法备份")
    return path


def _resolve(name: str) -> Path:
    """校验备份文件名，防止路径穿越与任意文件读写。"""
    if not name or name != Path(name).name or not name.endswith(BACKUP_SUFFIX):
        raise BackupError("备份文件名不合法")
    path = (settings.backup_dir / name).resolve()
    try:
        path.relative_to(settings.backup_dir.resolve())
    except ValueError as exc:
        raise BackupError("备份文件不在备份目录内") from exc
    if not path.is_file():
        raise BackupError("备份文件不存在")
    return path


def _describe(path: Path) -> dict:
    stat = path.stat()
    return {
        "name": path.name,
        "size_bytes": stat.st_size,
        "created_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).replace(
            tzinfo=None
        ),
    }


def create_backup() -> dict:
    """生成一份全量备份（数据库快照 + 附件），返回备份文件信息。"""
    settings.ensure_runtime_dirs()
    stamp = utcnow().strftime("%Y%m%d_%H%M%S")
    name = f"{BACKUP_PREFIX}{stamp}{BACKUP_SUFFIX}"
    target = settings.backup_dir / name
    snapshot = settings.backup_dir / f".{stamp}.snapshot.db"
    try:
        source = sqlite3.connect(_db_path())
        destination = sqlite3.connect(snapshot)
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(snapshot, DB_ARCNAME)
            for file in sorted(settings.upload_dir.rglob("*")):
                if file.is_file():
                    relative = file.relative_to(settings.upload_dir).as_posix()
                    archive.write(file, f"{UPLOAD_PREFIX}{relative}")
    finally:
        snapshot.unlink(missing_ok=True)
    logger.info("创建备份：%s", name)
    return _describe(target)


def list_backups() -> list[dict]:
    settings.ensure_runtime_dirs()
    files = sorted(
        settings.backup_dir.glob(f"{BACKUP_PREFIX}*{BACKUP_SUFFIX}"), reverse=True
    )
    return [_describe(path) for path in files]


def restore_backup(name: str) -> dict:
    """从备份恢复数据库与附件。恢复后当前会话可能失效，需重新登录。"""
    path = _resolve(name)
    db_path = _db_path()
    workdir = settings.backup_dir / f".restore_{utcnow().strftime('%Y%m%d_%H%M%S')}"
    workdir.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.namelist()
            if DB_ARCNAME not in members:
                raise BackupError("备份包缺少数据库文件")
            root = workdir.resolve()
            for member in members:
                # 防 zip slip：解压目标必须落在临时目录内
                (workdir / member).resolve().relative_to(root)
            archive.extractall(workdir)

        source = sqlite3.connect(workdir / DB_ARCNAME)
        destination = sqlite3.connect(db_path)
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()

        uploads = workdir / "uploads"
        if uploads.is_dir():
            for file in uploads.rglob("*"):
                if not file.is_file():
                    continue
                target = settings.upload_dir / file.relative_to(uploads)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file, target)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    logger.warning("已从备份恢复：%s", name)
    return {"restored": name}


def delete_backup(name: str) -> bool:
    _resolve(name).unlink()
    logger.info("删除备份：%s", name)
    return True
