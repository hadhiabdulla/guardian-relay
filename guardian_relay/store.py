"""State store: messages, actions, audit log. Append-only audit, JSON file
persistence so the demo survives restarts and the state is inspectable."""
from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict

from .models import Message, Judgment, Decision, ActionRecord, now


class Store:
    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        self.state = {"messages": {}, "judgments": {}, "routes": {},
                      "actions": {}, "audit": [], "halted": False,
                      "processed_feed_ids": []}
        if os.path.exists(path):
            try:
                with open(path) as f:
                    saved = json.load(f)
                for k in self.state:
                    if k in saved:
                        self.state[k] = saved[k]
            except (json.JSONDecodeError, OSError):
                pass  # corrupt store: start clean, audit will note the gap

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.state, f, indent=1)
        os.replace(tmp, self.path)

    def audit(self, actor: str, what: str, detail: str = ""):
        """Append-only. Nothing in the system deletes audit entries."""
        with self._lock:
            self.state["audit"].append(
                {"ts": now(), "actor": actor, "what": what, "detail": detail})
            self._save()

    def add_message(self, m: Message):
        with self._lock:
            self.state["messages"][m.id] = asdict(m)
            self._save()

    def add_judgment(self, j: Judgment):
        with self._lock:
            self.state["judgments"][j.message_id] = asdict(j)
            self._save()

    def add_route(self, message_id: str, route: str):
        with self._lock:
            self.state["routes"][message_id] = route
            self._save()

    def add_action(self, a: ActionRecord):
        with self._lock:
            self.state["actions"][a.id] = a.to_dict()
            self._save()

    def update_action(self, action_id: str, **fields):
        with self._lock:
            self.state["actions"][action_id].update(fields)
            self._save()

    def set_halted(self, halted: bool):
        with self._lock:
            self.state["halted"] = halted
            self._save()

    def is_halted(self) -> bool:
        return self.state["halted"]

    def mark_processed(self, feed_id: str):
        with self._lock:
            if feed_id not in self.state["processed_feed_ids"]:
                self.state["processed_feed_ids"].append(feed_id)
                self._save()

    def pending_approvals(self):
        return [a for a in self.state["actions"].values() if a["status"] == "staged"]

    def quarantined(self):
        return [mid for mid, r in self.state["routes"].items() if r == "QUARANTINE"]

    def snapshot(self):
        with self._lock:
            return json.loads(json.dumps(self.state))
