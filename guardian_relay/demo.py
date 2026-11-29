"""Scripted demo driver: feeds the demo inbox into a running server, slowly
enough to watch. The human decisions in the video are made through the UI,
not by this script - it only plays the phone's role."""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request

FEED = os.path.join(os.path.dirname(__file__), "..", "data", "inbox_feed.json")
BASE = os.environ.get("GR_BASE", "http://127.0.0.1:8377")


def post(path, payload):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def main():
    delay = float(sys.argv[1]) if len(sys.argv) > 1 else 2.5
    with open(FEED) as f:
        feed = json.load(f)
    for item in feed:
        res = post("/api/ingest", item)
        print(f"[{res.get('route','?'):>12}] risk={res.get('risk')} "
              f"conf={res.get('confidence')} :: {item['sender_name']}")
        time.sleep(delay)
    print("Feed complete. Human decisions happen in the UI.")


if __name__ == "__main__":
    main()
