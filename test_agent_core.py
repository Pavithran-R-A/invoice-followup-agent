import os, tempfile
from agent_core import run, classify, draft

INV = {"invoice_id": "INV-1042", "client_name": "Meera Stores",
       "amount": 12500, "currency": "INR", "due_date": "2026-12-20"}

def ck():
    return os.path.join(tempfile.mkdtemp(), "ckpt.json")

# classify
assert classify(INV, "2026-12-29") == "overdue"
assert classify(INV, "2026-12-20") == "due_today"
assert classify(INV, "2026-12-01") == "upcoming"
assert classify({**INV, "paid": True}, "2026-12-29") == "paid"

# grounding: missing field blocks, never invented
try:
    draft({k: v for k, v in INV.items() if k != "amount"}, "overdue"); assert False
except ValueError:
    pass
assert "INV-1042" in draft(INV, "overdue") and "12500" in draft(INV, "overdue")

# approval gate: no send without approval
sent = []
r = run(INV, "2026-12-29", ck(), approve=False, sent=sent)
assert r["status"] == "awaiting_approval" and sent == []

# stop halfway (judge scenario), resume, finish exactly once
p, sent = ck(), []
assert run(INV, "2026-12-29", p, approve=True, stop_after="draft", sent=sent)["status"] == "stopped_after_draft"
assert sent == []
r = run(INV, "2026-12-29", p, approve=True, sent=sent)
assert r["status"] == "completed" and len(sent) == 1
r = run(INV, "2026-12-29", p, approve=True, sent=sent)  # re-run: no duplicate send
assert r["status"] == "completed" and len(sent) == 1

# paid invoice: no action; incomplete invoice: blocked with reason
assert run({**INV, "paid": True}, "2026-12-29", ck(), approve=True)["status"] == "paid_no_action"
bad = {k: v for k, v in INV.items() if k != "due_date"}
r = run(bad, "2026-12-29", ck(), approve=True)
assert r["status"] == "blocked" and "due_date" in r["reason"]

print("ALL TESTS PASS")
