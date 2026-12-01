"""站点预约：并发不超卖。

方案：数据库事务 + 行锁（SELECT ... FOR UPDATE 锁站点行），
在锁内校验「有效预约数 < capacity」再插入预约。
PostgreSQL READ COMMITTED 下，50 个并发事务在站点行上串行化，
成功数恰好等于剩余名额，绝不超卖（压测脚本 scripts/stress_booking.py）。
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Booking, Site
from .candidates import record_event

DEFAULT_SUBSIDY_CENTS = 5000  # ¥50.00 → 5000 分（金额以分存整数）


class SoldOutError(Exception):
    pass


async def book_slot(
    session: AsyncSession, org_id: str, site_id: str, candidate_id: str,
    subsidy_cents: int = DEFAULT_SUBSIDY_CENTS,
) -> Booking:
    async with session.begin():
        # 行锁：并发事务在此串行化
        site = (await session.execute(
            select(Site).where(Site.id == site_id, Site.org_id == org_id).with_for_update()
        )).scalar_one_or_none()
        if site is None:
            raise LookupError(f"site {site_id} not found")

        booked = (await session.execute(
            select(Booking).where(
                Booking.site_id == site_id, Booking.deleted_at.is_(None))
        )).scalars().all()
        if len(booked) >= site.capacity:
            raise SoldOutError(
                f"site {site_id} sold out: {len(booked)}/{site.capacity}")

        booking = Booking(org_id=org_id, site_id=site_id, candidate_id=candidate_id,
                          status="confirmed", subsidy_cents=subsidy_cents)
        session.add(booking)
        await session.flush()
        await record_event(
            session, org_id, type_="booking.created", aggregate_type="booking",
            aggregate_id=booking.id,
            payload={"site_id": site_id, "candidate_id": candidate_id,
                     "subsidy_cents": subsidy_cents})
    return booking
