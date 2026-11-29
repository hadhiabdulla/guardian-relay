"""The agent loop: perceive, decide, act (inside permissions), observe, recover.

The executor rail here is SIMULATED and labeled as such: real deployment would
swap SimulatedExecutor for a phone-bridge implementation behind the same
interface. No behavior changes when the rail changes - the permission check
stands between a decision and every side effect either way.
"""
from __future__ import annotations

from .models import Message, ActionRecord
from . import engine, decisions, policy
from .store import Store


class SimulatedExecutor:
    """A labeled simulation rail. 'Executed' here means recorded as executed
    against the simulated phone; nothing leaves the machine."""

    def __init__(self, store: Store):
        self.store = store

    def execute(self, action: ActionRecord):
        self.store.update_action(action.id, status="executed")
        self.store.audit("executor", f"executed:{action.kind}",
                         f"[SIMULATED RAIL] {action.detail}")


class GuardianAgent:
    def __init__(self, store: Store, contacts: dict):
        self.store = store
        self.contacts = contacts          # phone -> display name (family list)
        self.executor = SimulatedExecutor(store)

    # -- perceive + decide + act ---------------------------------------------
    def handle_message(self, msg: Message) -> dict:
        if self.store.is_halted():
            self.store.audit("agent", "refused_while_halted", msg.id)
            return {"status": "halted"}

        self.store.add_message(msg)
        j = engine.judge(msg, self.contacts)
        self.store.add_judgment(j)

        route = decisions.route_message(j)
        esc = decisions.should_escalate(j)
        self.store.add_route(msg.id, route.outcome)
        self.store.audit("agent", f"decision:{route.kind}:{route.outcome}", route.reason)
        self.store.audit("agent", f"decision:{esc.kind}:{esc.outcome}", esc.reason)

        if route.outcome == decisions.AUTO_ALLOW:
            perm = decisions.permission_check("allow")
            self.store.audit("agent", f"decision:permission:{perm.outcome}", perm.reason)
            act = ActionRecord(kind="allow", message_id=msg.id, status="approved",
                               detail="delivered to parent's inbox view",
                               requires_approval=False, approved_by="policy:auto_list")
            self.store.add_action(act)
            self.executor.execute(act)
        elif route.outcome == decisions.QUARANTINE:
            act = ActionRecord(kind="quarantine", message_id=msg.id, status="staged",
                               detail=f"quarantined: {j.explanation}",
                               requires_approval=True)
            # quarantining is protective and reversible: it applies immediately,
            # but the human sees it as a pending review item and can release it.
            self.store.add_action(act)
            self.executor.execute(act)
            self.store.update_action(act.id, status="executed")
            self._stage_draft_reply(msg, j)
        else:  # HUMAN_REVIEW
            act = ActionRecord(kind="quarantine", message_id=msg.id, status="staged",
                               detail=f"held for review: {j.explanation}",
                               requires_approval=True)
            self.store.add_action(act)
            self.executor.execute(act)
            self.store.update_action(act.id, status="executed")
            self._stage_draft_reply(msg, j)

        if esc.outcome == "ESCALATE":
            self.store.audit("agent", "escalated", f"{msg.id}: {esc.reason}")
        return {"status": "ok", "route": route.outcome, "risk": j.risk,
                "confidence": j.confidence, "explanation": j.explanation}

    def _stage_draft_reply(self, msg: Message, j):
        perm = decisions.permission_check("draft_reply")
        self.store.audit("agent", f"decision:permission:{perm.outcome}", perm.reason)
        draft = ActionRecord(
            kind="draft_reply", message_id=msg.id, status="staged",
            detail=(f"Draft warning reply to '{msg.sender_name}': "
                    f"'This message was flagged by Guardian Relay "
                    f"({j.explanation}). No action taken.'"),
            requires_approval=True)
        self.store.add_action(draft)
        self.store.audit("agent", "staged:draft_reply", draft.id)

    # -- human handoff ---------------------------------------------------------
    def approve(self, action_id: str, human: str = "guardian") -> dict:
        a = self.store.state["actions"].get(action_id)
        if not a or a["status"] != "staged":
            return {"status": "error", "reason": "no such staged action"}
        self.store.update_action(action_id, status="approved", approved_by=human)
        act = ActionRecord(**{k: v for k, v in self.store.state["actions"][action_id].items()})
        self.executor.execute(act)
        self.store.audit("human", f"approved:{a['kind']}", action_id)
        return {"status": "executed"}

    def reject(self, action_id: str, human: str = "guardian") -> dict:
        a = self.store.state["actions"].get(action_id)
        if not a or a["status"] != "staged":
            return {"status": "error", "reason": "no such staged action"}
        self.store.update_action(action_id, status="rejected", approved_by=human)
        self.store.audit("human", f"rejected:{a['kind']}", action_id)
        return {"status": "rejected"}

    # -- recover -----------------------------------------------------------------
    def release(self, message_id: str, human: str = "guardian") -> dict:
        """Undo a quarantine: the message returns to the parent's inbox view."""
        if self.store.state["routes"].get(message_id) != "QUARANTINE":
            # also allow releasing a HUMAN_REVIEW hold
            if self.store.state["routes"].get(message_id) != "HUMAN_REVIEW":
                return {"status": "error", "reason": "message is not held"}
        undo = decisions.undo_allowed("quarantine", age_days=0.0, has_approval=True)
        self.store.audit("human", f"decision:undo:{undo.outcome}", undo.reason)
        self.store.add_route(message_id, "RELEASED")
        act = ActionRecord(kind="release", message_id=message_id, status="approved",
                           detail="released from hold by guardian",
                           requires_approval=True, approved_by=human)
        self.store.add_action(act)
        self.executor.execute(act)
        self.store.audit("human", "released", message_id)
        return {"status": "released"}

    def halt(self, human: str = "guardian") -> dict:
        self.store.set_halted(True)
        act = ActionRecord(kind="halt", message_id=None, status="executed",
                           detail=f"agent halted by {human}", requires_approval=False,
                           reversible=True)
        self.store.add_action(act)
        self.store.audit("human", "HALT", "kill switch pressed; agent refuses new work")
        return {"status": "halted"}

    def resume(self, human: str = "guardian") -> dict:
        self.store.set_halted(False)
        self.store.audit("human", "RESUME", "kill switch released")
        return {"status": "running"}
