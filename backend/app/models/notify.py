"""消息通知：渠道配置与投递日志。

投递日志同时承担两个职责：
1. 幂等——同一条业务事件对同一渠道每天只推一次（靠 ref_key 唯一约束）；
2. 留痕——每条推送的成功/失败、错误原因都可回溯，便于排查"提醒偶尔不发"。
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class NotifyChannel(Base):
    """一个可投递的机器人渠道。kind 决定使用哪个适配器。"""

    __tablename__ = "notify_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    # wecom_bot：企业微信群机器人；dingtalk_bot：钉钉自定义群机器人
    kind: Mapped[str] = mapped_column(String(24), nullable=False, default="wecom_bot")
    webhook: Mapped[str] = mapped_column(String(512), nullable=False)
    # 钉钉自定义机器人开启"加签"时必填；企业微信机器人留空
    secret: Mapped[str] = mapped_column(String(256), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class NotifyDelivery(Base):
    """投递记录：既是幂等键，也是排查依据。"""

    __tablename__ = "notify_deliveries"
    __table_args__ = (
        UniqueConstraint("channel_id", "ref_key", name="uq_notify_channel_ref"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    channel_id: Mapped[int] = mapped_column(
        ForeignKey("notify_channels.id", ondelete="CASCADE"), index=True
    )
    channel_name: Mapped[str] = mapped_column(String(64), default="")
    event: Mapped[str] = mapped_column(String(32), default="", index=True)
    # 幂等键：事件类型 + 业务对象 ID + 日期，保证同一对象每天最多推一次
    ref_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(128), default="")
    content: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="sent", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    error: Mapped[str] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
