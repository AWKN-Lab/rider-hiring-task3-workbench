"""AC7：OpenAPI 文档 + 契约测试（关键端点、方法、必填字段、响应形状）。"""
from __future__ import annotations

from app.main import app

openapi = app.openapi()


def test_openapi_document_generated():
    assert openapi["openapi"].startswith("3.")
    assert openapi["info"]["title"] == "Rider Hiring Workbench API"
    assert openapi["info"]["version"] == "1.0.0"


def test_contract_key_endpoints_and_methods():
    paths = openapi["paths"]
    expect = {
        "/healthz": {"get"},
        "/orgs": {"post"},
        "/recruiters": {"post"},
        "/leads/import": {"post"},
        "/candidates": {"get"},
        "/candidates/{candidate_id}": {"get"},
        "/candidates/{candidate_id}/phone/reveal": {"post"},
        "/candidates/{candidate_id}/status": {"post"},
        "/candidates/{candidate_id}/reject": {"post"},
        "/sites": {"post"},
        "/bookings": {"post"},
        "/events": {"get"},
        "/webhooks/subscriptions": {"post"},
        "/webhooks/dispatch": {"post"},
        "/webhooks/deliveries": {"get"},
        "/mock/webhook": {"post"},
        "/workbench": {"get"},
    }
    for path, methods in expect.items():
        assert path in paths, f"缺少契约端点 {path}"
        for m in methods:
            assert m in paths[path], f"{path} 缺少 {m}"


def test_contract_required_fields():
    schemas = openapi["components"]["schemas"]
    # 标记不合适：reason 必填
    assert set(schemas["RejectIn"]["required"]) == {"reason", "actor"}
    # 查看完整号码：reason 必填
    assert set(schemas["RevealIn"]["required"]) == {"reason", "actor"}
    # 列表响应：掩码字段存在，且没有明文 phone
    assert "phone_masked" in schemas["CandidateOut"]["properties"]
    assert "phone" not in schemas["CandidateOut"]["properties"]
    # 预约请求包含 org/site/candidate
    assert set(schemas["BookingIn"]["required"]) == {"org_id", "site_id",
                                                     "candidate_id"}


async def test_healthz_contract(client):
    r = await client.get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body == {"ok": True, "service": "rider-hiring-task3-workbench",
                    "contract": "v1"}


async def test_error_shapes(client):
    # 不存在的候选人 → 404
    assert (await client.get("/candidates/nope")).status_code == 404
    # 非法流转 → 409 且带 allowed 列表
    org = (await client.post("/orgs", json={"name": "o"})).json()
    await client.post("/recruiters", json={"org_id": org["id"], "name": "R"})
    await client.post("/leads/import", json={
        "org_id": org["id"], "leads": [{"name": "乙", "phone": "13700002222"}]})
    cand = (await client.get(f"/candidates?org_id={org['id']}")).json()["items"][0]
    r = await client.post(f"/candidates/{cand['id']}/status",
                          json={"to": "offer", "actor": "x"})
    assert r.status_code == 409
    assert r.json()["detail"]["allowed"] == ["contacted", "rejected", "withdrawn"]
