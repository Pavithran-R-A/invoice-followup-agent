"""Invoice/payment follow-up agent core (Future AGI Hacks Track 1 prep).

Pure stdlib, no network, no kit. Design goals from official judging:
real value, works live, doesn't hallucinate, agent design; judges stop the
agent halfway on a new task and it must still finish -> durable checkpoint
after every step, resume is idempotent, sending requires human approval.
Grounding: every drafted message may only use fields present in the invoice
record; missing fields block drafting instead of being invented.
"""
import json, os, hashlib, math, re
from datetime import date

REQUIRED = ("invoice_id", "client_name", "amount", "currency", "due_date")
STEPS = ("validate", "classify", "draft", "await_approval", "send", "log")

def fingerprint(inv):
    # Canonicalise so the same invoice in a different representation
    # (12500 vs "12,500" vs "12500.00", "inr" vs "INR", paid absent vs
    # False) maps to one checkpoint record and can never send twice.
    canon = {}
    for k, v in inv.items():
        if k == "amount":
            try: v = ("%.2f" % float(str(v).replace(",", "")))
            except (ValueError, TypeError): v = str(v)
        elif k == "currency":
            v = str(v).strip().upper()
        elif isinstance(v, str):
            v = v.strip()
        canon[k] = v
    canon.setdefault("paid", False)
    return hashlib.sha256(json.dumps(canon, sort_keys=True, default=str).encode()).hexdigest()[:16]

class Checkpoint:
    def __init__(self, path):
        self.path = path
        self.state = {}
        if os.path.exists(path):
            try:
                self.state = json.load(open(path))
                if not isinstance(self.state, dict): raise ValueError("checkpoint not a dict")
            except (ValueError, OSError):
                os.replace(path, path + ".corrupt")  # preserve evidence, start clean
                self.state = {}
    def save(self):
        parent = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(parent, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.state, f, indent=1)
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp, self.path)  # atomic: a stop mid-write keeps last good state

def validate(inv, today):
    """Return list of problems; empty = safe to draft from. Never guess/fix data."""
    problems = [f"missing {f}" for f in REQUIRED
                if inv.get(f) is None or (isinstance(inv.get(f), str) and not inv[f].strip())]
    if problems: return problems
    for f in ("invoice_id", "client_name", "currency", "due_date"):
        if not isinstance(inv[f], str):
            problems.append(f"{f} must be text")
        elif any(ord(c) < 32 or ord(c) == 127 for c in inv[f]):
            problems.append(f"{f} must not contain control characters")
    if isinstance(inv["amount"], bool) or not isinstance(inv["amount"], (int, float, str)):
        problems.append("amount not numeric")
    elif isinstance(inv["amount"], str) and not re.fullmatch(
            r"[0-9]{1,3}(,[0-9]{3})+(\.[0-9]+)?|[0-9]{1,2}(,[0-9]{2})+,[0-9]{3}(\.[0-9]+)?|[0-9]+(\.[0-9]+)?", inv["amount"].strip()):
        # accept Western (12,500) and Indian lakh (12,34,567) grouping; reject
        # "1_000", "1e5", "+5", ".5", non-ASCII digits: float() accepts them, a client
        # reading the draft would not recognise them as the invoice amount
        problems.append("amount not a plain number")
    else:
        try:
            amt = float(str(inv["amount"]).replace(",", ""))
            if not math.isfinite(amt): problems.append("amount must be finite")
            elif amt <= 0: problems.append("amount must be > 0")
            elif abs(amt - round(amt, 2)) > 1e-9 or round(amt, 2) == 0:
                # sub-paise amounts draft as a different (or 0.00) figure
                problems.append("amount must be exact to 2 decimal places")
        except ValueError:
            problems.append("amount not numeric")
    for label, val in (("due_date", inv["due_date"]), ("today", today)):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(val)):
            problems.append(f"{label} not YYYY-MM-DD date: {val!r}"); continue
        try: date.fromisoformat(str(val))
        except ValueError: problems.append(f"{label} not a real date: {val!r}")
    if "paid" in inv and not isinstance(inv["paid"], bool):
        problems.append("paid must be true/false, not text")
    if not re.fullmatch(r"[A-Za-z]{3}", str(inv["currency"]).strip()):
        problems.append("currency must be a 3-letter code")
    return problems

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
    amt = float(str(inv["amount"]).replace(",", ""))
    return (f"Hi {str(inv['client_name']).strip()}, this is {tone} for invoice "
            f"{inv['invoice_id']} of {str(inv['currency']).strip().upper()} {amt:.2f}, "
            f"due {inv['due_date']}. Please let us know if anything is unclear.")

def run(inv, today, ckpt_path, approve=False, stop_after=None, sent=None):
    """Process one invoice; safe to re-run after a stop at any step."""
    sent = sent if sent is not None else []
    ck = Checkpoint(ckpt_path)
    key = fingerprint(inv)
    rec = ck.state.get(key)
    if not isinstance(rec, dict) or not isinstance(rec.get("done"), list) \
            or not all(isinstance(x, str) for x in rec["done"]):
        rec = {"done": [], "invoice_id": inv.get("invoice_id")}
        ck.state[key] = rec
    # A paid invoice legitimately has no draft: never let the repair below
    # strip its steps and re-draft it (that crashed with KeyError 'paid').
    if rec.get("kind") == "paid" and not rec.get("sent"):
        return {"status": "paid_no_action"}  # paid: no action, whatever today says
    # Repair inconsistent/corrupt records instead of crashing or trusting them:
    # a step marked done whose output is missing must be redone.
    if "classify" in rec["done"] and rec.get("kind") not in ("overdue", "due_today", "upcoming", "paid") \
            and "send" not in rec["done"]:
        rec["done"] = [x for x in rec["done"] if x not in ("classify", "draft", "await_approval")]
        for f in ("kind", "draft", "approved"): rec.pop(f, None)
    if "await_approval" in rec["done"] and not rec.get("approved") and "send" not in rec["done"]:
        rec["done"] = [x for x in rec["done"] if x != "await_approval"]
    if "draft" in rec["done"] and not rec.get("draft"):
        rec["done"] = [x for x in rec["done"] if x not in ("draft", "await_approval", "send", "log")]
        rec.pop("approved", None); rec.pop("sent", None)
    if "send" in rec["done"] and not rec.get("sent"):
        rec["done"] = [x for x in rec["done"] if x not in ("send", "log")]
    # Date moved since classification (stop/resume across days): a stale
    # "upcoming" draft must not be sent once the invoice is overdue.
    if "classify" in rec["done"] and "send" not in rec["done"] \
            and not validate(inv, today) and rec.get("kind") != classify(inv, today):
        rec["done"] = [x for x in rec["done"] if x not in ("classify", "draft", "await_approval")]
        for f in ("kind", "draft", "approved"): rec.pop(f, None)
    # Validate on every resume, not only the first run: a stop/resume with
    # a malformed "today" must block, never classify by string compare.
    if "send" not in rec["done"]:
        problems = validate(inv, today)
        if problems:
            rec["blocked"] = "; ".join(problems); ck.save()
            return {"status": "blocked", "reason": rec["blocked"]}
        rec.pop("blocked", None)
    # Same invoice_id already sent under another record (representation
    # change / older checkpoint format): never send a second follow-up.
    if "send" not in rec["done"] and any(
            isinstance(r, dict) and r.get("sent") and r.get("invoice_id") == inv.get("invoice_id")
            for k2, r in ck.state.items() if k2 != key):
        return {"status": "already_sent", "kind": rec.get("kind")}
    for step in STEPS:
        if step in rec["done"]:
            continue
        if step == "validate":
            problems = validate(inv, today)
            if problems:
                rec["blocked"] = "; ".join(problems); ck.save()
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
            if key not in [s.get("key") for s in sent if isinstance(s, dict)]:  # idempotent send
                sent.append({"key": key, "to": inv["client_name"], "body": rec["draft"]})
            rec["sent"] = True
        elif step == "log":
            rec["logged"] = True
        rec["done"].append(step)
        ck.save()  # checkpoint after EVERY step: stop-anywhere safe
        if stop_after == step:
            return {"status": f"stopped_after_{step}"}
    return {"status": "completed", "kind": rec.get("kind") or classify(inv, today), "sent": rec.get("sent", False)}

DEMO_INVOICES = [
    {"invoice_id": "INV-1042", "client_name": "Meera Stores", "amount": 12500,
     "currency": "INR", "due_date": "2026-12-20"},
    {"invoice_id": "INV-1043", "client_name": "Kumar Traders", "amount": 4800,
     "currency": "INR", "due_date": "2026-12-29"},
    {"invoice_id": "INV-1044", "client_name": "Anitha Textiles", "amount": 21000,
     "currency": "INR", "due_date": "2027-01-05", "paid": True},
]

if __name__ == "__main__":
    import sys, tempfile
    today = sys.argv[1] if len(sys.argv) > 1 else "2026-12-29"
    ckpt = os.path.join(tempfile.mkdtemp(), "demo-checkpoint.json")
    sent = []
    for inv in DEMO_INVOICES:
        result = run(inv, today, ckpt, approve=False, sent=sent)
        print(inv["invoice_id"], result["status"])
        if result.get("draft"):
            print("  draft (awaiting approval, not sent):", result["draft"])
    print(f"sent={len(sent)} (approval gate held; nothing sent without approval)")
