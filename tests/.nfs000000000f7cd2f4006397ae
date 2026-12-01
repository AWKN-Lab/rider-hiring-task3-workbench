"""AC3：并发 50 个预约抢同一站点最后 5 个名额 —— 成功恰好 5，不超卖。"""
from __future__ import annotations

import asyncio

from sqlalchemy import func, select

from app.models import Booking, Event, Site
from app.services.bookings import SoldOutError, book_slot
from tests.conftest import engine, sessionmaker


async def _setup(db) -> tuple[str, str, list[str]]:
    from app.models import Org, Candidate
    org = Org(name="o")
    db.add(org)
    await db.flush()
    site = Site(org_id=org.id, name="文一路站点", capacity=5)
    db.add(site)
    cands = [Candidate(org_id=org.id, name=f"c{i}", phone=f"139{i:08d}")
             for i in range(50)]
    db.add_all(cands)
    await db.commit()
    return org.id, site.id, [c.id for c in cands]


async def test_50_concurrent_book_last_5_slots(db):
    org_id, site_id, cand_ids = await _setup(db)

    # 50 个并发协程，各自独立会话/事务，抢同一站点最后 5 个名额
    results = await asyncio.gather(*[
        _try_book(org_id, site_id, cid) for cid in cand_ids
    ])

    ok = [r for r in results if r == "ok"]
    sold_out = [r for r in results if r == "sold_out"]
    assert len(ok) == 5, f"应恰好成功 5 个，实际 {len(ok)}"
    assert len(sold_out) == 45

    # 落库核对：预约恰好 5 条，金额以分存整数
    n = (await db.execute(
        select(func.count(Booking.id)).where(Booking.site_id == site_id)
    )).scalar_one()
    assert n == 5
    subsidies = (await db.execute(
        select(Booking.subsidy_cents).where(Booking.site_id == site_id)
    )).scalars().all()
    assert all(isinstance(v, int) and v == 5000 for v in subsidies)

    # 每次成功预约都产生了事件
    ev = (await db.execute(
        select(func.count(Event.id)).where(
            Event.type == "booking.created", Event.aggregate_type == "booking")
    )).scalar_one()
    assert ev == 5


async def _try_book(org_id: str, site_id: str, cand_id: str) -> str:
    async with sessionmaker() as session:
        try:
            await book_slot(session, org_id, site_id, cand_id)
            return "ok"
        except SoldOutError:
            return "sold_out"
