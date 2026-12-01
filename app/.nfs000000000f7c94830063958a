"""业务模型（SQLAlchemy 2.0，全类型标注）。

硬要求：
- 业务表统一含 id(UUID)、org_id、created_at/updated_at/deleted_at（软删）；
- 金额一律以「分」存整数（*_cents）。
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    select,
)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class OrgMixin:
    """业务表公共字段。id 用数据库默认值以便并发插入时不冲突。"""

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    org_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None)


class Org(Base):
    __tablename__ = "orgs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Recruiter(OrgMixin, Base):
    __tablename__ = "recruiters"
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Candidate(OrgMixin, Base):
    __tablename__ = "candidates"
    __table_args__ = (UniqueConstraint("org_id", "phone", name="uq_candidate_org_phone"),)

    name: Mapped[str] = mapped_column(String(64), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    city: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="import")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="new", index=True)
    assigned_recruiter_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("recruiters.id"), nullable=True)


class Site(OrgMixin, Base):
    __tablename__ = "sites"
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    address: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Booking(OrgMixin, Base):
    __tablename__ = "bookings"
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id"), nullable=False, index=True)
    candidate_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidates.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="confirmed")
    subsidy_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # 金额以分存整数


class Event(OrgMixin, Base):
    __tablename__ = "events"
    type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    aggregate_type: Mapped[str] = mapped_column(String(32), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class WebhookSubscription(OrgMixin, Base):
    __tablename__ = "webhook_subscriptions"
    url: Mapped[str] = mapped_column(String(512), nullable=False)
    secret: Mapped[str] = mapped_column(String(128), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class WebhookDelivery(OrgMixin, Base):
    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        UniqueConstraint("subscription_id", "event_id", name="uq_delivery_sub_event"),
    )
    subscription_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("webhook_subscriptions.id"), nullable=False, index=True)
    event_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")  # pending/success/failed
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    last_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class VaultAuditLog(OrgMixin, Base):
    __tablename__ = "vault_audit_logs"
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)  # reveal_phone
    candidate_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    vault_ref: Mapped[str] = mapped_column(String(128), nullable=False, default="")
