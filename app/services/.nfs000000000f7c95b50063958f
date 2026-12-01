"""候选人业务：状态流转 + 每次变更产生事件。"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from .. import state_machine as sm
from ..models import Candidate, Event


async def record_event(session: AsyncSession, org_id: str, *,
                       type_: str, aggregate_type: str, aggregate_id: str,
                       payload: dict) -> Event:
    event = Event(org_id=org_id, type=type_, aggregate_type=aggregate_type,
                  aggregate_id=aggregate_id, payload=payload)
    session.add(event)
    await session.flush()
    return event


async def apply_transition(
    session: AsyncSession, candidate: Candidate, dst: str, actor: str,
    extra: dict | None = None,
) -> Candidate:
    """合法流转：更新状态并产生 candidate.status_changed 事件；非法流转抛 IllegalTransition。"""
    src = candidate.status
    sm.transition(src, dst)  # 非法直接抛
    candidate.status = dst
    payload = {"from": src, "to": dst, "actor": actor}
    if extra:
        payload.update(extra)
    await record_event(session, candidate.org_id, type_="candidate.status_changed",
                       aggregate_type="candidate", aggregate_id=candidate.id,
                       payload=payload)
    await session.commit()
    return candidate
