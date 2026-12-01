"""保险箱 mock：查看完整手机号必须留痕。

- 进程内 mock：审计写入 vault_audit_logs（vault_ref 为 mock 凭证号）；
- 配置 VAULT_URL 后额外回调外部 mock 服务（同样要求 reason）。
"""
from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from ..config import VAULT_URL
from ..models import VaultAuditLog


class VaultMock:
    """保险箱 mock。真实部署替换为保险箱服务客户端，接口不变。"""

    def __init__(self, vault_url: str | None = None):
        self.vault_url = vault_url if vault_url is not None else VAULT_URL

    async def reveal_phone(self, session: AsyncSession, *, org_id: str,
                           actor: str, candidate_id: str, reason: str,
                           phone: str) -> dict:
        if not reason or not str(reason).strip():
            raise ValueError("reason is required to reveal phone")
        vault_ref = f"vault-mock-{uuid.uuid4().hex[:12]}"
        session.add(VaultAuditLog(
            org_id=org_id, actor=actor, action="reveal_phone",
            candidate_id=candidate_id, reason=str(reason).strip(),
            vault_ref=vault_ref))
        await session.commit()
        # 外部 mock 回调（可选）：仅通知，不承载授权
        if self.vault_url:
            try:
                import httpx
                await httpx.AsyncClient(timeout=3).post(
                    self.vault_url,
                    json={"vault_ref": vault_ref, "actor": actor,
                          "candidate_id": candidate_id, "reason": reason})
            except Exception:  # mock 回调失败不影响审计落库
                pass
        return {"phone": phone, "vault_ref": vault_ref, "audited": True}
