"""FastAPI 路由（契约 v1 · 任务 3/5 招聘工作台与业务服务）。"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import select

from . import state_machine as sm
from .db import make_engine, make_sessionmaker
from .masking import mask_phone
from .models import (Booking, Candidate, Event, Org, Recruiter, Site,
                     VaultAuditLog, WebhookDelivery, WebhookSubscription)
from .schemas import (BookingIn, CandidateListOut, CandidateOut, LeadImportIn,
                      OrgIn, RejectIn, RecruiterIn, RevealIn, RevealOut,
                      SiteIn, StatusIn, SubscriptionIn)
from .services import bookings as bookings_svc
from .services import candidates as candidates_svc
from .services import leads as leads_svc
from .services import webhooks as wh_svc
from .services.vault import VaultMock

router = APIRouter()

_engine = None
_sessionmaker = None
vault = VaultMock()


def _sm():
    global _engine, _sessionmaker
    if _sessionmaker is None:
        _engine = make_engine()
        _sessionmaker = make_sessionmaker(_engine)
    return _sessionmaker


async def _http_transport(url, headers, body):
    """生产 transport：httpx 异步 POST。"""
    import httpx
    async with httpx.AsyncClient(timeout=5) as client:
        resp = await client.post(url, headers=headers, content=body)
        return resp.status_code, resp.text


@router.get("/healthz")
async def healthz():
    return {"ok": True, "service": "rider-hiring-task3-workbench", "contract": "v1"}


@router.post("/orgs", status_code=201)
async def create_org(data: OrgIn):
    async with _sm()() as s:
        org = Org(name=data.name)
        s.add(org)
        await s.commit()
        return {"id": org.id, "name": org.name}


@router.post("/recruiters", status_code=201)
async def create_recruiter(data: RecruiterIn):
    async with _sm()() as s:
        r = Recruiter(org_id=data.org_id, name=data.name)
        s.add(r)
        await s.commit()
        return {"id": r.id, "org_id": r.org_id, "name": r.name}


@router.post("/leads/import")
async def import_leads(data: LeadImportIn):
    async with _sm()() as s:
        try:
            result = await leads_svc.import_leads(
                s, data.org_id, [r.model_dump() for r in data.leads])
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        return result


@router.get("/candidates", response_model=CandidateListOut)
async def list_candidates(org_id: str, limit: int = 50, offset: int = 0):
    """工作台列表：手机号默认掩码（138****1234）。"""
    async with _sm()() as s:
        rows = (await s.execute(
            select(Candidate).where(Candidate.org_id == org_id,
                                    Candidate.deleted_at.is_(None))
            .order_by(Candidate.created_at).offset(offset).limit(limit)
        )).scalars().all()
        return {"items": [CandidateOut.of(c).model_dump() for c in rows],
                "masked": True}


@router.get("/candidates/{candidate_id}")
async def get_candidate(candidate_id: str):
    async with _sm()() as s:
        c = (await s.execute(
            select(Candidate).where(Candidate.id == candidate_id,
                                    Candidate.deleted_at.is_(None))
        )).scalar_one_or_none()
        if c is None:
            raise HTTPException(404, "candidate not found")
        return CandidateOut.of(c).model_dump()


@router.post("/candidates/{candidate_id}/phone/reveal", response_model=RevealOut)
async def reveal_phone(candidate_id: str, data: RevealIn):
    """查看完整号码：必须填理由，经保险箱 mock 记录审计。"""
    async with _sm()() as s:
        c = (await s.execute(
            select(Candidate).where(Candidate.id == candidate_id,
                                    Candidate.deleted_at.is_(None))
        )).scalar_one_or_none()
        if c is None:
            raise HTTPException(404, "candidate not found")
        result = await vault.reveal_phone(
            s, org_id=c.org_id, actor=data.actor, candidate_id=c.id,
            reason=data.reason, phone=c.phone)
        return RevealOut(**result)


@router.post("/candidates/{candidate_id}/status")
async def change_status(candidate_id: str, data: StatusIn):
    async with _sm()() as s:
        c = (await s.execute(
            select(Candidate).where(Candidate.id == candidate_id,
                                    Candidate.deleted_at.is_(None))
        )).scalar_one_or_none()
        if c is None:
            raise HTTPException(404, "candidate not found")
        try:
            await candidates_svc.apply_transition(s, c, data.to, data.actor)
        except sm.IllegalTransition as e:
            raise HTTPException(
                409, detail={"error": "illegal_transition", "from": e.src,
                             "to": e.dst,
                             "allowed": sorted(sm.legal_targets(e.src))})
        return {"id": c.id, "status": c.status}


@router.post("/candidates/{candidate_id}/reject")
async def reject_candidate(candidate_id: str, data: RejectIn):
    """标记不合适：reason 必填（缺失 422，无法提交）。"""
    async with _sm()() as s:
        c = (await s.execute(
            select(Candidate).where(Candidate.id == candidate_id,
                                    Candidate.deleted_at.is_(None))
        )).scalar_one_or_none()
        if c is None:
            raise HTTPException(404, "candidate not found")
        try:
            await candidates_svc.apply_transition(
                s, c, sm.REJECTED, data.actor, extra={"reason": data.reason})
        except sm.IllegalTransition as e:
            raise HTTPException(
                409, detail={"error": "illegal_transition", "from": e.src,
                             "to": e.dst,
                             "allowed": sorted(sm.legal_targets(e.src))})
        return {"id": c.id, "status": c.status, "reason": data.reason}


@router.post("/sites", status_code=201)
async def create_site(data: SiteIn):
    async with _sm()() as s:
        site = Site(org_id=data.org_id, name=data.name,
                    address=data.address, capacity=data.capacity)
        s.add(site)
        await s.commit()
        return {"id": site.id, "capacity": site.capacity}


@router.post("/bookings", status_code=201)
async def create_booking(data: BookingIn):
    async with _sm()() as s:
        try:
            b = await bookings_svc.book_slot(s, data.org_id, data.site_id,
                                             data.candidate_id)
        except bookings_svc.SoldOutError as e:
            raise HTTPException(409, detail={"error": "sold_out", "message": str(e)})
        except LookupError as e:
            raise HTTPException(404, detail=str(e))
        return {"id": b.id, "site_id": b.site_id, "subsidy_cents": b.subsidy_cents}


@router.get("/events")
async def list_events(org_id: str, aggregate_id: str | None = None, limit: int = 100):
    async with _sm()() as s:
        q = select(Event).where(Event.org_id == org_id)
        if aggregate_id:
            q = q.where(Event.aggregate_id == aggregate_id)
        rows = (await s.execute(q.order_by(Event.created_at).limit(limit))).scalars().all()
        return {"items": [{"id": e.id, "type": e.type,
                           "aggregate_id": e.aggregate_id,
                           "payload": e.payload} for e in rows]}


@router.post("/webhooks/subscriptions", status_code=201)
async def create_subscription(data: SubscriptionIn):
    async with _sm()() as s:
        sub = WebhookSubscription(org_id=data.org_id, url=data.url,
                                  secret=data.secret)
        s.add(sub)
        await s.commit()
        return {"id": sub.id, "url": sub.url}


@router.post("/webhooks/dispatch")
async def dispatch_webhook(subscription_id: str, event_id: str):
    """投递事件（幂等：同一 (subscription, event) 成功后不再重发）。"""
    async with _sm()() as s:
        sub = (await s.execute(select(WebhookSubscription)
                               .where(WebhookSubscription.id == subscription_id)
                               )).scalar_one_or_none()
        if sub is None:
            raise HTTPException(404, "subscription not found")
        event = (await s.execute(select(Event).where(Event.id == event_id)
                                 )).scalar_one_or_none()
        if event is None:
            raise HTTPException(404, "event not found")
        result = await wh_svc.dispatch_event(s, sub, event, _http_transport)
        return {"ok": result.ok, "attempts": result.attempts,
                "status_code": result.status_code, "skipped": result.skipped}


@router.get("/webhooks/deliveries")
async def list_deliveries(org_id: str):
    async with _sm()() as s:
        rows = (await s.execute(
            select(WebhookDelivery).where(WebhookDelivery.org_id == org_id)
        )).scalars().all()
        return {"items": [{"id": d.id, "event_id": d.event_id, "attempt": d.attempt,
                           "status": d.status,
                           "idempotency_key": d.idempotency_key} for d in rows]}


# ---------- mock 接收端（测试用例的接收方，也是演示端点） ----------
_MOCK_INBOX: list[dict] = []
_MOCK_FAIL_TIMES = {"count": 0}


@router.post("/mock/webhook")
async def mock_webhook_receiver(request: Request):
    """mock 接收端：校验 HMAC 签名，按 X-Event-Id 幂等去重，可注入失败。"""
    body = await request.body()
    signature = request.headers.get("X-Webhook-Signature", "")
    event_id = request.headers.get("X-Event-Id", "")
    fail_mode = request.query_params.get("fail", "")
    if fail_mode == "always":
        return JSONResponse(status_code=500, content={"error": "mock receiver down"})
    if fail_mode == "once" and _MOCK_FAIL_TIMES["count"] == 0:
        _MOCK_FAIL_TIMES["count"] += 1
        return JSONResponse(status_code=500, content={"error": "mock receiver flaky"})
    secret = request.query_params.get("secret", "")
    if secret and not wh_svc.verify_payload(secret, body, signature):
        return JSONResponse(status_code=400, content={"error": "bad signature"})
    if event_id and any(m["event_id"] == event_id for m in _MOCK_INBOX):
        return {"deduplicated": True, "event_id": event_id}
    payload = json.loads(body) if body else {}
    _MOCK_INBOX.append({"event_id": event_id, "payload": payload})
    return {"received": True, "event_id": event_id}


@router.get("/mock/webhook/inbox")
async def mock_webhook_inbox():
    return {"items": _MOCK_INBOX}


@router.post("/mock/webhook/reset")
async def mock_webhook_reset():
    _MOCK_INBOX.clear()
    _MOCK_FAIL_TIMES["count"] = 0
    return {"ok": True}


# ---------- 工作台页面（个人水印） ----------
@router.get("/workbench", response_class=HTMLResponse)
async def workbench_page(user: str = "访客", emp: str = "GUEST"):
    html = (Path(__file__).parent / "web" / "workbench.html").read_text("utf-8")
    html = html.replace("{{WATERMARK_USER}}", user).replace("{{WATERMARK_EMP}}", emp)
    return HTMLResponse(html)


@router.get("/workbench/data")
async def workbench_data(org_id: str):
    return await list_candidates(org_id, limit=100)
