from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "IP Copilot"
    database_url: str = ""
    data_dir: Path = ROOT_DIR / "runtime" / "data"
    upload_dir: Path = ROOT_DIR / "runtime" / "uploads"
    backup_dir: Path = ROOT_DIR / "runtime" / "backups"

    ai_base_url: str = "https://api.agnes-ai.cn/v1"
    ai_api_key: str = ""
    ai_model: str = "agnes-3.0-flash"
    # GLM 思考档位：low/high/max 降低思考开销；disabled 关闭思考；留空不带该参数
    ai_thinking: str = "low"
    ai_timeout: float = 60.0
    ai_timezone: str = "Asia/Shanghai"
    ai_weather_city: str = "Hangzhou"

    # 消息通知里附带的跳转链接前缀，例如 https://ip.example.com；留空则不带链接
    public_base_url: str = ""

    # 开发环境使用 http，Cookie 不加 Secure；生产必须设为 false 并启用 HTTPS
    development: bool = True

    @property
    def is_development(self) -> bool:
        return self.development

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url.strip():
            return self.database_url.strip()
        db_path = (self.data_dir / "ip_copilot.db").resolve()
        return f"sqlite:///{db_path.as_posix()}"

    def ensure_runtime_dirs(self) -> None:
        for path in (self.data_dir, self.upload_dir, self.backup_dir):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
