"""掩码工具：138****1234。"""
from __future__ import annotations


def mask_phone(phone: str) -> str:
    p = str(phone or "")
    if len(p) < 7:
        return "*" * len(p)
    return f"{p[:3]}****{p[-4:]}"
