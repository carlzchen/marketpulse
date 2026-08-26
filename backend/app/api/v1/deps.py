"""API 依赖：上下文装配 + Bearer 鉴权。"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from app.container import AppContext, build_app_context
from app.security import verify_token

ContextDep = Annotated[AppContext, Depends(build_app_context)]


def _get_current_user_id(authorization: Annotated[str | None, Header()] = None) -> int:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="缺少认证信息")
    token = authorization.split(" ", 1)[1].strip()
    user_id = verify_token(token)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="令牌无效或已过期")
    return user_id


CurrentUser = Annotated[int, Depends(_get_current_user_id)]
