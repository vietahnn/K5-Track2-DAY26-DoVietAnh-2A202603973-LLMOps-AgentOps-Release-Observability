"""Test riêng của tôi cho bonus B1 — canary sticky theo session (slide §3).

Hai test dưới đây kiểm tra đúng điều mà CHECKPOINTS.md yêu cầu:
"test của bạn phải fail nếu `assign` bốc thăm lại ở mỗi lượt".
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lab.canary import StickyRouter  # noqa: E402


def _session_ids(n: int) -> list[str]:
    return [f"session-{i:03d}" for i in range(n)]


def test_session_keeps_cohort_when_percent_increases():
    """Tỉ lệ canary tăng 5% -> 25% -> 50% thì session đang mở KHÔNG được đổi bundle.

    Nếu `assign` bốc thăm lại ở mỗi lượt, các session đã ở "stable" sẽ có thể
    chuyển sang "canary" giữa chừng -> test này fail.
    """
    router = StickyRouter(salt="logix")
    sessions = _session_ids(50)

    router.set_percent(5)
    first = {sid: router.assign(sid) for sid in sessions}

    router.set_percent(25)
    second = {sid: router.assign(sid) for sid in sessions}

    router.set_percent(50)
    third = {sid: router.assign(sid) for sid in sessions}

    assert first == second == third, "Cohort của session đã gán phải bất biến khi tỉ lệ canary tăng"
    # Với 50 session và 5% thì vẫn phải có cả hai cohort (không phải 100% canary).
    assert "stable" in set(first.values())


def test_abort_sends_new_sessions_to_stable_and_lists_canary_sessions():
    """Sau abort: session MỚI về stable, còn session cũ giữ cohort để drain có kiểm soát."""
    router = StickyRouter(salt="logix")
    sessions = _session_ids(50)

    router.set_percent(50)
    cohorts = {sid: router.assign(sid) for sid in sessions}
    canary_sessions = sorted(sid for sid, c in cohorts.items() if c == "canary")
    assert canary_sessions, "Với 50% và 50 session thì phải có session ở cohort canary"

    drained = router.abort()

    assert drained == canary_sessions, "abort phải trả về đúng danh sách session canary (sắp xếp tăng dần)"
    assert router.canary_percent == 0
    assert router.aborted is True

    # Session mới sau abort -> stable
    assert router.assign("brand-new-session") == "stable"
    # Session đã gán trước abort -> giữ nguyên cohort để drain có kiểm soát
    for sid in canary_sessions:
        assert router.assign(sid) == "canary"


def test_assignment_is_stable_across_router_instances_with_same_salt():
    """Cùng salt + cùng session_id -> cùng bucket, nên cohort không phụ thuộc thứ tự lượt."""
    r1 = StickyRouter(salt="logix")
    r2 = StickyRouter(salt="logix")
    r1.set_percent(50)
    r2.set_percent(50)
    for sid in _session_ids(30):
        assert r1.assign(sid) == r2.assign(sid)


def test_end_session_frees_assignment():
    """Ticket đóng -> giải phóng assignment; lượt sau là session mới, được gán lại theo tỉ lệ hiện tại."""
    router = StickyRouter(salt="logix")
    router.set_percent(0)
    assert router.assign("s-1") == "stable"
    router.end_session("s-1")
    assert "s-1" not in router.assignments


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
