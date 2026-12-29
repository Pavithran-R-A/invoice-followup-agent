"""Local trace + eval evidence for the invoice follow-up agent.

Emits OTLP-shaped span JSON (fi.span.kind attributes, matching Future AGI
Observe conventions) plus deterministic eval scores. If FI_API_KEY and
FI_SECRET_KEY are set in the environment, spans are also POSTed to Future
AGI Cloud (/tracer/v1/traces); without keys nothing leaves the machine.
No keys are ever read from files or invented.
"""
import json, os, tempfile, time, urllib.request
from agent_core import run, classify, draft

INV = {"invoice_id": "INV-1042", "client_name": "Meera Stores",
       "amount": 12500, "currency": "INR", "due_date": "2026-12-20"}

def span(name, kind, attrs, t0):
    return {"name": name, "fi.span.kind": kind,
            "start_unix_ms": int(t0 * 1000), "attributes": attrs}

def main():
    spans, evals = [], {}
    t0 = time.time()
    # grounding eval: draft contains only record fields; missing field blocks
    d = draft(INV, "overdue")
    grounded = all(str(INV[f]) in d for f in ("invoice_id", "client_name", "amount", "currency", "due_date"))
    try:
        draft({k: v for k, v in INV.items() if k != "amount"}, "overdue")
        blocked = False
    except ValueError:
        blocked = True
    evals["grounding"] = 1.0 if (grounded and blocked) else 0.0
    spans.append(span("draft", "tool", {"grounded": grounded, "missing_field_blocked": blocked}, t0))
    # approval-gate eval: no send without approval
    sent = []
    ck = os.path.join(tempfile.mkdtemp(), "ckpt.json")
    r = run(INV, "2026-12-29", ck, approve=False, sent=sent)
    evals["approval_gate"] = 1.0 if (r["status"] == "awaiting_approval" and sent == []) else 0.0
    spans.append(span("await_approval", "agent", {"status": r["status"], "sent": len(sent)}, t0))
    # resume eval: stop after draft, resume, exactly one send, re-run idempotent
    ck2, sent2 = os.path.join(tempfile.mkdtemp(), "ckpt.json"), []
    run(INV, "2026-12-29", ck2, approve=True, stop_after="draft", sent=sent2)
    r2 = run(INV, "2026-12-29", ck2, approve=True, sent=sent2)
    run(INV, "2026-12-29", ck2, approve=True, sent=sent2)
    evals["resume_idempotent"] = 1.0 if (r2["status"] == "completed" and len(sent2) == 1) else 0.0
    spans.append(span("resume", "agent", {"status": r2["status"], "sends": len(sent2)}, t0))
    # classification eval
    evals["classification"] = 1.0 if classify(INV, "2026-12-29") == "overdue" else 0.0

    out = {"project_name": os.environ.get("FI_PROJECT_NAME", "invoice-follow-up-agent"),
           "spans": spans, "evals": evals,
           "score": sum(evals.values()) / len(evals)}
    os.makedirs("evidence", exist_ok=True)
    json.dump(out, open("evidence/local-trace-eval.json", "w"), indent=1)

    key, secret = os.environ.get("FI_API_KEY"), os.environ.get("FI_SECRET_KEY")
    if key and secret:
        req = urllib.request.Request(
            "https://api.futureagi.com/tracer/v1/traces",
            data=json.dumps(out).encode(),
            headers={"Content-Type": "application/json",
                     "X-Api-Key": key, "X-Secret-Key": secret})
        with urllib.request.urlopen(req, timeout=15) as resp:
            print("Future AGI trace export:", resp.status)
    else:
        print("FI_API_KEY/FI_SECRET_KEY not set: local evidence only, nothing exported")
    print(json.dumps(evals), "score", out["score"])
    assert out["score"] == 1.0, "eval regression"
    print("TRACE/EVAL PASS")

if __name__ == "__main__":
    main()
