"""Vetted playbook: only these exact commands can ever run."""

import subprocess

PLAYBOOK = {
    "flush_dns": ["ipconfig", "/flushdns"],
    "renew_ip": ["ipconfig", "/renew"],
    "restart_explorer": [
        "powershell",
        "-NoProfile",
        "-Command",
        "Stop-Process -Name explorer -Force",
    ],
}


def run_fix(fix: str):
    """Run one vetted Windows fix."""
    if fix not in PLAYBOOK:
        return f"No such fix. Available: {', '.join(PLAYBOOK)}"
    r = subprocess.run(PLAYBOOK[fix], capture_output=True, text=True, timeout=60)
    return (r.stdout or r.stderr or "done")[-800:]
