"""认证：登录 / 鉴权校验。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.v1.deps import ContextDep
from app.db.models import User
from app.schemas.misc import LoginRequest, TokenOut
from app.security import create_token, verify_password

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=TokenOut)
async def login(body: LoginRequest, ctx: ContextDep) -> TokenOut:
    result = await ctx.session.execute(select(User).where(User.username == body.username))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    return TokenOut(token=create_token(user.id))
