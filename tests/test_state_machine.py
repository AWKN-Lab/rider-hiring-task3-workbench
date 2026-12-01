"""AC2：候选人状态机 —— 覆盖全部 7×7=49 个状态对（合法+非法）。"""
from __future__ import annotations

import pytest

from app import state_machine as sm


def test_state_universe():
    assert set(sm.STATES) == {"new", "contacted", "interview_scheduled",
                              "offer", "hired", "rejected", "withdrawn"}


def test_all_state_pairs_table_driven():
    """全部状态对：合法白名单内通过，其余一律拒绝。"""
    legal_pairs = {(src, dst) for src, dsts in sm.ALLOWED.items() for dst in dsts}
    checked = 0
    for src in sm.STATES:
        for dst in sm.STATES:
            checked += 1
            if (src, dst) in legal_pairs:
                assert sm.transition(src, dst) == dst          # 合法流转通过
            else:
                with pytest.raises(sm.IllegalTransition):      # 非法流转被拒
                    sm.transition(src, dst)
    assert checked == 49  # 7×7 全覆盖


def test_terminal_states_have_no_outgoing():
    for t in sm.TERMINAL_STATES:
        assert sm.legal_targets(t) == set()


def test_unknown_state_is_illegal():
    assert not sm.is_legal("new", "unknown")
    assert not sm.is_legal("unknown", "new")


async def test_service_rejects_illegal_and_records_event(db, client):
    """业务层：合法流转产生事件；非法流转被拒且不产生事件。"""
    org = (await client.post("/orgs", json={"name": "o1"})).json()
    rec = (await client.post("/recruiters",
                             json={"org_id": org["id"], "name": "R"})).json()
    imp = (await client.post("/leads/import", json={
        "org_id": org["id"],
        "leads": [{"name": "甲", "phone": "13800001111"}]})).json()
    assert imp["imported"] == 1
    cand = (await client.get(f"/candidates?org_id={org['id']}")).json()["items"][0]

    # 合法：new → contacted
    r = await client.post(f"/candidates/{cand['id']}/status",
                          json={"to": "contacted", "actor": "recruiter-1"})
    assert r.status_code == 200 and r.json()["status"] == "contacted"

    # 非法：contacted → hired（必须先面试/offer）
    r = await client.post(f"/candidates/{cand['id']}/status",
                          json={"to": "hired", "actor": "recruiter-1"})
    assert r.status_code == 409
    assert r.json()["detail"]["error"] == "illegal_transition"

    # 事件：只有一次合法流转产生了事件
    events = (await client.get(f"/events?org_id={org['id']}")).json()["items"]
    assert [e["type"] for e in events] == ["candidate.status_changed"]
    assert events[0]["payload"] == {"from": "new", "to": "contacted",
                                    "actor": "recruiter-1"}
