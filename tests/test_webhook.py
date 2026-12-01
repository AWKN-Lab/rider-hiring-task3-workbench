"""AC4：Webhook —— HMAC 签名、指数退避重试、重复投递幂等（mock 接收端用例）。"""
from __future__ import annotations

import json
import time

from sqlalchemy import select

from app.models import Event, WebhookDelivery, WebhookSubscription
from app.services.webhooks import (dispatch_event, sign_payload,
                                   verify_payload)


def _event(org_id: str) -> Event:
    return Event(org_id=org_id, type="candidate.status_changed",
                 aggregate_type="candidate", aggregate_id="agg-1",
                 payload={"from": "new", "to": "contacted"})


# ---------- 签名 ----------
def test_hmac_signature_roundtrip():
    body = json.dumps({"hello": "世界"}).encode()
    sig = sign_payload("s3cret", body)
    assert sig.startswith("t=") and ",v1=" in sig
    assert verify_payload("s3cret", body, sig)
    assert not verify_payload("wrong", body, sig)          # 密钥错误
    tampered = body + b"x"
    assert not verify_payload("s3cret", tampered, sig)     # 篡改报文
    stale = sign_payload("s3cret", body, timestamp=int(time.time()) - 10_000)
    assert not verify_payload("s3cret", body, stale)       # 过期时间戳（>300s）


# ---------- 重试（指数退避） ----------
async def test_retry_with_exponential_backoff(db, client):
    org = (await client.post("/orgs", json={"name": "o"})).json()
    sub = WebhookSubscription(org_id=org["id"], url="http://mock/receive",
                              secret="s3cret-key")
    db.add(sub)
    event = _event(org["id"])
    db.add(event)
    await db.commit()
    await db.refresh(event)

    attempts_log = []

    async def flaky_transport(url, headers, body):
        attempts_log.append(1)
        if len(attempts_log) < 3:      # 前两次失败（500）
            return 500, "down"
        return 200, "ok"

    result = await dispatch_event(db, sub, event, flaky_transport,
                                  max_attempts=4, backoff_base=0.01)
    assert result.ok is True
    assert result.attempts == 3        # 第 3 次成功

    delivery = (await db.execute(
        select(WebhookDelivery).where(
            WebhookDelivery.subscription_id == sub.id))).scalar_one()
    assert delivery.status == "success"
    assert delivery.attempt == 3
    assert delivery.last_status_code == 200


async def test_retry_gives_up_after_max_attempts(db, client):
    org = (await client.post("/orgs", json={"name": "o"})).json()
    sub = WebhookSubscription(org_id=org["id"], url="http://mock/receive",
                              secret="s3cret-key")
    db.add(sub)
    event = _event(org["id"])
    db.add(event)
    await db.commit()

    async def always_down(url, headers, body):
        return 500, "down"

    result = await dispatch_event(db, sub, event, always_down,
                                  max_attempts=3, backoff_base=0.01)
    assert result.ok is False and result.attempts == 3
    delivery = (await db.execute(select(WebhookDelivery))).scalar_one()
    assert delivery.status == "failed"


# ---------- 幂等 ----------
async def test_duplicate_delivery_is_idempotent(db, client):
    org = (await client.post("/orgs", json={"name": "o"})).json()
    sub = WebhookSubscription(org_id=org["id"], url="http://mock/receive",
                              secret="s3cret-key")
    db.add(sub)
    event = _event(org["id"])
    db.add(event)
    await db.commit()

    sends = []

    async def transport(url, headers, body):
        sends.append(headers["X-Event-Id"])
        return 200, "ok"

    first = await dispatch_event(db, sub, event, transport)
    assert first.ok and not first.skipped
    second = await dispatch_event(db, sub, event, transport)
    assert second.skipped is True                 # 已成功 → 跳过，不重发
    assert len(sends) == 1                        # 接收端只收到一次

    # 幂等键唯一约束：(subscription_id, event_id) 唯一
    delivery = (await db.execute(select(WebhookDelivery))).scalar_one()
    assert delivery.idempotency_key == f"{sub.id}:{event.id}"


async def test_mock_receiver_validates_signature_and_dedups(client):
    """应用内 mock 接收端：签名校验 + X-Event-Id 幂等去重。"""
    await client.post("/mock/webhook/reset")
    body = json.dumps({"id": "evt-1", "type": "candidate.status_changed"}).encode()
    secret = "shared-secret"
    headers = {"X-Event-Id": "evt-1",
               "X-Webhook-Signature": sign_payload(secret, body)}

    r1 = await client.post("/mock/webhook?secret=shared-secret",
                           content=body, headers=headers)
    assert r1.json() == {"received": True, "event_id": "evt-1"}

    r2 = await client.post("/mock/webhook?secret=shared-secret",
                           content=body, headers=headers)
    assert r2.json() == {"deduplicated": True, "event_id": "evt-1"}

    bad = dict(headers, **{"X-Webhook-Signature": "t=0,v1=deadbeef"})
    r3 = await client.post("/mock/webhook?secret=shared-secret",
                           content=body, headers=bad)
    assert r3.status_code == 400

    inbox = (await client.get("/mock/webhook/inbox")).json()["items"]
    assert len(inbox) == 1                        # 重复投递只入收件箱一次
