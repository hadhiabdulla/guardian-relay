"""Record the Guardian Relay demo video (dev-only tool; needs playwright).

Drives the real UI at human pace: feed arrives, guardian reviews the queue,
releases the wrongly-held bank alert (the recorded failure), approves and
rejects staged drafts, checks the audit trail, and uses the kill switch.
Output: /tmp/guardian-relay-demo.webm (convert to mp4 with ffmpeg).

Run: python3 tools/record_demo.py
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8377"
ROOT = os.path.join(os.path.dirname(__file__), "..")
STATE = os.path.join(ROOT, "data", "state.json")
FEED = os.path.join(ROOT, "data", "inbox_feed.json")
OUT = "/tmp/guardian-relay-demo.webm"


def post(path, payload):
    req = urllib.request.Request(BASE + path, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def human_click(pg, locator):
    box = locator.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    pg.mouse.move(x - 260, y - 120, steps=18)
    pg.wait_for_timeout(320)
    pg.mouse.move(x, y, steps=22)
    pg.wait_for_timeout(380)
    locator.click()
    pg.wait_for_timeout(700)


def main():
    if os.path.exists(STATE):
        os.remove(STATE)
    srv = subprocess.Popen([sys.executable, "-m", "guardian_relay.server"],
                           cwd=ROOT, env={**os.environ, "GR_PORT": "8377"},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1440, "height": 900},
                                record_video_dir="/tmp",
                                record_video_size={"width": 1440, "height": 900})
            pg = ctx.new_page()
            pg.goto(BASE)
            pg.wait_for_timeout(2500)

            feed = json.load(open(FEED))
            # messages arrive one at a time; guardian watches them land
            for item in feed:
                post("/api/ingest", item)
                pg.wait_for_timeout(2600)

            pg.wait_for_timeout(2000)

            # the recorded failure: legit ICICI alert was held -> release it
            icici_card = pg.locator("section:nth-child(2) .card", has_text="ICICI Bank")
            icici_card.scroll_into_view_if_needed()
            pg.wait_for_timeout(2500)  # reading the evidence
            human_click(pg, icici_card.get_by_text("Release to parent"))
            pg.wait_for_timeout(1500)

            # approve the staged warning reply for the electricity scam
            draft = pg.locator("section:nth-child(2) .card", has_text="electricity")
            draft = pg.locator("section:nth-child(2) .card", has_text="Draft warning reply").first
            draft.scroll_into_view_if_needed()
            pg.wait_for_timeout(1800)
            human_click(pg, draft.get_by_text("Approve"))
            pg.wait_for_timeout(1200)

            # reject the courier scam's staged draft
            draft2 = pg.locator("section:nth-child(2) .card", has_text="Draft warning reply").first
            draft2.scroll_into_view_if_needed()
            pg.wait_for_timeout(1500)
            human_click(pg, draft2.get_by_text("Reject"))
            pg.wait_for_timeout(1500)

            # audit trail: scroll it into view and let it speak
            log = pg.locator("#log")
            log.evaluate("el => el.parentElement.scrollTo(0, 0)")
            pg.wait_for_timeout(3000)

            # kill switch: halt, prove refusal, resume
            human_click(pg, pg.locator("#halt"))
            pg.wait_for_timeout(800)
            post("/api/ingest", {"sender": "+919812345678", "sender_name": "Unknown",
                                 "text": "Final notice: your account will be suspended. Pay now."})
            pg.wait_for_timeout(2500)  # banner shows, nothing processed
            human_click(pg, pg.locator("#halt"))
            pg.wait_for_timeout(2000)

            pg.wait_for_timeout(1500)
            ctx.close()
            b.close()
    finally:
        srv.terminate()
        srv.wait()

    videos = sorted((os.path.join("/tmp", f) for f in os.listdir("/tmp")
                     if f.endswith(".webm")), key=os.path.getmtime)
    if videos:
        os.replace(videos[-1], OUT)
        print("recorded:", OUT)


if __name__ == "__main__":
    main()
