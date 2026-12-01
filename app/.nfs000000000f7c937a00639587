"""异步引擎与会话工厂。

生产/验收用 PostgreSQL 16（asyncpg）；未配置 DATABASE_URL 时回退 SQLite（aiosqlite），
保证干净机器也能跑通等价路径（并发用例在 verification.md 中以真 PostgreSQL 为准）。
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import DATABASE_URL


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None):
    url = url or DATABASE_URL
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = 20
        kwargs["max_overflow"] = 40
    return create_async_engine(url, **kwargs)


def make_sessionmaker(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
