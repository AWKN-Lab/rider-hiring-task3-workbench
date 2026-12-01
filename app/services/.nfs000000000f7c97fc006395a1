"""Webhook 投递：HMAC-SHA256 签名 + 指数退避重试 + 投递幂等。

- 签名：`X-Webhook-Signature: t=<unix秒>,v1=<HMAC-SHA256(secret, f"{t}.{body}")>`
- 重试：指数退避 base*2^n，最多 WEBHOOK_MAX_ATTEMPTS 次尝试；
- 幂等：投递幂等键 = f"{subscription_id}:{event_id}"，数据库唯一约束兜底；
  已 success 的投递再次 dispatch 直接跳过，不重复发送。
"""
from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import WEBHOOK_BACKOFF_BASE, WEBHOOK_MAX_ATTEMPTS
from ..models import Event, WebhookDelivery, WebhookSubscription


def sign_payload(secret: str, body: bytes, timestamp: int | None = None) -> str:
    t = int(time.time()) if timestamp is None else timestamp
    mac = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={t},v1={mac}"


def verify_payload(secret: str, body: bytes, signature: str, tolerance: int = 300) -> bool:
    try:
        parts = dict(p.split("=", 1) for p in signature.split(","))
        t, v1 = int(parts["t"]), parts["v1"]
    except Exception:
        return False
    if abs(time.time() - t) > tolerance:
        return False
    expect = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expect, v1)


@dataclass
class DeliveryResult:
    ok: bool
    attempts: int
    status_code: int | None
    skipped: bool = False


async def dispatch_event(
    session: AsyncSession,
    subscription: WebhookSubscription,
    event: Event,
    transport,
    max_attempts: int | None = None,
    backoff_base: float | None = None,
) -> DeliveryResult:
    """投递事件到订阅端。

    transport: async callable(url, headers, body_bytes) -> (status_code, response_body)
    （生产为 httpx；测试注入 mock 接收端。）
    """
    max_attempts = max_attempts or WEBHOOK_MAX_ATTEMPTS
    backoff_base = WEBHOOK_BACKOFF_BASE if backoff_base is None else backoff_base

    idem_key = f"{subscription.id}:{event.id}"
    existing = (await session.execute(
        select(WebhookDelivery).where(WebhookDelivery.idempotency_key == idem_key)
    )).scalar_one_or_none()
    if existing is not None and existing.status == "success":
        return DeliveryResult(ok=True, attempts=existing.attempt,
                              status_code=existing.last_status_code, skipped=True)

    if existing is not None:
        delivery = existing
    else:
        delivery = WebhookDelivery(
            org_id=subscription.org_id, subscription_id=subscription.id,
            event_id=event.id, idempotency_key=idem_key, status="pending")
        session.add(delivery)

    body = _event_body(event)
    headers_base = {
        "Content-Type": "application/json",
        "X-Event-Id": event.id,               # 接收端幂等键
        "X-Event-Type": event.type,
        "X-Webhook-Signature": sign_payload(subscription.secret, body),
    }

    status_code, ok = None, False
    for attempt in range(1, max_attempts + 1):
        try:
            status_code, resp_body = await transport(subscription.url, headers_base, body)
            ok = 200 <= status_code < 300
        except Exception:
            status_code, ok = None, False
        delivery.attempt = attempt
        delivery.last_status_code = status_code
        if ok:
            delivery.status = "success"
            delivery.next_retry_at = None
            break
        delivery.status = "failed"
        if attempt < max_attempts:
            delay = backoff_base * (2 ** (attempt - 1))
            delivery.next_retry_at = _utc_in(delay)
            await session.commit()
            await _sleep(delay)
    await session.commit()
    return DeliveryResult(ok=ok, attempts=delivery.attempt, status_code=status_code)


def _event_body(event: Event) -> bytes:
    import json
    return json.dumps({
        "id": event.id, "type": event.type,
        "aggregate_type": event.aggregate_type, "aggregate_id": event.aggregate_id,
        "payload": event.payload, "created_at": event.created_at.isoformat(),
    }, ensure_ascii=False).encode()


def _utc_in(seconds: float):
    from datetime import datetime, timedelta, timezone
    return datetime.now(timezone.utc) + timedelta(seconds=seconds)


async def _sleep(seconds: float):
    import asyncio
    await asyncio.sleep(seconds)


async def pending_deliveries(session: AsyncSession) -> list[WebhookDelivery]:
    return list((await session.execute(
        select(WebhookDelivery).where(WebhookDelivery.status == "failed")
    )).scalars().all())
