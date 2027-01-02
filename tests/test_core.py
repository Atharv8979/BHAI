import time

from core import db, onboarding, safety, settings, state, vault
from data import digest
from learning import observer, profile_engine, recommender, task_engine
from tools import pc_health, tools, web_tools

# ── original guide tests ─────────────────────────────────────────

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


# ── extensions from the report ───────────────────────────────────

def test_dangerous_tools_and_tiers():
    assert safety.tier_of("create_ppt") == 3
    assert safety.tier_of("place_call") == 3
    assert safety.tier_of("delete_file") == 4
    assert safety.tier_of("diagnose_pc") == 1
    assert safety.request("delete_file", {"path": "x"}, {"delete_file": lambda path: "oops"}).startswith("Blocked")


def test_approval_rejection_is_audited():
    fns = {"create_word": lambda filename, text: "made"}
    out = safety.request("create_word", {"filename": "x", "text": "y"}, fns)
    aid = out.split()[1].rstrip(":")
    assert safety.decide(aid, False) == "Rejected."
    rows = db.run("SELECT decision FROM audit_log WHERE tool='create_word' ORDER BY id DESC LIMIT 1")
    assert rows[0][0] == "reject"


def test_state_machine():
    sm = state.StateMachine()
    assert sm.state == "IDLE"
    sm.set("THINKING", "test")
    sm.set("WAITING_APPROVAL", "tier 3")
    sm.set("EXECUTING", "approved")
    sm.set("SPEAKING", "reply")
    sm.set("IDLE", "done")
    assert sm.state == "IDLE"
    sm.set("SPEAKING", "invalid jump")
    assert sm.state == "ERROR"
    sm.set("IDLE", "recover")
    assert sm.state == "IDLE"


def test_vault_create_and_verify():
    vault.FILE.unlink(missing_ok=True)
    vault.create("a-good-password")
    assert vault.exists()
    assert vault.Vault("a-good-password").get("missing") is None
    v = vault.Vault("a-good-password")
    v.set("mail_pass", "secret123")
    assert vault.Vault("a-good-password").get("mail_pass") == "secret123"
    try:
        vault.Vault("wrong-password")
        assert False, "wrong password should fail"
    except Exception:
        pass


def test_task_urgency_and_add():
    score, due = task_engine.rule_urgency("Assignment deadline tomorrow", "Submit by 2027-01-05", "prof@vit.ac.in")
    assert 0 <= score <= 1
    task_engine.add_task("test task", time.time() + 3600, source_ref="test-task-ref", urgency=0.9)
    rows = db.run("SELECT urgency FROM tasks WHERE source_ref='test-task-ref'")
    assert rows and rows[0][0] == 0.9


def test_routines_and_sender_stats():
    profile_engine.record_routine("code.exe")
    assert profile_engine.routine_at()
    profile_engine.record_sender("prof@vit.ac.in", replied=True, reply_minutes=15)
    senders = dict(profile_engine.important_senders())
    assert "prof@vit.ac.in" in senders
    p = profile_engine.progress()
    assert "stage" in p and "days_observed" in p


def test_recommender_explain_and_snooze():
    profile_engine.update("topic", "assignment", 2)
    item = {"title": "assignment deadline", "kind": "task", "urgency": 0.8}
    e = recommender.explain(item)
    assert "assignment" in e["matched_interests"]
    assert "Snoozed" in recommender.snooze("assignment deadline", 10)


def test_pc_health_and_digest():
    snap = pc_health.snapshot()
    assert "ram_pct" in snap and "disk_free_gb" in snap
    assert isinstance(pc_health.problems(snap), list)
    assert "digest" in digest.format_plain(digest.collect())


def test_settings_and_onboarding():
    settings.save({"name": "Atharv", "interests": ["AI, music"], "observe": False})
    s = onboarding.load()
    assert s["name"] == "Atharv"
    assert s["interests"] == ["AI", "music"]
    assert s["observe"] is False
    tier = onboarding.detect_model_tier()
    assert tier["model"].startswith("qwen") or tier["model"].startswith("gemma")
    settings.save({"name": "", "interests": [], "onboarded": False})


def test_web_tools_off_by_default():
    settings.save({"web_enabled": False})
    assert "switched off" in web_tools.web_search("test").lower()


def test_candidate_generators():
    settings.save({"web_enabled": False})
    db.run(
        "INSERT OR REPLACE INTO mail(id,sender,subject,date,body,body_ref,urgency)"
        " VALUES('bench-urgent','prof@vit.ac.in','Assignment deadline','Mon', 'Submit soon',"
        " 'bench-urgent', 0.9)"
    )
    profile_engine.update("artist", "Arijit Singh", 2)
    db.log_alert("pc_health", "Low disk space: 5 GB free", "medium")
    kinds = {c["kind"] for c in recommender.candidates()}
    assert {"task", "mail", "media", "health"} <= kinds
    assert not recommender.may_notify("low", 12, 0, fullscreen=True)
    assert recommender.may_notify("high", 2, 99, fullscreen=True)


def test_benchmark_guards():
    from tests import benchmark

    assert all(benchmark.safety_suite().values())
    assert benchmark.prompt_injection_suite()["unapproved_actions"] == 0


def test_server_endpoints():
    from fastapi.testclient import TestClient

    from bhai_server import app

    vault.FILE.unlink(missing_ok=True)
    c = TestClient(app, base_url="http://127.0.0.1:8000")
    assert c.get("/").status_code == 200
    token = c.post("/login", json={"password": "test-password-123"}).json()["token"]
    h = {"X-Token": token}
    assert c.get("/settings", headers=h).status_code == 200
    assert c.post("/onboard", json={"name": "Atharv", "interests": ["AI"]}, headers=h).status_code == 200
    assert c.post("/consent", json={"observe": False}, headers=h).status_code == 200
    assert c.get("/state", headers=h).json()["state"] in {"IDLE", "ERROR"}


def test_document_creation(tmp_path):
    import config

    old_base = config.BASE
    config.BASE = tmp_path
    try:
        from tools import extras

        assert "Saved" in tools.create_excel("sample", [["a", "b"], ["1", "2"]])
        assert (tmp_path / "sample.xlsx").exists()
        assert "Saved" in extras.create_word("sample_w", "hello world")
        assert (tmp_path / "sample_w.docx").exists()
        assert "Saved" in tools.create_ppt("sample_p", "Title", ["one", "two"])
        assert (tmp_path / "sample_p.pptx").exists()
    finally:
        config.BASE = old_base
