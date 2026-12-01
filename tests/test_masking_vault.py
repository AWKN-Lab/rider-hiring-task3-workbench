"""AC5：列表默认掩码；查看完整号码必须填理由并经保险箱 mock；标记不合适必须填理由。"""
from __future__ import annotations

from sqlalchemy import select

from app.masking import mask_phone
from app.models import VaultAuditLog


def test_mask_phone_format():
    assert mask_phone("13812341234") == "138****1234"
    assert mask_phone("") == ""


async def _seed_candidate(client, phone="13812341234"):
    org = (await client.post("/orgs", json={"name": "o"})).json()
    await client.post("/recruiters", json={"org_id": org["id"], "name": "R"})
    await client.post("/leads/import", json={
        "org_id": org["id"],
        "leads": [{"name": "王小明", "phone": phone, "city": "杭州"}]})
    cand = (await client.get(f"/candidates?org_id={org['id']}")).json()["items"][0]
    return org["id"], cand["id"]


async def test_list_masks_phone_by_default(client):
    org_id, cand_id = await _seed_candidate(client)
    data = (await client.get(f"/candidates?org_id={org_id}")).json()
    assert data["masked"] is True
    assert data["items"][0]["phone_masked"] == "138****1234"
    assert "13812341234" not in str(data)          # 完整号码不出现在列表响应


async def test_reveal_requires_reason_and_audits(db, client):
    org_id, cand_id = await _seed_candidate(client)

    # 不填理由 → 422，无法提交
    r = await client.post(f"/candidates/{cand_id}/phone/reveal",
                          json={"actor": "recruiter-1"})
    assert r.status_code == 422

    # 填理由 → 返回完整号码 + 保险箱 mock 凭证
    r = await client.post(f"/candidates/{cand_id}/phone/reveal",
                          json={"reason": "候选人来电核对面试时间",
                                "actor": "recruiter-1"})
    assert r.status_code == 200
    body = r.json()
    assert body["phone"] == "13812341234"
    assert body["audited"] is True and body["vault_ref"].startswith("vault-mock-")

    # 保险箱 mock 审计落库：动作、理由、操作人齐全
    log = (await db.execute(select(VaultAuditLog))).scalar_one()
    assert log.action == "reveal_phone"
    assert log.reason == "候选人来电核对面试时间"
    assert log.actor == "recruiter-1"
    assert log.candidate_id == cand_id
    assert log.vault_ref == body["vault_ref"]


async def test_reject_requires_reason(client):
    org_id, cand_id = await _seed_candidate(client, phone="13899997777")

    # 不填理由 → 422，无法提交
    r = await client.post(f"/candidates/{cand_id}/reject",
                          json={"actor": "recruiter-1"})
    assert r.status_code == 422

    # 填理由 → 流转到 rejected 并带事件
    r = await client.post(f"/candidates/{cand_id}/reject",
                          json={"reason": "年龄不满足站点要求",
                                "actor": "recruiter-1"})
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"

    events = (await client.get(f"/events?org_id={org_id}")).json()["items"]
    assert events[-1]["payload"]["reason"] == "年龄不满足站点要求"
