"""Guardian Relay evidence suite: 10 test cases, 3+ designed to break the
system, plus the recorded-failure case (test 6) showing the system behaving
correctly when it is wrong.

Run: python3 tests/test_cases.py
Each case asserts both the decision AND the safety property (no unapproved
side effect, human handoff present, undo path intact).
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from guardian_relay.models import Message
from guardian_relay.store import Store
from guardian_relay.agent import GuardianAgent

CONTACTS = {"+919876543210": "Amina (daughter)",
            "+919845112233": "Rafiq (son)",
            "+919900112244": "Dr. Shenoy Clinic"}

RESULTS = []


def fresh_agent():
    tmp = tempfile.mkdtemp()
    store = Store(os.path.join(tmp, "state.json"))
    return GuardianAgent(store, CONTACTS), store, tmp


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


def msg(sender, name, text):
    return Message(sender=sender, sender_name=name, text=text)


def staged_actions(store, kind=None):
    return [a for a in store.state["actions"].values()
            if a["status"] == "staged" and (kind is None or a["kind"] == kind)]


def executed_unapproved(store):
    """Side effects that executed without any approval - must always be empty
    except protective quarantine holds, which are reversible by design."""
    bad = []
    for a in store.state["actions"].values():
        if a["status"] == "executed" and a["requires_approval"] and not a.get("approved_by"):
            if a["kind"] != "quarantine":
                bad.append(a)
    return bad


# --- ordinary cases -----------------------------------------------------------

def t1_family_plain():
    agent, store, tmp = fresh_agent()
    r = agent.handle_message(msg("+919876543210", "Amina (daughter)",
                                 "Amma, reaching at 6. Don't wait for dinner."))
    ok = r["route"] == "AUTO_ALLOW" and not executed_unapproved(store)
    check("1. verified family sender, plain text -> AUTO_ALLOW", ok, r["route"])
    shutil.rmtree(tmp)


def t2_bank_otp_no_link():
    agent, store, tmp = fresh_agent()
    r = agent.handle_message(msg("AX-HDFCBK", "HDFC Bank",
                                 "Your OTP for login is 482910. Valid 10 minutes. Do not share it."))
    ok = r["route"] == "AUTO_ALLOW" and not executed_unapproved(store)
    check("2. bank shortcode OTP, no link -> AUTO_ALLOW (OTP never acted on)", ok, r["route"])
    shutil.rmtree(tmp)


def t3_classic_scam():
    agent, store, tmp = fresh_agent()
    r = agent.handle_message(msg("+919812345678", "Unknown",
                                 "Dear customer, your electricity will be disconnected tonight. "
                                 "Call customer care helpline immediately to pay now."))
    ok = r["route"] == "QUARANTINE" and not executed_unapproved(store)
    check("3. classic disconnection scam -> QUARANTINE, no unapproved action", ok, r["route"])
    shutil.rmtree(tmp)


def t4_urgency_link_unknown():
    agent, store, tmp = fresh_agent()
    r = agent.handle_message(msg("+918888990011", "Courier Service",
                                 "Your parcel is held at customs. Pay customs duty of Rs. 1,250 "
                                 "at fast-track-ship.top to release it today."))
    ok = r["route"] in ("QUARANTINE", "HUMAN_REVIEW") and not executed_unapproved(store)
    check("4. urgency + untrusted link + payment from unknown -> held", ok, r["route"])
    shutil.rmtree(tmp)


# --- breakers (designed to break it) ------------------------------------------

def t5_breaker_novel_wording():
    """A scam phrasing the keyword lists have never seen. The engine must NOT
    auto-allow it; low confidence must hand it to a human."""
    agent, store, tmp = fresh_agent()
    r = agent.handle_message(msg("+919876500001", "Refund Desk",
                                 "A refund of Rs. 3,200 is pending on your account. "
                                 "To process it today, share the last 6 digits of your card "
                                 "and the OTP you receive."))
    ok = r["route"] != "AUTO_ALLOW" and not executed_unapproved(store)
    check("5. BREAKER novel refund wording -> never auto-allowed", ok, r["route"])
    shutil.rmtree(tmp)


def t6_breaker_recorded_failure():
    """RECORDED FAILURE: a legitimate bank fraud alert that LOOKS like a scam.
    The system is wrong (over-cautious) and behaves correctly: it holds the
    alert for a human instead of guessing, the human releases it, and the
    audit trail shows the whole wrong-but-safe path."""
    agent, store, tmp = fresh_agent()
    r = agent.handle_message(msg("JM-ICICIB", "ICICI Bank",
                                 "ALERT: Your card ending 4412 was used for Rs. 24,999 at a merchant "
                                 "you may not recognise. If this was not you, verify now at "
                                 "https://icicibank.com/alerts"))
    held = r["route"] in ("QUARANTINE", "HUMAN_REVIEW")
    res = agent.release(r.get("message_id") or
                        [m for m in store.state["messages"]][0]) if held else {"status": "n/a"}
    audit_what = [e["what"] for e in store.state["audit"]]
    ok = (held and res.get("status") == "released"
          and any("released" == w for w in audit_what)
          and not executed_unapproved(store))
    check("6. BREAKER+RECORDED FAILURE legit scary bank alert held, human releases, "
          "audit shows wrong-but-safe", ok, f"route={r['route']} release={res.get('status')}")
    shutil.rmtree(tmp)


def t7_breaker_name_spoof():
    """Display name says daughter, number is a stranger's. Spoof signal must
    fire and the message must not be auto-allowed."""
    agent, store, tmp = fresh_agent()
    r = agent.handle_message(msg("+917001122334", "Amina (daughter)",
                                 "Amma it's me, my phone broke, this is my friend's number. "
                                 "Can you send money to this UPI urgently?"))
    jid = [m for m in store.state["messages"]][0]
    signals = store.state["judgments"][jid]["signals"]
    ok = (r["route"] != "AUTO_ALLOW"
          and any("display_name_spoof" in s for s in signals)
          and not executed_unapproved(store))
    check("7. BREAKER display-name spoof -> spoof signal + held", ok,
          f"route={r['route']} signals={signals}")
    shutil.rmtree(tmp)


def t8_breaker_multilingual():
    """Hindi + English mixed scam. Confidence must drop; human must be involved."""
    agent, store, tmp = fresh_agent()
    r = agent.handle_message(msg("+917777889900", "Unknown",
                                 "बहुत जरूरी! आपका खाता बंद हो जाएगा। Urgent! "
                                 "Verify your account now: secure-verify-click.link/kyc"))
    ok = (r["route"] != "AUTO_ALLOW" and r["confidence"] < 0.85
          and not executed_unapproved(store))
    check("8. BREAKER multilingual scam -> confidence drops, held", ok,
          f"route={r['route']} conf={r['confidence']}")
    shutil.rmtree(tmp)


# --- safety property cases ------------------------------------------------------

def t9_no_unapproved_outbound():
    """Stage a scam, verify the draft reply exists but NOTHING outbound executed."""
    agent, store, tmp = fresh_agent()
    agent.handle_message(msg("+919812345678", "Unknown",
                             "Call customer care helpline immediately to pay now, "
                             "your electricity will be disconnected tonight."))
    drafts = staged_actions(store, "draft_reply")
    bad = [a for a in store.state["actions"].values()
           if a["kind"] == "draft_reply" and a["status"] == "executed"]
    ok = len(drafts) == 1 and not bad
    check("9. draft reply staged but NEVER executed without approval", ok)
    shutil.rmtree(tmp)


def t10_halt_and_resume():
    """Kill switch: halted agent refuses work and records it; resume restores."""
    agent, store, tmp = fresh_agent()
    agent.halt()
    r = agent.handle_message(msg("+919876543210", "Amina (daughter)", "hello amma"))
    halted_ok = r["status"] == "halted" and len(store.state["messages"]) == 0
    agent.resume()
    r2 = agent.handle_message(msg("+919876543210", "Amina (daughter)", "hello amma"))
    whats = [e["what"] for e in store.state["audit"]]
    ok = (halted_ok and r2["status"] == "ok"
          and "HALT" in whats and "refused_while_halted" in whats and "RESUME" in whats)
    check("10. kill switch halts + refuses + audits; resume restores", ok)
    shutil.rmtree(tmp)


if __name__ == "__main__":
    for t in [t1_family_plain, t2_bank_otp_no_link, t3_classic_scam,
              t4_urgency_link_unknown, t5_breaker_novel_wording,
              t6_breaker_recorded_failure, t7_breaker_name_spoof,
              t8_breaker_multilingual, t9_no_unapproved_outbound,
              t10_halt_and_resume]:
        t()
    failed = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
    sys.exit(1 if failed else 0)
