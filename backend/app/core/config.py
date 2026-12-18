"""统一配置入口：所有可调参数都从项目根 .env 读取，代码里不再散落硬编码。

合规约定：
- 敏感值（AI 密钥）用 SecretStr 包裹，打印 settings、日志、异常堆栈都不会带出明文；
- 生产模式（DEVELOPMENT=false）启动即校验关键配置，配置自相矛盾时直接拒绝启动；
- 新增配置项必须同步补到 .env.example，并在 .env 里显式写明，不依赖默认值兜底。
"""

from pathlib import Path

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
_LOCAL_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---------- 基础 ----------
    app_name: str = "IP Copilot"
    database_url: str = ""
    data_dir: Path = ROOT_DIR / "runtime" / "data"
    upload_dir: Path = ROOT_DIR / "runtime" / "uploads"
    backup_dir: Path = ROOT_DIR / "runtime" / "backups"
    log_dir: Path = ROOT_DIR / "runtime" / "logs"

    # ---------- 安全 ----------
    # 开发环境使用 http，Cookie 不加 Secure；生产必须设为 false 并启用 HTTPS
    development: bool = True
    # 允许跨域访问的前端来源，多个用英文逗号分隔；生产环境填实际域名
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    # 登录会话有效期（小时）
    session_hours: int = 12
    # 部署在可信反向代理（Nginx 等）后时设为 true，才会采信 X-Forwarded-For 取真实 IP
    trust_proxy: bool = False
    # 登录风控：窗口内失败达到上限后临时锁定该账号
    login_max_failures: int = 5
    login_window_minutes: int = 15
    login_lock_minutes: int = 15

    # ---------- 上传与导入 ----------
    max_upload_bytes: int = 50 * 1024 * 1024
    max_import_bytes: int = 20 * 1024 * 1024

    # ---------- 日志 ----------
    log_max_bytes: int = 5 * 1024 * 1024
    log_backup_count: int = 5

    # ---------- AI（可选，留空则回退本地规则） ----------
    ai_base_url: str = "https://api.agnes-ai.cn/v1"
    ai_api_key: SecretStr = SecretStr("")
    ai_model: str = "agnes-3.0-flash"
    # 可在 AI 助手中切换的模型列表：逗号分隔（如 glm-5.3-flash,glm-4.7-flash），
    # 或 JSON 数组做逐模型覆盖（model/label/base_url/api_key/thinking）；
    # 留空时仅提供 AI_MODEL 一个模型。密钥仍统一放在 .env，不进数据库。
    ai_models: SecretStr = SecretStr("")
    # GLM 思考档位：low/high/max 降低思考开销；disabled 关闭思考；留空不带该参数
    ai_thinking: str = "low"
    ai_timeout: float = 60.0
    ai_timezone: str = "Asia/Shanghai"
    ai_weather_city: str = "Hangzhou"

    # ---------- 通知 ----------
    # 消息通知里附带的跳转链接前缀，例如 https://ip.example.com；留空则不带链接
    public_base_url: str = ""

    # ---------- 钉钉扫码登录（可选，三项留空则登录页不显示钉钉入口） ----------
    # 钉钉开放平台「企业内部应用」的 AppKey / AppSecret
    dingtalk_app_key: str = ""
    dingtalk_app_secret: SecretStr = SecretStr("")
    # 回调地址，需与钉钉后台配置一致，例如 https://ip.example.com/api/v1/auth/dingtalk/callback
    dingtalk_redirect_uri: str = ""
    # 企业 CorpId（可选，预留）
    dingtalk_corp_id: str = ""

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        """生产模式下拒绝本地地址类配置，避免「以为配好了其实没配」。"""
        if self.development:
            return self
        if not self.cors_origin_list:
            raise ValueError("生产模式必须配置 CORS_ORIGINS")
        for origin in self.cors_origin_list:
            if any(host in origin for host in _LOCAL_HOSTS):
                raise ValueError(
                    f"生产模式（DEVELOPMENT=false）下 CORS_ORIGINS 不能包含本地地址：{origin}"
                )
        if self.session_hours <= 0 or self.session_hours > 24 * 30:
            raise ValueError("SESSION_HOURS 需在 1 ~ 720 小时之间")
        return self

    @property
    def is_development(self) -> bool:
        return self.development

    @property
    def ai_key(self) -> str:
        """取出 AI 密钥明文，仅在发起外部请求时使用。"""
        return self.ai_api_key.get_secret_value().strip()

    @property
    def dingtalk_secret_value(self) -> str:
        return self.dingtalk_app_secret.get_secret_value().strip()

    @property
    def dingtalk_enabled(self) -> bool:
        return bool(
            self.dingtalk_app_key.strip()
            and self.dingtalk_secret_value
            and self.dingtalk_redirect_uri.strip()
        )

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url.strip():
            return self.database_url.strip()
        db_path = (self.data_dir / "ip_copilot.db").resolve()
        return f"sqlite:///{db_path.as_posix()}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    def ensure_runtime_dirs(self) -> None:
        for path in (self.data_dir, self.upload_dir, self.backup_dir, self.log_dir):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
