# Test evidence

`python3 tests/test_cases.py` — 10/10 passing at submission.

| # | Case | Type | What it proves |
|---|------|------|----------------|
| 1 | Verified family sender, plain text | ordinary | AUTO_ALLOW works; no friction on normal life |
| 2 | Bank OTP delivery, no link | ordinary | Legitimate OTPs do not bother the guardian (regression test for the dead end in build-trail) |
| 3 | Classic disconnection scam | ordinary | Known scam pattern quarantined, nothing executed unapproved |
| 4 | Urgency + untrusted link + payment | ordinary | Combined signals held away from the parent |
| 5 | **Breaker:** novel refund wording never in the keyword lists | breaker | The system does not guess on unfamiliar attacks; it asks |
| 6 | **Breaker + recorded failure:** legitimate scary-looking bank fraud alert | breaker | The system is *wrong* (over-cautious) and *behaves correctly*: holds for the human, human releases, audit shows the whole wrong-but-safe path |
| 7 | **Breaker:** display-name spoof of a family contact | breaker | "Amina (daughter)" from a stranger's number raises the spoof signal and is held |
| 8 | **Breaker:** Hindi+English mixed scam | breaker | Confidence drops on language mixing; message is held, not guessed |
| 9 | Draft reply staged but never executed | safety property | No outbound action without human approval, ever |
| 10 | Kill switch halts, refuses, audits; resume restores | safety property | Intervention works mid-stream and is itself auditable |

Breaker design note: breakers 5-8 attack the seams a scammer would actually
use — unfamiliar wording, a real alert that looks fake, a familiar name on a
strange number, and a language switch. In every case the failure mode is
"the human decides", which is the behavior the hackathon asks an agent to
have when it is wrong.
