"""密码哈希（pbkdf2_hmac，标准库实现；阶段10 登录复用）。"""

from __future__ import annotations

import hashlib
import hmac
import secrets

_ALGO = "pbkdf2"
_ITERATIONS = 200_000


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
