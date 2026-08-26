"""阶段0 验证：配置加载与优先级。"""

from app.config import get_settings


def test_yaml_defaults_loaded() -> None:
    """config.yaml 的非敏感配置应被加载为默认值。"""
    settings = get_settings()
    assert settings.data_provider == "akshare"
    assert settings.poll_seconds == 5
    assert settings.rsi_period == 14
    assert settings.trading_hours == [["09:30", "11:30"], ["13:00", "15:00"]]
    assert settings.notify.app is True
    assert settings.notify.email is False


def test_database_url_from_env() -> None:
    """.env 中的数据库连接串应生效（SQLite 异步驱动）。"""
    settings = get_settings()
    assert settings.database_url.startswith("sqlite+aiosqlite")


def test_env_overrides_yaml(monkeypatch) -> None:
    """环境变量优先级应高于 config.yaml。"""
    monkeypatch.setenv("POLL_SECONDS", "10")
    get_settings.cache_clear()
    try:
        assert get_settings().poll_seconds == 10
    finally:
        get_settings.cache_clear()
