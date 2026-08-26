"""通知器工厂：按配置返回启用的通知通道（⑥ 通知抽象层装配）。"""

from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.core.contracts.notifier import Notifier
from app.notifiers.email_notifier import EmailNotifier
from app.notifiers.sms_notifier import SmsNotifier
from app.notifiers.ws_notifier import WSNotifier


@lru_cache
def get_notifiers() -> tuple[Notifier, ...]:
    """返回启用的通知通道（MVP：仅应用内 WS；阶段 B 扩展邮件/短信）。"""
    settings = get_settings()
    result: list[Notifier] = []
    if settings.notify.app:
        result.append(WSNotifier())
    if settings.notify.email:
        result.append(EmailNotifier())
    # SMS 需在 config 中显式启用（Pro）
    if settings.notify.sms:
        result.append(SmsNotifier())
    return tuple(result)
