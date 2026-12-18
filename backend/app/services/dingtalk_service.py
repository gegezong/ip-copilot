"""钉钉企业账号扫码登录（OAuth2 授权码模式）。

流程：
1. 前端调用 /auth/dingtalk/login-url 获取授权地址（带 HMAC 签名 state），
   浏览器跳转到钉钉授权页，桌面端自动呈现扫码登录二维码；
2. 钉钉回调 /auth/dingtalk/callback?code=&state=；
3. 后端用 code 换取用户 accessToken，再读取 unionId / 昵称；
4. 已绑定成员直接建立会话；未绑定成员需先账号密码登录后在用户菜单绑定钉钉。

配置全部来自 .env（DINGTALK_APP_KEY / DINGTALK_APP_SECRET / DINGTALK_REDIRECT_URI），
未配置时登录页不展示钉钉入口，相关接口返回明确提示。
"""

import base64
import hashlib
import hmac
import json
import time

import httpx

from app.core.config import settings
from app.services.auth_service import AuthError

AUTHORIZE_URL = "https://login.dingtalk.com/oauth2/auth"
TOKEN_URL = "https://api.dingtalk.com/v1.0/oauth2/userAccessToken"
USERINFO_URL = "https://api.dingtalk.com/v1.0/contact/users/me"
STATE_TTL_SECONDS = 600
_HTTP_TIMEOUT = 10.0


def is_enabled() -> bool:
    return settings.dingtalk_enabled


def _state_secret() -> str:
    secret = settings.dingtalk_secret_value
    if not secret:
        raise AuthError("钉钉扫码登录尚未配置")
    return secret


def build_state(action: str, *, redirect: str = "/dashboard", user_id: int | None = None) -> str:
    """生成带时间戳与 HMAC 签名的 state，防止回调被伪造或重放。"""
    payload = {
        "a": action,
        "r": redirect,
        "u": user_id,
        "t": int(time.time()),
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    data = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    signature = hmac.new(
        _state_secret().encode("utf-8"), data.encode("ascii"), hashlib.sha256
    ).hexdigest()[:32]
    return f"{data}.{signature}"


def parse_state(state: str) -> dict:
    try:
        data, signature = state.split(".", 1)
    except (ValueError, AttributeError) as exc:
        raise AuthError("钉钉登录状态无效，请重试") from exc
    expected = hmac.new(
        _state_secret().encode("utf-8"), data.encode("ascii"), hashlib.sha256
    ).hexdigest()[:32]
    if not hmac.compare_digest(signature, expected):
        raise AuthError("钉钉登录状态校验失败，请重试")
    try:
        padding = "=" * (-len(data) % 4)
        payload = json.loads(base64.urlsafe_b64decode(data + padding).decode("utf-8"))
    except Exception as exc:
        raise AuthError("钉钉登录状态无效，请重试") from exc
    if not isinstance(payload, dict) or int(payload.get("t", 0)) + STATE_TTL_SECONDS < int(time.time()):
        raise AuthError("钉钉登录已超时，请重新发起")
    return payload


def sanitize_redirect(redirect: str) -> str:
    """仅允许站内相对路径，避免开放重定向。"""
    value = (redirect or "").strip()
    if value.startswith("/") and not value.startswith("//"):
        return value
    return "/dashboard"


def build_authorize_url(state: str) -> str:
    from urllib.parse import urlencode

    params = {
        "redirect_uri": settings.dingtalk_redirect_uri.strip(),
        "response_type": "code",
        "client_id": settings.dingtalk_app_key.strip(),
        "scope": "openid",
        "state": state,
        "prompt": "consent",
    }
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code(code: str) -> str:
    """用授权码换取用户级 accessToken。"""
    response = httpx.post(
        TOKEN_URL,
        json={
            "clientId": settings.dingtalk_app_key.strip(),
            "clientSecret": settings.dingtalk_secret_value,
            "code": code,
            "grantType": "authorization_code",
        },
        timeout=_HTTP_TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    token = str(data.get("accessToken") or "").strip()
    if not token:
        raise AuthError("钉钉授权失败：未获取到访问令牌")
    return token


def fetch_user(access_token: str) -> dict:
    """读取钉钉当前授权用户信息。"""
    response = httpx.get(
        USERINFO_URL,
        headers={"x-acs-dingtalk-access-token": access_token},
        timeout=_HTTP_TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    return {
        "union_id": str(data.get("unionId") or "").strip(),
        "open_id": str(data.get("openId") or "").strip(),
        "nick": str(data.get("nick") or "").strip()[:64],
    }
