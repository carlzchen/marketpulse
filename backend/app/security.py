"""密码哈希 + 登录令牌（HMAC 签名，标准库实现）。

令牌格式：base64url(payload).hex(hmac-sha256)，payload 含 uid 与过期时间。
MVP 单用户场景足够；Pro 阶段可平滑替换为 JWT。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from app.config import get_settings

_ALGO = "pbkdf2"
_ITERATIONS = 200_000
TOKEN_TTL_HOURS = 24 * 7


def hash_password(password: str) -> str:
    """返回自描述格式：pbkdf2${iterations}${salt_hex}${digest_hex}。"""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), _ITERATIONS)
    return f"{_ALGO}${_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """恒定时间比较，防止时序攻击；格式非法返回 False。"""
    try:
        _algo, iterations, salt, digest = stored.split("$")
        check = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), int(iterations)
        )
        return hmac.compare_digest(check.hex(), digest)
    except (ValueError, AttributeError):
        return False


# ── 登录令牌 ─────────────────────────────────────────────


def _sign(payload_b64: str) -> str:
    secret = get_settings().app_secret.encode()
    return hmac.new(secret, payload_b64.encode(), hashlib.sha256).hexdigest()


def create_token(user_id: int, expires_hours: int = TOKEN_TTL_HOURS) -> str:
    """签发登录令牌（默认 7 天有效）。"""
    payload: dict[str, Any] = {"uid": user_id, "exp": int(time.time()) + expires_hours * 3600}
    raw = json.dumps(payload, separators=(",", ":")).encode()
    payload_b64 = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return f"{payload_b64}.{_sign(payload_b64)}"


def verify_token(token: str) -> int | None:
    """校验令牌，返回 user_id；无效/过期返回 None。"""
    try:
        payload_b64, signature = token.split(".")
        if not hmac.compare_digest(_sign(payload_b64), signature):
            return None
        raw = base64.urlsafe_b64decode(payload_b64 + "=" * (-len(payload_b64) % 4))
        payload = json.loads(raw)
        if payload["exp"] < time.time():
            return None
        return int(payload["uid"])
    except (ValueError, KeyError, TypeError):
        return None
