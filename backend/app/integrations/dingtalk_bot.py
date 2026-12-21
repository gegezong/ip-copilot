"""钉钉自定义群机器人适配器。

文档要点：
- 安全设置选「加签」时，请求 URL 必须带 timestamp 与 sign；
  签名算法：HMAC-SHA256(secret, f"{timestamp}\\n{secret}") 后 base64 + URL 编码；
- 未开启加签时 secret 留空即可；
- 限流 20 条/分钟，超限返回 errcode=130101，投递日志会记录并可重试。
"""

import base64
import hashlib
import hmac
import time
from urllib.parse import quote_plus

from app.integrations.base import ChannelError, DeliveryReceipt, OutboundMessage, post_json

MAX_CHARS = 18000  # 钉钉 markdown 正文上限约 20000 字符


class DingTalkBot:
    kind = "dingtalk_bot"

    def __init__(self, webhook: str, secret: str = "") -> None:
        if not webhook.strip():
            raise ChannelError("钉钉机器人 Webhook 不能为空")
        self.webhook = webhook.strip()
        self.secret = secret.strip()

    def _signed_url(self) -> str:
        if not self.secret:
            return self.webhook
        timestamp = str(round(time.time() * 1000))
        string_to_sign = f"{timestamp}\n{self.secret}"
        digest = hmac.new(
            self.secret.encode("utf-8"),
            string_to_sign.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
        sign = quote_plus(base64.b64encode(digest))
        separator = "&" if "?" in self.webhook else "?"
        return f"{self.webhook}{separator}timestamp={timestamp}&sign={sign}"

    def send(self, message: OutboundMessage) -> DeliveryReceipt:
        text = message.body
        if message.link_url:
            text = f"{text}\n\n[{message.link_text}]({message.link_url})"
        # @手机号要求正文中出现对应文本才会真正在消息里圈人
        mobiles = [m.strip() for m in (message.at_mobiles or []) if m.strip()]
        if mobiles:
            text = f"{text}\n\n{' '.join(f'@{m}' for m in mobiles)}"
        payload = {
            "msgtype": "markdown",
            "markdown": {"title": message.title, "text": f"### {message.title}\n{text[:MAX_CHARS]}"},
        }
        if mobiles:
            payload["at"] = {"atMobiles": mobiles, "isAtAll": False}
        data = post_json(self._signed_url(), payload)
        code = data.get("errcode")
        if code == 0:
            return DeliveryReceipt(ok=True, raw=data)
        hint = "（触发限流，稍后重试）" if code == 130101 else ""
        return DeliveryReceipt(
            ok=False,
            error=f"钉钉返回 {code}：{data.get('errmsg', '未知错误')}{hint}",
            raw=data,
        )
