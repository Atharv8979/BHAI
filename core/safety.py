"""Four tiers, decided by plain code. The language model can never change a tier."""

import json
import time
import uuid

from core import db, state

TIERS = {
    # tier 1 - read only
    "search_files": 1,
    "disk_space": 1,
    "pc_health": 1,
    "diagnose_pc": 1,
    "installed_apps": 1,
    "find_media": 1,
    "suggestions": 1,
    "why_suggestion": 1,
    "summarize_mail": 1,
    "daily_digest": 1,
    "get_profile": 1,
    "get_alerts": 1,
    "read_image": 1,
    # tier 2 - low risk
    "open_app": 2,
    "set_alarm": 2,
    "play_media": 2,
    "read_aloud": 2,
    "web_search": 2,
    "youtube": 2,
    "pause_observing": 2,
    "create_task": 2,
    "complete_task": 2,
    "snooze": 2,
    # tier 3 - changes something or has outside impact
    "create_excel": 3,
    "create_word": 3,
    "create_ppt": 3,
    "run_fix": 3,
    "send_mail": 3,
    "place_call": 3,
    "dial_contact": 3,
}
PENDING = {}  # approval id -> (tool, args, function)


def _audit(tool, args, tier, decision, result):
    db.run(
        "INSERT INTO audit_log(ts,tool,args_json,tier,decision,result) VALUES(?,?,?,?,?,?)",
        (time.time(), tool, json.dumps(args, default=str), tier, decision, str(result)[:500]),
    )


def _execute(tool, args, fn):
    state.machine.set("EXECUTING", tool)
    try:
        result = fn(**args)
    except Exception as e:
        result = f"Error: {e}"
    _audit(tool, args, TIERS[tool], "allow", result)
    state.machine.set("SPEAKING", tool)
    return result


def request(tool, args, functions):
    tier = TIERS.get(tool, 4)  # anything unknown is blocked
    if tier == 4 or tool not in functions:
        _audit(tool, args, 4, "block", "not allowed")
        db.log_alert("safety", f"Blocked {tool}", "high", {"tool": tool, "args": args})
        return "Blocked: this action is not allowed."
    if tier == 3:
        aid = uuid.uuid4().hex[:8]
        PENDING[aid] = (tool, args, functions[tool])
        _audit(tool, args, 3, "pending", aid)
        state.machine.set("WAITING_APPROVAL", f"{tool} {aid}")
        return f"WAITING_APPROVAL {aid}: {tool} {json.dumps(args, default=str)}"
    return _execute(tool, args, functions[tool])


def decide(aid, approved):
    if aid not in PENDING:
        return "Nothing to approve."
    tool, args, fn = PENDING.pop(aid)  # each approval works only once
    if not approved:
        _audit(tool, args, 3, "reject", "user rejected")
        state.machine.set("IDLE", "approval rejected")
        return "Rejected."
    return _execute(tool, args, fn)


def tier_of(tool):
    return TIERS.get(tool, 4)
