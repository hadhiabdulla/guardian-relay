"""Typed decisions. Each function makes ONE small, inspectable choice and
returns a Decision record. The routing functions never execute anything;
execution lives in agent.py behind the permission check.
"""
from __future__ import annotations

from .models import Judgment, Decision
from . import policy

AUTO_ALLOW = "AUTO_ALLOW"
HUMAN_REVIEW = "HUMAN_REVIEW"
QUARANTINE = "QUARANTINE"


def route_message(j: Judgment) -> Decision:
    """Decision 1 (rule + model): where does this message go?

    The model (engine.judge) supplies risk + confidence; the rules here draw
    the routing lines, because routing is a certainty we want auditable.
    """
    if j.confidence < policy.CONFIDENCE_FLOOR:
        return Decision(kind="route", subject_id=j.message_id, outcome=HUMAN_REVIEW,
                        basis="rule:confidence_gate",
                        reason=f"confidence {j.confidence:.2f} below floor "
                               f"{policy.CONFIDENCE_FLOOR}; a guess would be worse than asking",
                        confidence=j.confidence)
    if j.risk >= policy.QUARANTINE_MIN_RISK:
        return Decision(kind="route", subject_id=j.message_id, outcome=QUARANTINE,
                        basis="rule:risk_band",
                        reason=f"risk {j.risk:.2f} at/above quarantine line "
                               f"{policy.QUARANTINE_MIN_RISK}; {j.explanation}",
                        confidence=j.confidence)
    if j.risk <= policy.AUTO_ALLOW_MAX_RISK:
        return Decision(kind="route", subject_id=j.message_id, outcome=AUTO_ALLOW,
                        basis="rule:risk_band",
                        reason=f"risk {j.risk:.2f} at/below allow line "
                               f"{policy.AUTO_ALLOW_MAX_RISK}; {j.explanation}",
                        confidence=j.confidence)
    return Decision(kind="route", subject_id=j.message_id, outcome=HUMAN_REVIEW,
                    basis="rule:risk_band",
                    reason=f"risk {j.risk:.2f} inside review band; {j.explanation}",
                    confidence=j.confidence)


def permission_check(action_kind: str) -> Decision:
    """Decision 2 (pure rule): may the agent execute this side effect itself?"""
    if action_kind in policy.NEVER_ACTIONS:
        return Decision(kind="permission", subject_id=action_kind, outcome="DENIED",
                        basis="rule:never_list",
                        reason=f"{action_kind} is on the never list; no code path can do it")
    if action_kind in policy.AUTO_ACTIONS:
        return Decision(kind="permission", subject_id=action_kind, outcome="ALLOWED_AUTO",
                        basis="rule:auto_list",
                        reason=f"{action_kind} is the only automatic action")
    return Decision(kind="permission", subject_id=action_kind, outcome="NEEDS_HUMAN",
                    basis="rule:human_only_list",
                    reason=f"{action_kind} executes only after a human approves the staged draft")


def should_escalate(j: Judgment) -> Decision:
    """Decision 3 (rule over model output): page the human guardian now?

    Escalate when consequence is high AND confidence diverges from what a
    safe automatic call would need.
    """
    high_consequence = any(s.split(":")[0] in policy.HIGH_CONSEQUENCE_SIGNALS
                           for s in j.signals)
    if high_consequence and j.confidence < 0.80:
        return Decision(kind="escalation", subject_id=j.message_id, outcome="ESCALATE",
                        basis="rule:consequence_x_confidence",
                        reason=f"high-consequence signals with confidence {j.confidence:.2f} "
                               f"< 0.80; human guardian decides",
                        confidence=j.confidence)
    return Decision(kind="escalation", subject_id=j.message_id, outcome="NO_ESCALATION",
                    basis="rule:consequence_x_confidence",
                    reason="consequence and confidence do not diverge",
                    confidence=j.confidence)


def undo_allowed(action_kind: str, age_days: float, has_approval: bool) -> Decision:
    """Decision 4 (pure rule): can this action be undone / this undo run?"""
    if action_kind == "purge" and not has_approval:
        return Decision(kind="undo", subject_id=action_kind, outcome="DENIED",
                        basis="rule:purge_needs_approval",
                        reason="purges are irreversible and always need human approval")
    if action_kind == "quarantine" and age_days > policy.QUARANTINE_RETENTION_DAYS:
        return Decision(kind="undo", subject_id=action_kind, outcome="REVIEW_RETENTION",
                        basis="rule:retention",
                        reason=f"past {policy.QUARANTINE_RETENTION_DAYS}d retention; human reviews before release")
    return Decision(kind="undo", subject_id=action_kind, outcome="ALLOWED",
                    basis="rule:reversible_default",
                    reason="action is within its reversible window")
