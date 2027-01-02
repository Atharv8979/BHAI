"""Controller state machine from the report (section 6.4).

IDLE -> LISTENING -> THINKING -> WAITING_APPROVAL / EXECUTING / SPEAKING -> IDLE
ERROR -> IDLE after a logged message.
"""

import threading
import time

from core import db

STATES = ("IDLE", "LISTENING", "THINKING", "WAITING_APPROVAL", "EXECUTING", "SPEAKING", "ERROR")

TRANSITIONS = {
    "IDLE": {"LISTENING", "THINKING", "ERROR"},
    "LISTENING": {"THINKING", "ERROR", "IDLE"},
    "THINKING": {"WAITING_APPROVAL", "EXECUTING", "SPEAKING", "ERROR"},
    "WAITING_APPROVAL": {"EXECUTING", "IDLE", "ERROR"},
    "EXECUTING": {"SPEAKING", "ERROR"},
    "SPEAKING": {"IDLE", "ERROR"},
    "ERROR": {"IDLE"},
}


class StateMachine:
    def __init__(self):
        self._lock = threading.Lock()
        self._state = "IDLE"
        self._since = time.time()
        self.history = []

    @property
    def state(self):
        with self._lock:
            return self._state

    def snapshot(self):
        with self._lock:
            return {"state": self._state, "since": self._since}

    def set(self, new_state, reason=""):
        if new_state not in STATES:
            raise ValueError(f"unknown state: {new_state}")
        with self._lock:
            if new_state == self._state:
                return self._state
            old = self._state
            if new_state not in TRANSITIONS[old]:
                # recover cleanly instead of wedging the controller
                self.history.append((time.time(), old, "ERROR", "invalid transition"))
                self._state = "ERROR"
                self._since = time.time()
                db.log_event(
                    "state", "ERROR", "invalid transition", meta={"from": old, "wanted": new_state}
                )
                return "ERROR"
            self.history.append((time.time(), old, new_state, reason))
            self._state = new_state
            self._since = time.time()
        db.log_event("state", new_state, reason, meta={"from": old})
        return new_state

    def fail(self, error):
        self.set("ERROR", str(error)[:200])
        return self.set("IDLE", "recovered")


machine = StateMachine()
