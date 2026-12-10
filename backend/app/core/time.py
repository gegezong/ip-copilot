"""统一时间基准：数据库日期时间一律以 UTC（无时区）存储，展示层再转本地时区。"""

from datetime import datetime, timezone


def utcnow() -> datetime:
    """返回与 SQLite CURRENT_TIMESTAMP 一致的 UTC 无时区时间。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)
