"""ORM 基类：所有模型统一继承 Base（对应 AD §5.2）。"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """项目统一 ORM 基类。"""
