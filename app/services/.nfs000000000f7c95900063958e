"""线索导入：手机号归一化去重 + 分配规则（活跃招聘者轮询）。"""
from __future__ import annotations

import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Candidate, Recruiter


def normalize_phone(raw: str) -> str:
    """归一化：去空白/连字符，保留数字与前导+；86 前缀去掉。"""
    digits = re.sub(r"[\s\-()]", "", str(raw or ""))
    if digits.startswith("+86"):
        digits = digits[3:]
    elif digits.startswith("86") and len(digits) == 13:
        digits = digits[2:]
    return digits


def dedup_key(org_id: str, phone: str) -> str:
    return f"{org_id}:{normalize_phone(phone)}"


async def import_leads(
    session: AsyncSession, org_id: str, rows: list[dict]
) -> dict:
    """批量导入线索。

    去重口径：同一 org 内归一化手机号唯一（数据库层 unique 约束兜底）。
    分配规则：按导入顺序对「活跃招聘者（按姓名稳定排序）」轮询分配。
    返回 {imported, duplicates, total}。
    """
    recruiters = (
        await session.execute(
            select(Recruiter)
            .where(Recruiter.org_id == org_id, Recruiter.active.is_(True),
                   Recruiter.deleted_at.is_(None))
            .order_by(Recruiter.name)
        )
    ).scalars().all()
    if not recruiters:
        raise ValueError("org has no active recruiters; assignment rule cannot run")

    existing_phones = set(
        (await session.execute(
            select(Candidate.phone).where(Candidate.org_id == org_id,
                                          Candidate.deleted_at.is_(None))
        )).scalars().all()
    )

    imported, duplicates = 0, 0
    assigned = 0  # 轮询序号只对成功导入的线索推进，保证分配均匀
    for i, row in enumerate(rows):
        phone = normalize_phone(row.get("phone", ""))
        name = str(row.get("name", "")).strip()
        if not phone or not name:
            duplicates += 1
            continue
        if phone in existing_phones:
            duplicates += 1
            continue
        recruiter = recruiters[assigned % len(recruiters)]  # 轮询分配
        assigned += 1
        session.add(Candidate(
            org_id=org_id, name=name, phone=phone,
            city=str(row.get("city", "")), source=str(row.get("source", "import")),
            status="new", assigned_recruiter_id=recruiter.id,
        ))
        existing_phones.add(phone)
        imported += 1
    await session.commit()
    return {"imported": imported, "duplicates": duplicates, "total": len(rows)}


async def assignment_counts(session: AsyncSession, org_id: str) -> dict[str, int]:
    """各招聘者名下线索数（用于验证轮询分配生效）。"""
    rows = (await session.execute(
        select(Recruiter.name, func.count(Candidate.id))
        .join(Candidate, Candidate.assigned_recruiter_id == Recruiter.id)
        .where(Candidate.org_id == org_id, Candidate.deleted_at.is_(None))
        .group_by(Recruiter.name)
    )).all()
    return {name: cnt for name, cnt in rows}
