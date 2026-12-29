"""Invoice/payment follow-up agent core (Future AGI Hacks Track 1 prep).

Pure stdlib, no network, no kit. Design goals from official judging:
real value, works live, doesn't hallucinate, agent design; judges stop the
agent halfway on a new task and it must still finish -> durable checkpoint
after every step, resume is idempotent, sending requires human approval.
Grounding: every drafted message may only use fields present in the invoice
record; missing fields block drafting instead of being invented.
"""
import json, os, hashlib

REQUIRED = ("invoice_id", "client_name", "amount", "currency", "due_date")
STEPS = ("validate", "classify", "draft", "await_approval", "send", "log")

def fingerprint(inv):
    return hashlib.sha256(json.dumps(inv, sort_keys=True).encode()).hexdigest()[:16]

class Checkpoint:
    def __init__(self, path):
        self.path = path
        self.state = json.load(open(path)) if os.path.exists(path) else {}
    def save(self):
        tmp = self.path + ".tmp"
        json.dump(self.state, open(tmp, "w"), indent=1)
        os.replace(tmp, self.path)  # atomic: a stop mid-write keeps last good state

def classify(inv, today):
    """today/due_date are ISO dates; string compare is valid for ISO format."""
    if inv.get("paid"):
        return "paid"
    if today > inv["due_date"]:
        return "overdue"
    if today == inv["due_date"]:
        return "due_today"
    return "upcoming"

def draft(inv, kind):
    missing = [f for f in REQUIRED if not inv.get(f)]
    if missing:
        raise ValueError(f"refusing to draft, missing fields: {missing}")
    tone = {"overdue": "a gentle reminder that payment is now overdue",
            "due_today": "a reminder that payment is due today",
            "upcoming": "an advance note ahead of the due date"}[kind]
    return (f"Hi {inv['client_name']}, this is {tone} for invoice "
            f"{inv['invoice_id']} of {inv['currency']} {inv['amount']}, "
            f"due {inv['due_date']}. Please let us know if anything is unclear.")

def run(inv, today, ckpt_path, approve=False, stop_after=None, sent=None):
    """Process one invoice; safe to re-run after a stop at any step."""
    sent = sent if sent is not None else []
    ck = Checkpoint(ckpt_path)
    key = fingerprint(inv)
    rec = ck.state.setdefault(key, {"done": [], "invoice_id": inv.get("invoice_id")})
    for step in STEPS:
        if step in rec["done"]:
            continue
        if step == "validate":
            missing = [f for f in REQUIRED if not inv.get(f)]
            if missing:
                rec["blocked"] = f"missing {missing}"; ck.save()
                return {"status": "blocked", "reason": rec["blocked"]}
        elif step == "classify":
            rec["kind"] = classify(inv, today)
            if rec["kind"] == "paid":
                rec["done"] = list(STEPS); ck.save()
                return {"status": "paid_no_action"}
        elif step == "draft":
            rec["draft"] = draft(inv, rec["kind"])
        elif step == "await_approval":
            if not approve:
                ck.save()
                return {"status": "awaiting_approval", "draft": rec["draft"]}
            rec["approved"] = True
        elif step == "send":
            if not rec.get("approved"):
                raise RuntimeError("send without approval")
            if key not in [s["key"] for s in sent]:  # idempotent send
                sent.append({"key": key, "to": inv["client_name"], "body": rec["draft"]})
            rec["sent"] = True
        elif step == "log":
            rec["logged"] = True
        rec["done"].append(step)
        ck.save()  # checkpoint after EVERY step: stop-anywhere safe
        if stop_after == step:
            return {"status": f"stopped_after_{step}"}
    return {"status": "completed", "kind": rec["kind"], "sent": rec.get("sent", False)}
