"""ORM 模型（对应 AD §5.1 ER 图 / §5.2 SQLAlchemy 模型要点）。

说明：alerts.filter_ref 使用字符串引用（"preset:xxx" / "custom:{id}"），
以同时支持预设方案（代码内置）与自定义方案（DB 行），
这是对 AD 中 filter_id 外键设计的一处务实微调。
stock_daily 采用 (code, time) 复合主键，time 为 TimescaleDB 分区键预留。
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    """无时区 UTC 时间（SQLite 存储友好，避免 3.12 utcnow 弃用警告）。"""
    return datetime.now(UTC).replace(tzinfo=None)


class TimestampMixin:
    """所有业务表统一审计字段。"""

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow)


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)


class Filter(Base, TimestampMixin):
    """自定义筛选方案。"""

    __tablename__ = "filters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    groups_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)


class Alert(Base, TimestampMixin):
    """定时提醒任务。"""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    filter_ref: Mapped[str] = mapped_column(String(64), nullable=False)  # preset:xxx | custom:{id}
    time: Mapped[str] = mapped_column(String(5), nullable=False)  # "09:35"
    weekdays: Mapped[list[int]] = mapped_column(
        JSON, nullable=False, default=lambda: [1, 2, 3, 4, 5]
    )
    notify_app: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_email: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AlertResult(Base):
    """定时提醒执行结果。"""

    __tablename__ = "alert_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("alerts.id"), nullable=False, index=True
    )
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    match_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    top_codes_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)


class DailyBar(Base):
    """日线数据（时序，复合主键 code+time；预留分区键）。"""

    __tablename__ = "stock_daily"

    code: Mapped[str] = mapped_column(String(6), primary_key=True)  # 分区键1
    time: Mapped[datetime] = mapped_column(DateTime, primary_key=True)  # 分区键2
    open: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    high: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    low: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    close: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    volume: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_gain: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    rsi: Mapped[float | None] = mapped_column(Float, nullable=True)


class Setting(Base):
    """用户设置（主键为 user_id）。"""

    __tablename__ = "settings"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)
    font_size: Mapped[str] = mapped_column(String(16), default="large", nullable=False)
    refresh_sec: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    notify_app: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_email: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
