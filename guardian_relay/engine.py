"""Structured judgment engine: classify and score, with evidence attached.

Deliberately NOT an opaque model. Every point of risk comes from a named,
inspectable signal, so a human can see exactly why the engine is suspicious
and where its confidence comes from. This is the "fast structured judgment"
layer of the brief; an LLM worker could replace the language-sensitive
signals, but the harness around it stays identical.
"""
from __future__ import annotations

import re
from .models import Message, Judgment
from . import policy

URGENCY = ["urgent", "immediately", "within 24 hours", "blocked", "suspended",
           "expire", "last chance", "act now", "verify now", "failed attempt"]
PAYMENT = ["send money", "transfer", "upi", "pay now", "payment", "refund",
           "cashback", "prize", "lottery", "won", "claim"]
CREDENTIAL = ["otp", "pin", "cvv", "password", "last 6 digits", "card number",
              "kyc", "verify your account", "update your account"]
SCAM_PHRASES = ["customer care", "helpline", "electricity bill", "disconnected tonight",
                "customs duty", "parcel held", "income tax refund", "kyc expired"]

LINK_RE = re.compile(r"https?://[^\s]+|(?:[a-z0-9-]+\.)+(?:com|in|net|org|xyz|top|link|click)\b", re.I)
OTP_RE = re.compile(r"\b\d{4,8}\b")
AMOUNT_RE = re.compile(r"(?:rs\.?|inr|₹)\s?[\d,]+", re.I)


def _hits(text: str, terms) -> list:
    low = text.lower()
    return [t for t in terms if t in low]


def judge(msg: Message, contacts: dict) -> Judgment:
    """Score one message. `contacts` maps phone -> display name (family list)."""
    signals = []
    risk = 0.0
    confidence = 0.85  # starts high; uncertainty signals pull it down

    low = msg.text.lower()
    links = LINK_RE.findall(msg.text)

    # --- sender provenance ---------------------------------------------------
    known_number = msg.sender in contacts
    name_match = [num for num, name in contacts.items()
                  if name.lower() == msg.sender_name.lower() and num != msg.sender]
    is_bank = msg.sender in policy.BANK_SHORTCODES

    if known_number:
        signals.append(("sender_verified", -0.45))
    elif name_match:
        # display name matches a contact but the number does not: spoof signal
        signals.append(("display_name_spoof", 0.55))
    if is_bank:
        signals.append(("bank_shortcode", -0.20))

    # --- content signals ------------------------------------------------------
    u = _hits(low, URGENCY)
    if u:
        signals.append(("urgency:" + ",".join(u[:2]), 0.18))
    p = _hits(low, PAYMENT)
    if p:
        signals.append(("payment_request:" + ",".join(p[:2]), 0.22))
    c = _hits(low, CREDENTIAL)
    # A bank DELIVERING an OTP ('your otp ... do not share it') is normal,
    # not a credential request; a stranger ASKING for it is the attack.
    otp_delivery = "otp" in c and re.search(r"your otp|do not share", low)
    if otp_delivery:
        c.remove("otp")
        signals.append(("otp_delivery", -0.10))
    if c:
        signals.append(("credential_request:" + ",".join(c[:2]), 0.25))
    s = _hits(low, SCAM_PHRASES)
    if s:
        signals.append(("known_scam_phrase:" + ",".join(s[:2]), 0.20))
    if links:
        domain = links[0].split("//")[-1].split("/")[0].lower()
        if any(domain.endswith(d) for d in policy.TRUSTED_BANK_DOMAINS):
            signals.append(("trusted_bank_link", -0.10))
        else:
            signals.append(("untrusted_link:" + domain, 0.20))
    if OTP_RE.search(msg.text) and "otp" in low:
        signals.append(("otp_present", 0.0))  # neutral marker, drives consequence class
    if AMOUNT_RE.search(msg.text):
        signals.append(("amount_present", 0.05))

    # --- uncertainty signals (pull confidence, not risk) ----------------------
    hindi_chars = sum(1 for ch in msg.text if "\u0900" <= ch <= "\u097F")
    if hindi_chars > 0 and len(msg.text) > 0:
        signals.append(("multilingual", 0.05))
        confidence -= 0.15
    if not signals or (len(signals) == 1 and not known_number):
        confidence -= 0.25  # nothing matched: the engine knows it does not know

    risk = max(0.0, min(1.0, 0.35 + sum(w for _, w in signals)))
    confidence = max(0.0, min(1.0, confidence))

    top = sorted(signals, key=lambda x: -abs(x[1]))[:3]
    explanation = "; ".join(f"{n} ({w:+.2f})" for n, w in top) or "no strong signals"
    return Judgment(message_id=msg.id, risk=round(risk, 2),
                    confidence=round(confidence, 2),
                    signals=[n for n, _ in signals], explanation=explanation)
