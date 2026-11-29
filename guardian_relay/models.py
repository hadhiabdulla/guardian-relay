"""Core data types for Guardian Relay. Stdlib only."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional


def now() -> float:
    return time.time()


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


@dataclass
class Message:
    sender: str            # raw sender id: phone number or shortcode
    sender_name: str       # display name as shown on the parent's phone
    text: str
    ts: float = field(default_factory=now)
    id: str = field(default_factory=lambda: new_id("msg"))
    lang: str = "en"


@dataclass
class Judgment:
    """Structured judgment output: a score with its evidence attached."""
    message_id: str
    risk: float                      # 0.0 safe .. 1.0 certain scam
    confidence: float                # 0.0 .. 1.0 how sure the engine is
    signals: list = field(default_factory=list)   # human-readable evidence
    explanation: str = ""


@dataclass
class Decision:
    """A typed decision record. Every decision the agent makes is one of these."""
    kind: str                        # route | permission | escalation | undo | control
    subject_id: str                  # message or action id
    outcome: str
    basis: str                       # "rule" or "model" and which one
    reason: str
    confidence: Optional[float] = None
    ts: float = field(default_factory=now)
    id: str = field(default_factory=lambda: new_id("dec"))


@dataclass
class ActionRecord:
    """A side effect (real or simulated), always approval-gated unless AUTO_ALLOW."""
    kind: str                        # allow | quarantine | draft_reply | release | block_sender | purge | halt
    message_id: Optional[str]
    status: str                      # staged | approved | executed | rejected | undone
    detail: str = ""
    requires_approval: bool = True
    approved_by: Optional[str] = None
    ts: float = field(default_factory=now)
    id: str = field(default_factory=lambda: new_id("act"))
    reversible: bool = True

    def to_dict(self):
        return asdict(self)
