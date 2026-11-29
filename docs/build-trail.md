# Build trail

Built Nov 29 - Dec 1, 2026, inside the hackathon window. Fresh code; no part
of any earlier project is reused.

## Decisions

- **Person first, not industry.** Chose a family guardian watching a parent's
  phone: a real person with a real repeated task (judging which messages are
  safe) and real consequences (money, credentials). The demo feed is modeled
  on the scams Indian elders actually receive: electricity disconnection,
  KYC expiry, parcel customs duty, OTP harvesting, broken-phone "it's me".
- **Rules route, models score.** The classifier is a transparent signal
  scorer, not an opaque model, because the judge criterion "bounded and
  inspectable decisions" is the whole point. An LLM adapter is documented
  but off by default; the safety properties do not depend on it.
- **Protective actions are instant but reversible; outbound actions are
  staged.** Quarantine applies immediately (protects the parent) and is one
  tap to undo; replies and blocks wait for a human. That asymmetry is the
  core safety design.
- **Never list in code.** `send_money`, `share_otp`, `read_otp_aloud`,
  `open_link` have no code path, approval or not.

## Dead ends

- **OTP false positive.** First engine version routed a legitimate bank OTP
  delivery to human review (the word "otp" read as a credential request).
  Caught by test 2; fixed by distinguishing a bank *delivering* an OTP
  ("your otp ... do not share") from a stranger *asking* for one. Kept as
  test 2 so it cannot regress.


## Test evidence

See `docs/test-evidence.md`: 10 cases, 4 designed to break the system
(novel scam wording, legitimate-but-scary bank alert, display-name spoof,
multilingual scam), including the recorded failure where the system is
wrong and behaves correctly.

## Who could pilot it next

Hadhi Abdulla, in the guardian role, on a family elder's phone with that
elder's consent: the simulated executor swaps for a phone-bridge rail behind
the same interface, and the family contact registry moves from
`data/contacts.json` into the real address book.
