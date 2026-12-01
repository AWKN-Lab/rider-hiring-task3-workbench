"""测试公共设施：独立测试库（真 PostgreSQL 16）+ 每用例截断 + ASGI 客户端。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://rider:rider@localhost:5432/rider_test")
# 必须在导入 app 之前设置：app.api 单例按 DATABASE_URL 建引擎
os.environ["DATABASE_URL"] = TEST_DB_URL

import asyncio  # noqa: E402

import asyncpg  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import make_engine, make_sessionmaker  # noqa: E402
from app.models import Base  # noqa: E402

engine = make_engine(TEST_DB_URL)
sessionmaker = make_sessionmaker(engine)

TABLES = ["vault_audit_logs", "webhook_deliveries", "webhook_subscriptions",
          "events", "bookings", "sites", "candidates", "recruiters", "orgs"]


def _ensure_test_db() -> None:
    """测试库不存在则创建（幂等）。"""
    admin_url = TEST_DB_URL.rsplit("/", 1)[0] + "/postgres"

    async def _create():
        conn = await asyncpg.connect(admin_url.replace("+asyncpg", ""))
        try:
            exists = await conn.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = $1",
                TEST_DB_URL.rsplit("/", 1)[1])
            if not exists:
                await conn.execute(
                    f'CREATE DATABASE "{TEST_DB_URL.rsplit("/", 1)[1]}"')
        finally:
            await conn.close()

    asyncio.run(_create())


_ensure_test_db()


async def _create_all_once():
    # 用一次性引擎建表，避免连接池绑定到临时事件循环
    eng = make_engine(TEST_DB_URL)
    try:
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    finally:
        await eng.dispose()


asyncio.run(_create_all_once())


@pytest_asyncio.fixture(autouse=True)
async def clean_db():
    yield
    async with engine.begin() as conn:
        await conn.execute(text(
            f"TRUNCATE {', '.join(TABLES)} CASCADE"))


@pytest_asyncio.fixture
async def db():
    async with sessionmaker() as session:
        yield session


@pytest_asyncio.fixture
async def client():
    from httpx import ASGITransport, AsyncClient
    from app.main import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
