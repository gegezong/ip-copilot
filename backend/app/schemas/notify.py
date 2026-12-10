"""消息通知相关的请求模型。"""

from pydantic import BaseModel, Field


class NotifyChannelInput(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    kind: str = Field(pattern="^(wecom_bot|dingtalk_bot)$")
    webhook: str = Field(min_length=8, max_length=512)
    secret: str = Field(default="", max_length=256)
    enabled: bool = True


class NotifyPolicy(BaseModel):
    """推送策略：总开关、自动轮询、提前天数与事件范围。"""

    enabled: bool = True
    auto_dispatch: bool = False
    interval_minutes: int = Field(default=30, ge=5, le=1440)
    deadline_days: int = Field(default=7, ge=0, le=90)
    include_overdue: bool = True
    review_enabled: bool = True
