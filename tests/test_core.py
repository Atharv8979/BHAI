from core import safety
from learning import observer, profile_engine, recommender


def test_unknown_tool_is_blocked():
    assert safety.request("format_drive", {}, {}).startswith("Blocked")


def test_tier3_waits_for_approval():
    ran = []
    fns = {"run_fix": lambda fix: ran.append(fix) or "done"}
    out = safety.request("run_fix", {"fix": "flush_dns"}, fns)
    assert out.startswith("WAITING_APPROVAL") and not ran
    aid = out.split()[1].rstrip(":")
    assert safety.decide(aid, True) == "done" and ran == ["flush_dns"]
    assert safety.decide(aid, True) == "Nothing to approve."


def test_private_windows_are_ignored():
    assert not observer.allowed("My Bank - Login")


def test_score_halves_after_half_life():
    assert abs(profile_engine.decayed(4, 0, 14 * 86400) - 2) < 1e-6


def test_quiet_hours():
    assert not recommender.may_notify("low", 2, 0)
    assert recommender.may_notify("high", 2, 99)
