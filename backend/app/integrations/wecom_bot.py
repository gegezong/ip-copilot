"""企业微信群机器人适配器。

文档要点：
- 直接 POST Webhook，无需 access_token；
- markdown 内容上限 4096 字节，超长需截断；
- 成功返回 errcode=0，其余均视为失败并保留 errmsg 便于排查。
"""

from app.integrations.base import ChannelError, DeliveryReceipt, OutboundMessage, post_json

MAX_BYTES = 3800  # 预留余量，避免刚好卡在 4096 边界


def _truncate(text: str) -> str:
    encoded = text.encode("utf-8")
    if len(encoded) <= MAX_BYTES:
        return text
    return encoded[:MAX_BYTES].decode("utf-8", errors="ignore") + "\n…（内容过长已截断）"


class WeComBot:
    kind = "wecom_bot"

    def __init__(self, webhook: str, secret: str = "") -> None:
        if not webhook.strip():
            raise ChannelError("企业微信机器人 Webhook 不能为空")
        self.webhook = webhook.strip()
        # 群机器人本身不需要密钥；保留参数以便未来接入自建应用时复用
        self.secret = secret

    def send(self, message: OutboundMessage) -> DeliveryReceipt:
        content = message.body
        if message.link_url:
            content = f"{content}\n\n[{message.link_text}]({message.link_url})"
        payload = {
            "msgtype": "markdown",
            "markdown": {"content": _truncate(f"### {message.title}\n{content}")},
        }
        data = post_json(self.webhook, payload)
        if data.get("errcode") == 0:
            return DeliveryReceipt(ok=True, raw=data)
        return DeliveryReceipt(
            ok=False,
            error=f"企业微信返回 {data.get('errcode')}：{data.get('errmsg', '未知错误')}",
            raw=data,
        )
