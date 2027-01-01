"""Four tiers, decided by plain code. The language model can never change a tier."""

import json
import time
import uuid

from core import db

TIERS = {
    "search_files": 1,
    "disk_space": 1,
    "pc_health": 1,
    "suggestions": 1,
    "open_app": 2,
    "set_alarm": 2,
    "create_excel": 3,
    "create_word": 3,
    "run_fix": 3,
    "web_search": 2,
    "youtube": 2,
    "read_image": 1,
}
PENDING = {}  # approval id -> (tool, args, function)


def _audit(tool, args, tier, result):
    db.run(
        "INSERT INTO audit_log(ts,tool,args_json,tier,result) VALUES(?,?,?,?,?)",
        (time.time(), tool, json.dumps(args), tier, str(result)[:500]),
    )


def _execute(tool, args, fn):
    try:
        result = fn(**args)
    except Exception as e:
        result = f"Error: {e}"
    _audit(tool, args, TIERS[tool], result)
    return result


def request(tool, args, functions):
    tier = TIERS.get(tool, 4)  # anything unknown is blocked
    if tier == 4 or tool not in functions:
        _audit(tool, args, 4, "blocked")
        return "Blocked: this action is not allowed."
    if tier == 3:
        aid = uuid.uuid4().hex[:8]
        PENDING[aid] = (tool, args, functions[tool])
        return f"WAITING_APPROVAL {aid}: {tool} {json.dumps(args)}"
    return _execute(tool, args, functions[tool])


def decide(aid, approved):
    if aid not in PENDING:
        return "Nothing to approve."
    tool, args, fn = PENDING.pop(aid)  # each approval works only once
    if not approved:
        _audit(tool, args, 3, "rejected")
        return "Rejected."
    return _execute(tool, args, fn)
