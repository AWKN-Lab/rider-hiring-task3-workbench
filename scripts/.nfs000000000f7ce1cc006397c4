#!/usr/bin/env python3
"""AC3 压测：asyncio 50 并发抢同一站点最后 5 个名额，输出「成功恰好 5」。

用法：
    python3 scripts/stress_booking.py --api http://localhost:8077
    （或 --direct 直连数据库执行，默认 DATABASE_URL）
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CONCURRENCY = 50
CAPACITY = 5


async def run_api(base_url: str) -> dict:
    import httpx
    async with httpx.AsyncClient(timeout=30) as client:
        org = (await client.post(f"{base_url}/orgs",
                                 json={"name": "stress"})).json()
        recruiters = [{"org_id": org["id"], "name": f"R{i}"} for i in range(3)]
        for r in recruiters:
            await client.post(f"{base_url}/recruiters", json=r)
        leads = [{"name": f"压测线索{i:03d}", "phone": f"136{i:08d}"}
                 for i in range(CONCURRENCY)]
        imp = (await client.post(f"{base_url}/leads/import",
                                 json={"org_id": org["id"], "leads": leads})).json()
        cands = (await client.get(f"{base_url}/candidates?org_id={org['id']}&limit=100")).json()["items"]
        assert imp["imported"] == CONCURRENCY, f"线索导入数量异常: {imp}"
        site = (await client.post(f"{base_url}/sites", json={
            "org_id": org["id"], "name": "压测站点",
            "capacity": CAPACITY})).json()

        async def book(cand_id):
            resp = await client.post(f"{base_url}/bookings", json={
                "org_id": org["id"], "site_id": site["id"],
                "candidate_id": cand_id})
            return "ok" if resp.status_code == 201 else "reject"

        results = await asyncio.gather(*[book(c["id"]) for c in cands])
        return summarize(results)


async def run_direct() -> dict:
    from app.db import make_engine, make_sessionmaker
    from app.models import Candidate, Org, Site
    from app.services.bookings import SoldOutError, book_slot

    url = os.environ.get(
        "DATABASE_URL", "postgresql+asyncpg://rider:rider@localhost:5432/rider")
    engine = make_engine(url)
    sessionmaker = make_sessionmaker(engine)

    async with sessionmaker() as s:
        org = Org(name="stress-direct")
        s.add(org)
        await s.flush()
        site = Site(org_id=org.id, name="压测站点", capacity=CAPACITY)
        s.add(site)
        cands = [Candidate(org_id=org.id, name=f"c{i}", phone=f"135{i:08d}")
                 for i in range(CONCURRENCY)]
        s.add_all(cands)
        await s.commit()
        org_id, site_id = org.id, site.id
        cand_ids = [c.id for c in cands]

    async def book(cid):
        async with sessionmaker() as session:
            try:
                await book_slot(session, org_id, site_id, cid)
                return "ok"
            except SoldOutError:
                return "reject"

    results = await asyncio.gather(*[book(c) for c in cand_ids])
    await engine.dispose()
    return summarize(results)


def summarize(results: list[str]) -> dict:
    ok = results.count("ok")
    rejected = results.count("reject")
    passed = ok == CAPACITY and rejected == CONCURRENCY - CAPACITY
    print(f"并发请求数     : {CONCURRENCY}")
    print(f"站点剩余名额   : {CAPACITY}")
    print(f"成功预约数     : {ok}")
    print(f"被拒（已抢空） : {rejected}")
    print(f"结论           : {'PASS（成功恰好 5，不超卖）' if passed else 'FAIL'}")
    return {"ok": ok, "rejected": rejected, "passed": passed}


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default=None, help="对运行中的 API 压测，如 http://localhost:8077")
    ap.add_argument("--direct", action="store_true", help="直连数据库压测")
    args = ap.parse_args()
    if args.api:
        result = await run_api(args.api.rstrip("/"))
    else:
        result = await run_direct()
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
