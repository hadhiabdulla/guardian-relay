# Decision map

Every choice the system makes is one of five typed decisions. The line
between rule and model is drawn where the brief asks for it: structured
judgment classifies and scores; rules decide what the system is allowed to
do with that score.

| # | Decision | Type | Rule or model | Why the line is there |
|---|----------|------|---------------|-----------------------|
| 1 | **Route** (`route_message`) | routing | Model scores, rules route | Risk and confidence come from `engine.judge` (structured judgment with named signals). The routing bands (`AUTO_ALLOW` ≤ 0.25, review band, `QUARANTINE` ≥ 0.75) are rules, because "where a message may go" is a certainty the family must be able to audit, not a learned behavior. |
| 2 | **Confidence gate** (inside `route_message`) | guard | Pure rule | Below confidence 0.60 nothing routes itself, whatever the score says. A confident-looking guess about a stranger's money message is worse than asking. |
| 3 | **Permission** (`permission_check`) | authorization | Pure rule | `allow` is the only automatic action. Replies, releases, blocks and purges are human-only. `send_money`, `share_otp`, `read_otp_aloud`, `open_link` are on a never list with no code path at all. |
| 4 | **Escalation** (`should_escalate`) | escalation | Rule over model output | High-consequence signals (payment, OTP, credentials, links) with confidence under 0.80 page the human guardian. Consequence and confidence diverging is exactly when automation hurts. |
| 5 | **Undo** (`undo_allowed`) | recovery | Pure rule | Quarantines release freely inside a 7-day retention window; purges are irreversible and always need approval. |

## What the model layer actually is

`engine.judge` is a transparent scorer: every fraction of risk comes from a
named signal (sender provenance, display-name spoof, urgency, payment,
credential request, known scam phrasing, link trust, language mixing), and
the top signals are attached to the judgment as the explanation shown to the
human. An LLM worker could replace the language-sensitive signals where a
model is available; the harness (gates, permissions, escalation, undo) is
identical either way, so the safety properties do not depend on the model.
