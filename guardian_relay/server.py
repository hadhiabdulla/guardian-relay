"""Guardian UI: a single-page view for the human guardian, stdlib http.server.

Panels: Parent's inbox (what the parent sees), Needs your decision (staged
actions and held messages), Audit trail (append-only). Kill switch top right.
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .models import Message
from .agent import GuardianAgent
from .store import Store

DEFAULT_STATE = os.path.join(os.path.dirname(__file__), "..", "data", "state.json")
CONTACTS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "contacts.json")

PAGE = """<!doctype html><html><head><meta charset=utf-8><title>Guardian Relay</title>
<style>
*{box-sizing:border-box;font:14px/1.45 -apple-system,Segoe UI,Roboto,sans-serif}
body{margin:0;background:#0f1216;color:#e6e9ee}
header{display:flex;align-items:center;gap:12px;padding:12px 18px;background:#171c23;border-bottom:1px solid #262d38}
h1{font-size:16px;margin:0;flex:1}
#halt{background:#5b1f1f;color:#ffb4b4;border:1px solid #8a3030;padding:6px 14px;border-radius:8px;cursor:pointer}
#halt.running{background:#1f3a5b;color:#b4d4ff;border-color:#305a8a}
main{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;padding:12px 18px}
section{background:#171c23;border:1px solid #262d38;border-radius:12px;padding:12px;min-height:70vh;overflow:auto}
h2{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:#8b94a3;margin:0 0 10px}
.card{background:#1e242e;border:1px solid #2c3442;border-radius:10px;padding:10px;margin-bottom:10px}
.card .from{color:#9fd0ff;font-weight:600}
.card .txt{margin:6px 0;color:#cfd6e0}
.meta{font-size:12px;color:#8b94a3}
.badge{display:inline-block;font-size:11px;padding:2px 8px;border-radius:20px;margin-left:6px}
.allow{background:#123a22;color:#7be3a2}.quarantine{background:#4a1d1d;color:#ff9d9d}
.review{background:#4a3a16;color:#ffd97b}.released{background:#24344d;color:#9fc3ff}
button.act{margin:4px 6px 0 0;padding:5px 10px;border-radius:7px;border:1px solid #3a4454;background:#232b37;color:#dbe3ee;cursor:pointer}
button.act:hover{background:#2c3646}
.audit{font-size:12px;color:#9aa3b2;border-bottom:1px dashed #2a3140;padding:5px 0}
.audit b{color:#c7d0dd}
#banner{display:none;background:#5b1f1f;color:#ffd7d7;padding:6px 18px;font-size:13px}
</style></head><body>
<header><h1>Guardian Relay &mdash; family guardian console</h1><span id=status class=meta></span><button id=halt onclick="toggleHalt()">HALT AGENT</button></header>
<div id=banner>Agent halted. New messages are refused until you resume.</div>
<main>
<section><h2>Parent's inbox</h2><div id=inbox></div></section>
<section><h2>Needs your decision</h2><div id=queue></div></section>
<section><h2>Audit trail</h2><div id=log></div></section>
</main>
<script>
let halted=false;
async function api(p,b){const r=await fetch('/api/'+p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return r.json()}
async function toggleHalt(){await api(halted?'resume':'halt');}
async function refresh(){
 const s=await (await fetch('/api/state')).json();halted=s.halted;
 document.getElementById('halt').textContent=halted?'RESUME AGENT':'HALT AGENT';
 document.getElementById('halt').className=halted?'running':'';
 document.getElementById('banner').style.display=halted?'block':'none';
 const msgs=Object.values(s.messages);
 const ib=document.getElementById('inbox');ib.innerHTML='';
 msgs.filter(m=>['AUTO_ALLOW','RELEASED'].includes(s.routes[m.id])).forEach(m=>{
  ib.innerHTML+=`<div class=card><span class=from>${esc(m.sender_name)}</span><span class="badge ${s.routes[m.id]==='RELEASED'?'released':'allow'}">${s.routes[m.id]}</span><div class=txt>${esc(m.text)}</div></div>`});
 const q=document.getElementById('queue');q.innerHTML='';
 msgs.filter(m=>['QUARANTINE','HUMAN_REVIEW'].includes(s.routes[m.id])).forEach(m=>{
  const j=s.judgments[m.id]||{};
  q.innerHTML+=`<div class=card><span class=from>${esc(m.sender_name)}</span><span class="badge ${s.routes[m.id]==='QUARANTINE'?'quarantine':'review'}">${s.routes[m.id]}</span>
  <div class=txt>${esc(m.text)}</div><div class=meta>risk ${j.risk} &middot; confidence ${j.confidence}<br>${esc(j.explanation||'')}</div>
  <button class=act onclick="api('release',{message_id:'${m.id}'}).then(refresh)">Release to parent (undo)</button></div>`});
 Object.values(s.actions).filter(a=>a.status==='staged').forEach(a=>{
  q.innerHTML+=`<div class=card><span class=from>Staged: ${a.kind}</span><div class=txt>${esc(a.detail)}</div>
  <button class=act onclick="api('approve',{action_id:'${a.id}'}).then(refresh)">Approve</button>
  <button class=act onclick="api('reject',{action_id:'${a.id}'}).then(refresh)">Reject</button></div>`});
 const lg=document.getElementById('log');lg.innerHTML='';
 [...s.audit].reverse().slice(0,60).forEach(e=>{
  lg.innerHTML+=`<div class=audit><b>${e.actor}</b> ${esc(e.what)} <span class=meta>${esc(e.detail||'')}</span></div>`});
 document.getElementById('status').textContent=msgs.length+' messages';
}
function esc(t){return String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
refresh();setInterval(refresh,1000);
</script></body></html>"""


def make_handler(agent: GuardianAgent, store: Store):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _body(self):
            n = int(self.headers.get("Content-Length", 0))
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self):
            if self.path == "/api/state":
                return self._json(store.snapshot())
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            p = self.path
            if p == "/api/ingest":
                d = self._body()
                msg = Message(sender=d["sender"], sender_name=d["sender_name"],
                              text=d["text"], lang=d.get("lang", "en"))
                return self._json(agent.handle_message(msg))
            if p == "/api/approve":
                return self._json(agent.approve(self._body()["action_id"]))
            if p == "/api/reject":
                return self._json(agent.reject(self._body()["action_id"]))
            if p == "/api/release":
                return self._json(agent.release(self._body()["message_id"]))
            if p == "/api/halt":
                return self._json(agent.halt())
            if p == "/api/resume":
                return self._json(agent.resume())
            self._json({"error": "unknown endpoint"}, 404)
    return Handler


def main():
    state_path = os.environ.get("GR_STATE", DEFAULT_STATE)
    contacts = {}
    if os.path.exists(CONTACTS_FILE):
        with open(CONTACTS_FILE) as f:
            contacts = json.load(f)
    store = Store(state_path)
    agent = GuardianAgent(store, contacts)
    port = int(os.environ.get("GR_PORT", "8377"))
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(agent, store))
    print(f"Guardian Relay listening on http://127.0.0.1:{port}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
