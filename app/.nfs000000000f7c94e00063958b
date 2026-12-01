"""候选人状态机（表驱动）。

状态全集：
    new → contacted → interview_scheduled → offer → hired
    任一非终态 → rejected / withdrawn
    hired / rejected / withdrawn 为终态。

合法流转白名单 ALLOWED 之外的每一对 (from, to) 都视为非法流转，
调用方收到 IllegalTransition（API 层映射为 409）。
单测覆盖全部 7×7=49 个状态对（合法+非法）。
"""
from __future__ import annotations

NEW = "new"
CONTACTED = "contacted"
INTERVIEW_SCHEDULED = "interview_scheduled"
OFFER = "offer"
HIRED = "hired"
REJECTED = "rejected"
WITHDRAWN = "withdrawn"

STATES: tuple[str, ...] = (
    NEW, CONTACTED, INTERVIEW_SCHEDULED, OFFER, HIRED, REJECTED, WITHDRAWN,
)
TERMINAL_STATES = frozenset({HIRED, REJECTED, WITHDRAWN})

ALLOWED: dict[str, set[str]] = {
    NEW: {CONTACTED, REJECTED, WITHDRAWN},
    CONTACTED: {INTERVIEW_SCHEDULED, REJECTED, WITHDRAWN},
    INTERVIEW_SCHEDULED: {OFFER, REJECTED, WITHDRAWN},
    OFFER: {HIRED, REJECTED, WITHDRAWN},
    HIRED: set(),
    REJECTED: set(),
    WITHDRAWN: set(),
}


class IllegalTransition(Exception):
    def __init__(self, src: str, dst: str):
        self.src, self.dst = src, dst
        super().__init__(f"illegal transition: {src} -> {dst}")


def is_legal(src: str, dst: str) -> bool:
    if src not in ALLOWED or dst not in STATES:
        return False
    return dst in ALLOWED[src]


def legal_targets(src: str) -> set[str]:
    return set(ALLOWED.get(src, set()))


def transition(src: str, dst: str) -> str:
    """校验并返回目标状态；非法流转抛 IllegalTransition。"""
    if not is_legal(src, dst):
        raise IllegalTransition(src, dst)
    return dst
