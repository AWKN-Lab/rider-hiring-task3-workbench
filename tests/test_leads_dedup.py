"""AC1：线索导入 —— 100 条合成线索（含重复）去重后数量正确，轮询分配生效。"""
from __future__ import annotations

import random

from sqlalchemy import select

from app.models import Candidate
from app.services.leads import import_leads, normalize_phone


def make_100_leads(seed: int = 2026) -> list[dict]:
    """70 个唯一线索 + 30 条重复（打乱顺序），共 100 条。"""
    rng = random.Random(seed)
    unique = [{"name": f"线索_{i:03d}", "phone": f"138{i:08d}",
               "city": rng.choice(["杭州", "上海", "北京"]), "source": "synthetic"}
              for i in range(70)]
    dups = [dict(rng.choice(unique)) for _ in range(30)]
    # 重复条目换不同写法：+86 前缀 / 带连字符，归一化后仍是同一条
    for d in rng.sample(dups, k=min(10, len(dups))):
        d["phone"] = "+86 " + d["phone"][:3] + "-" + d["phone"][3:]
    all_rows = unique + dups
    rng.shuffle(all_rows)
    return all_rows


def test_normalize_phone():
    assert normalize_phone("138 0000-1111") == "13800001111"
    assert normalize_phone("+8613800001111") == "13800001111"
    assert normalize_phone("8613800001111") == "13800001111"


async def test_import_100_with_dedup_and_assignment(db, client):
    org = (await client.post("/orgs", json={"name": "o"})).json()
    for name in ("赵招聘", "钱招聘", "孙招聘"):
        await client.post("/recruiters", json={"org_id": org["id"], "name": name})

    rows = make_100_leads()
    assert len(rows) == 100

    result = await import_leads(db, org["id"], rows)
    assert result["total"] == 100
    assert result["imported"] == 70          # 去重后数量正确
    assert result["duplicates"] == 30

    # 数据库唯一约束兜底：重复导入同一批不再新增
    again = await import_leads(db, org["id"], rows)
    assert again["imported"] == 0 and again["duplicates"] == 100

    total = len((await db.execute(
        select(Candidate).where(Candidate.org_id == org["id"]))).scalars().all())
    assert total == 70

    # 分配规则生效：3 名活跃招聘者轮询，每人 23/23/24，差值 ≤ 1
    counts = sorted((await _assignment(db, org["id"])).values())
    assert counts == [23, 23, 24]
    assert sum(counts) == 70


async def _assignment(db, org_id: str) -> dict[str, int]:
    from app.services.leads import assignment_counts
    return await assignment_counts(db, org_id)
