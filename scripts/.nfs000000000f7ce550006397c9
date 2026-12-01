#!/usr/bin/env python3
"""生成 100 条合成线索（含重复）并通过 API 导入，用于 docker compose 演示。

用法：python3 scripts/seed_leads.py --api http://localhost:8077
"""
from __future__ import annotations

import argparse
import asyncio
import random
import sys


def make_leads(n: int = 100, unique: int = 70, seed: int = 2026) -> list[dict]:
    rng = random.Random(seed)
    base = [{"name": f"线索_{i:03d}", "phone": f"138{i:08d}",
             "city": rng.choice(["杭州", "上海", "北京", "广州"]),
             "source": "synthetic"} for i in range(unique)]
    rows = base + [dict(rng.choice(base)) for _ in range(n - unique)]
    rng.shuffle(rows)
    return rows


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8077")
    ap.add_argument("--org", default="演示站点")
    args = ap.parse_args()
    import httpx
    async with httpx.AsyncClient(timeout=30) as client:
        org = (await client.post(f"{args.api}/orgs",
                                 json={"name": args.org})).json()
        for name in ("招聘员甲", "招聘员乙", "招聘员丙"):
            await client.post(f"{args.api}/recruiters",
                              json={"org_id": org["id"], "name": name})
        result = (await client.post(f"{args.api}/leads/import", json={
            "org_id": org["id"], "leads": make_leads()})).json()
        print(f"导入完成：总数 {result['total']}，"
              f"去重后入库 {result['imported']}，重复 {result['duplicates']}")
        print(f"org_id={org['id']}  → 打开 {args.api}/workbench?org_id={org['id']} 查看（带个人水印）")
        return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
