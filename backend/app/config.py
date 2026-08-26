"""统一配置入口：config.yaml（非敏感） + .env/环境变量（敏感）。

优先级：环境变量 > .env > config.yaml > 默认值。
业务代码一律通过 get_settings() 读取，禁止直接访问 os.environ。
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]
from pydantic import BaseModel
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parent.parent
CONFIG_YAML = BACKEND_DIR / "config.yaml"
ENV_FILE = BACKEND_DIR / ".env"


class NotifyConfig(BaseModel):
    """通知通道开关（对应 AD §8.1 notify 段）。"""

    app: bool = True
    email: bool = False
    sms: bool = False


class YamlSettingsSource(PydanticBaseSettingsSource):
    """从 config.yaml 读取配置，优先级低于环境变量与 .env 文件。"""

    def __init__(self, settings_cls: type[BaseSettings]) -> None:
        super().__init__(settings_cls)
        self._data: dict[str, Any] = {}
        if CONFIG_YAML.exists():
            with CONFIG_YAML.open("r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f) or {}
            if isinstance(loaded, dict):
                self._data = loaded

    def get_field_value(self, field: Any, field_name: str) -> tuple[Any, str, bool]:
        # YAML 值已是解析后的类型，is_complex=True 避免二次 JSON 解码
        return self._data.get(field_name), field_name, True

    def __call__(self) -> dict[str, Any]:
        return {k: v for k, v in self._data.items() if k in self.settings_cls.model_fields}


class Settings(BaseSettings):
    """全局配置模型。字段 = config.yaml 键 + .env 键 的并集。"""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    # ── 数据源与行情（非敏感，config.yaml）──────────────
    data_provider: str = "akshare"  # akshare | ashare | (Pro) wind/tickdb
    poll_seconds: int = 5  # 交易时段行情轮询间隔
    trading_hours: list[list[str]] = [["09:30", "11:30"], ["13:00", "15:00"]]
    rsi_period: int = 14  # RSI 计算周期

    # ── 筛选（非敏感）──────────────────────────────
    filter_result_limit: int = 200  # 筛选结果最大返回条数

    # ── 通知（非敏感）──────────────────────────────
    notify: NotifyConfig = NotifyConfig()

    # ── 数据库（敏感，.env）────────────────────────
    database_url: str = "sqlite+aiosqlite:///./app.db"

    # ── 应用与管理员（敏感）────────────────────────
    app_secret: str = "please-change-me"
    admin_username: str = "dad"
    admin_password: str = "please-change-me"

    # ── SMTP 邮件通知（敏感，可选）──────────────────
    smtp_host: str | None = None
    smtp_port: int = 465
    smtp_user: str | None = None
    smtp_password: str | None = None

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # 优先级从高到低：env > .env > config.yaml > init(默认)
        return (env_settings, dotenv_settings, YamlSettingsSource(settings_cls), init_settings)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    logger.info(
        "配置加载完成: data_provider=%s, db=%s, poll=%ss",
        settings.data_provider,
        settings.database_url.split("://", 1)[0],
        settings.poll_seconds,
    )
    return settings
