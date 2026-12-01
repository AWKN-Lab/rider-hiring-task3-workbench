"""Pydantic 请求/响应模型。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from .masking import mask_phone


class OrgIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)


class RecruiterIn(BaseModel):
    org_id: str
    name: str = Field(min_length=1, max_length=64)


class LeadIn(BaseModel):
    name: str
    phone: str
    city: str = ""
    source: str = "import"


class LeadImportIn(BaseModel):
    org_id: str
    leads: list[LeadIn] = Field(min_length=1)


class CandidateOut(BaseModel):
    id: str
    name: str
    phone_masked: str
    city: str
    status: str
    assigned_recruiter_id: Optional[str] = None

    @classmethod
    def of(cls, c) -> "CandidateOut":
        return cls(id=c.id, name=c.name, phone_masked=mask_phone(c.phone),
                   city=c.city, status=c.status,
                   assigned_recruiter_id=c.assigned_recruiter_id)


class CandidateListOut(BaseModel):
    items: list[CandidateOut]
    masked: bool = True


class StatusIn(BaseModel):
    to: str
    actor: str = Field(min_length=1)


class RejectIn(BaseModel):
    """标记不合适：reason 必填，缺失直接 422，无法提交。"""
    reason: str = Field(min_length=1)
    actor: str = Field(min_length=1)


class RevealIn(BaseModel):
    """查看完整号码：reason 必填（保险箱审计）。"""
    reason: str = Field(min_length=1)
    actor: str = Field(min_length=1)


class RevealOut(BaseModel):
    phone: str
    vault_ref: str
    audited: bool


class SiteIn(BaseModel):
    org_id: str
    name: str
    address: str = ""
    capacity: int = Field(ge=0)


class BookingIn(BaseModel):
    org_id: str
    site_id: str
    candidate_id: str


class SubscriptionIn(BaseModel):
    org_id: str
    url: str
    secret: str = Field(min_length=8)
