"""配置（环境变量驱动，开发默认值落在本地 PG/Redis）。"""
from __future__ import annotations

import os


def env(key: str, default: str) -> str:
    return os.environ.get(key, default)


DATABASE_URL = env(
    "DATABASE_URL",
    "postgresql+asyncpg://rider:rider@localhost:5432/rider",
)
REDIS_URL = env("REDIS_URL", "redis://localhost:6379/0")
# 保险箱 mock：默认走进程内 mock（审计落库）；配置 VAULT_URL 后会额外回调外部 mock 服务
VAULT_URL = env("VAULT_URL", "")
# Webhook 重试：指数退避基数（秒）与最大尝试次数
WEBHOOK_BACKOFF_BASE = float(env("WEBHOOK_BACKOFF_BASE", "0.1"))
WEBHOOK_MAX_ATTEMPTS = int(env("WEBHOOK_MAX_ATTEMPTS", "4"))
