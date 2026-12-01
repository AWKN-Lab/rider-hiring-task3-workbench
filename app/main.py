"""FastAPI 入口：python3 -m uvicorn app.main:app --port 8077"""
from __future__ import annotations

from fastapi import FastAPI

from .api import router

app = FastAPI(
    title="Rider Hiring Workbench API",
    version="1.0.0",
    description="任务 3/5：招聘工作台与业务服务（线索去重分配 / 候选人状态机 / 并发预约不超卖 / Webhook / 掩码与保险箱）",
)

app.include_router(router)
