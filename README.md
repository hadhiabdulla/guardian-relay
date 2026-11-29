# Guardian Relay

A guardian agent that screens an elderly parent's incoming payment, OTP and
phishing messages, quarantines what it cannot trust, and **never acts without
a human yes**. Built for the StudentChakra hackathon
"Agents that act. Systems that answer." (Nov 29 – Dec 1, 2026).

Demo video: https://youtu.be/mNfxBcvy8u8

## The person and the task

The workflow owner is a **family guardian** — an adult child who quietly
watches over a parent's phone. The parent receives bank SMS, OTPs, delivery
texts and a steady stream of scam messages. They hate having to judge which
is which, and one wrong tap can cost real money. Guardian Relay reads the
inbox feed, makes small inspectable decisions, and hands the risky ones to
the human guardian with the evidence attached.

## What the agent does

- **Perceives** a message feed (demo: `data/inbox_feed.json`).
- **Decides** through typed, bounded decisions (see `docs/decision-map.md`):
  route, confidence gate, permission check, escalation, undo.
- **Acts** only inside its permissions: auto-allow is the only automatic
  action. Replies, blocks and deletions are staged drafts that execute only
  after human approval (demo executor is a simulated rail, clearly labeled).
- **Observes** every step into an append-only audit log.
- **Recovers**: a kill switch halts the agent; every quarantine is
  reversible; nothing is purged without approval.

## Honest failure

The system is built to be wrong safely. When confidence is low or the
message does not match anything it knows, it does not guess — it escalates
to the human. One recorded failure (a legitimate bank alert quarantined by
mistake, released by the guardian) is part of the demo and the test suite.

## Run it

```bash
python3 -m guardian_relay.server      # serves the guardian UI on :8377
python3 -m guardian_relay.demo        # scripted demo run against the UI
python3 tests/test_cases.py           # 10 test cases, 3+ breakers
```

No dependencies beyond the Python 3 standard library.

## What's inside

| Path | What it is |
|------|------------|
| `guardian_relay/engine.py` | Transparent signal-scoring judgment with named evidence |
| `guardian_relay/decisions.py` | The five typed decisions and where the rule/model lines are drawn |
| `guardian_relay/agent.py` | The loop: perceive, decide, act inside permissions, observe, recover |
| `guardian_relay/server.py` | The family guardian console (inbox, decision queue, audit trail, kill switch) |
| `tests/test_cases.py` | 10 cases: 4 breakers + 1 recorded failure, all passing |
| `docs/` | Decision map, accountability layer, build trail, test evidence |
| `tools/record_demo.py` | Dev-only recorder used to capture the demo video |

## Disclosure

This project was built with AI development assistance (code, tests and
documentation were drafted by an AI assistant under the direction of the
submitting student). The classification core is a transparent, explainable
rules + structured-judgment engine by design; an optional LLM worker
interface is documented but disabled by default. All claims in this package
describe only what is actually implemented and tested here.
