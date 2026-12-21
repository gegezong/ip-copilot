"""出站消息的统一抽象。

业务层只构造 OutboundMessage，不关心渠道差异：签名、报文格式、返回码判断
全部藏在各自适配器内部。新增渠道只需再写一个 BotProvider 实现。
"""

from dataclasses import dataclass, field

import httpx

TIMEOUT = 5.0


@dataclass
class OutboundMessage:
    """与渠道无关的消息体。body 使用 Markdown，适配器负责降级。

    at_mobiles：需要在群里 @ 的手机号列表，仅钉钉渠道支持，其余渠道忽略。
    """

    title: str
    body: str
    link_url: str = ""
    link_text: str = "打开工作台"
    at_mobiles: list[str] = field(default_factory=list)


@dataclass
class DeliveryReceipt:
    ok: bool
    error: str = ""
    raw: dict = field(default_factory=dict)


class ChannelError(Exception):
    """渠道配置或调用失败，消息直接展示给管理员。"""


def post_json(url: str, payload: dict) -> dict:
    """统一的 HTTP 出口，便于集中处理超时与网络异常。"""
    try:
        response = httpx.post(url, json=payload, timeout=TIMEOUT)
        response.raise_for_status()
        return response.json()
    except httpx.TimeoutException as exc:
        raise ChannelError("请求超时，请检查网络或 Webhook 是否有效") from exc
    except httpx.HTTPError as exc:
        raise ChannelError(f"请求失败：{exc}") from exc
    except ValueError as exc:
        raise ChannelError("渠道返回的不是合法 JSON，请确认 Webhook 地址") from exc


def build_provider(kind: str, webhook: str, secret: str = ""):
    """按渠道类型构造适配器。"""
    if kind == "wecom_bot":
        from app.integrations.wecom_bot import WeComBot

        return WeComBot(webhook, secret)
    if kind == "dingtalk_bot":
        from app.integrations.dingtalk_bot import DingTalkBot

        return DingTalkBot(webhook, secret)
    raise ChannelError(f"不支持的渠道类型：{kind}")


CHANNEL_KINDS = ("wecom_bot", "dingtalk_bot")
CHANNEL_LABELS = {
    "wecom_bot": "企业微信群机器人",
    "dingtalk_bot": "钉钉自定义机器人",
}
