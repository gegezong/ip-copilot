"""应用日志：统一输出到 runtime/logs/app.log（滚动切分），供问题回溯。

约定：
- 业务代码统一用 `from app.core.logging import logger`；
- 初始化幂等，--reload 重启不会重复挂 handler；
- 不改动 uvicorn 自带 handler，避免控制台重复打印。
"""

import logging
from logging.handlers import RotatingFileHandler

from app.core.config import settings

LOGGER_NAME = "ipc"

logger = logging.getLogger(LOGGER_NAME)


def setup_logging() -> None:
    """挂载文件 handler；重复调用只生效一次。"""
    if logger.handlers:
        return
    settings.ensure_runtime_dirs()
    handler = RotatingFileHandler(
        settings.log_dir / "app.log",
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding="utf-8",
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
