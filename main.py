"""统一启动入口：单进程、单端口托管后端 API 与前端构建产物。

适配 High Fashion AI 平台运行约束：
- 平台通过环境变量 PORT 注入监听端口（默认 3000），统一绑定 0.0.0.0；
- 容器根文件系统只读，持久化数据（SQLite、上传、备份、日志）统一写入 /data，
  缓存与临时文件写入 /tmp；均支持用环境变量覆盖；
- 首次启动若 /data 下没有数据库，会把随包携带的种子库 data/seed/ip_copilot.db
  复制过去，并执行 Alembic 迁移到最新版本。

本地开发仍可使用 README 中的前后端分离启动方式。
"""

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"

# ---- 只读根文件系统适配：所有可写路径指向 /tmp 或 /data ----
os.environ.setdefault("HOME", "/tmp")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/.cache")
os.environ.setdefault("MPLCONFIGDIR", "/tmp/.mplconfig")
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

os.environ.setdefault("DATA_DIR", "/data")
os.environ.setdefault("UPLOAD_DIR", "/data/uploads")
os.environ.setdefault("BACKUP_DIR", "/data/backups")
os.environ.setdefault("LOG_DIR", "/data/logs")
os.environ.setdefault("DATABASE_URL", "sqlite:////data/ip_copilot.db")

sys.path.insert(0, str(BACKEND))

SEED_DB = ROOT / "data" / "seed" / "ip_copilot.db"
SEED_UPLOADS = ROOT / "data" / "seed" / "uploads"


def _sqlite_path(url: str) -> Path | None:
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        return None
    raw = url[len(prefix) :].strip()
    if not raw or raw == ":memory:":
        return None
    if raw.startswith("/"):
        return Path(raw)
    # Windows 绝对路径（如 sqlite:///C:/data/app.db）仅用于本地验证
    return Path(raw)


def _bootstrap_data() -> None:
    """准备可写目录，并在首次启动时把种子数据复制到 /data。"""
    for key in ("DATA_DIR", "UPLOAD_DIR", "BACKUP_DIR", "LOG_DIR"):
        Path(os.environ[key]).mkdir(parents=True, exist_ok=True)

    db_path = _sqlite_path(os.environ.get("DATABASE_URL", ""))
    if db_path is not None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        missing = not db_path.exists() or db_path.stat().st_size == 0
        if missing and SEED_DB.is_file():
            shutil.copyfile(SEED_DB, db_path)

    upload_dir = Path(os.environ["UPLOAD_DIR"])
    if SEED_UPLOADS.is_dir() and not any(upload_dir.iterdir()):
        shutil.copytree(SEED_UPLOADS, upload_dir, dirs_exist_ok=True)


def _upgrade_database() -> None:
    """把数据库迁移到最新版本（已是最新时是一次快速空操作）。"""
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("prepend_sys_path", str(BACKEND))
    command.upgrade(cfg, "head")


_bootstrap_data()
try:
    _upgrade_database()
except Exception as exc:  # 迁移失败不阻塞端口监听，由 /api/v1/ready 与日志暴露问题
    print(f"[bootstrap] 数据库迁移失败：{exc}", file=sys.stderr)

from app.main import app  # noqa: E402


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 3000))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
