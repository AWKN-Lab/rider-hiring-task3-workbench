#!/usr/bin/env python3
"""导出 OpenAPI 文档到 openapi.json（契约测试同时校验该文档的关键端点）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402

out = Path(__file__).resolve().parents[1] / "openapi.json"
out.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2), "utf-8")
print(f"openapi.json 导出完成：{out}（{len(app.openapi()['paths'])} 个端点）")
