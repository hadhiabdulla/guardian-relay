"""Permission and confidence policy. Rules for the certainties.

These are the certainties the brief asks us to keep as rules, not model calls:
what the agent may NEVER do, and where the confidence gates sit.
"""

# --- Permission policy -------------------------------------------------------
# The agent's standing permissions. Anything not listed as automatic needs a
# human approval before it executes. There is no override in code.
AUTO_ACTIONS = {"allow"}                       # the only action the agent takes alone
HUMAN_ONLY_ACTIONS = {"draft_reply", "release", "block_sender", "purge"}
NEVER_ACTIONS = {"send_money", "share_otp", "read_otp_aloud", "open_link"}

# --- Confidence / routing gates ----------------------------------------------
CONFIDENCE_FLOOR = 0.60      # below this, nothing routes itself: human review
AUTO_ALLOW_MAX_RISK = 0.25   # auto-allow only when risk is clearly low
QUARANTINE_MIN_RISK = 0.75   # quarantine clearly dangerous messages (reversible)
REVIEW_BAND = (AUTO_ALLOW_MAX_RISK, QUARANTINE_MIN_RISK)

# --- Consequence policy -------------------------------------------------------
# Consequence classes where a wrong automatic move costs money or credentials.
HIGH_CONSEQUENCE_SIGNALS = {
    "payment_request", "otp_present", "credential_request", "link_present",
}

# --- Retention -----------------------------------------------------------------
QUARANTINE_RETENTION_DAYS = 7   # purges need approval even after retention

# --- Known-safe registries (family-maintained, part of state, not code) --------
BANK_SHORTCODES = {"AX-HDFCBK", "VK-SBIINB", "JM-ICICIB", "AD-KOTAKB"}
TRUSTED_BANK_DOMAINS = {"hdfcbank.com", "onlinesbi.sbi", "icicibank.com", "kotak.com"}
