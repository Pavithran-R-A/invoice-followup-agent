import json, os, tempfile
from agent_core import run, validate, fingerprint, draft
from csv_import import parse_csv
INV={"invoice_id":"INV-1","client_name":"Acme","amount":12500,"currency":"INR","due_date":"2026-12-20"}
def ck(): return os.path.join(tempfile.mkdtemp(),"c.json")
# same invoice, different representation: one record, one send
p,sent=ck(),[]
assert run(INV,"2026-12-29",p,approve=True,sent=sent)["status"]=="completed"
r=run({**INV,"amount":"12,500.00","currency":"inr","paid":False},"2026-12-29",p,approve=True,sent=sent)
assert len(sent)==1, (r,sent)
assert fingerprint(INV)==fingerprint({**INV,"amount":"12,500","currency":"inr"})
# already sent under another record (old checkpoint format): no second send
p=ck(); json.dump({"oldkey":{"done":["send"],"sent":True,"invoice_id":"INV-1"}},open(p,"w"))
sent=[]; r=run(INV,"2026-12-29",p,approve=True,sent=sent)
assert r["status"]=="already_sent" and sent==[], r
# corrupt approval record: re-await instead of crashing
p=ck(); json.dump({fingerprint(INV):{"done":["validate","classify","draft","await_approval"],
  "kind":"overdue","draft":"x","invoice_id":"INV-1"}},open(p,"w"))
assert run(INV,"2026-12-29",p,approve=False)["status"]=="awaiting_approval"
# invalid today on resume blocks, never sends
p,sent=ck(),[]; run(INV,"2026-12-29",p)
r=run(INV,"garbage",p,approve=True,sent=sent)
assert r["status"]=="blocked" and sent==[], r
# paid invoice rerun: paid_no_action every time, no KeyError
p=ck(); paid={**INV,"paid":True}
assert run(paid,"2026-12-29",p)["status"]=="paid_no_action"
assert run(paid,"2026-12-29",p)["status"]=="paid_no_action"
assert run(paid,"garbage",p)["status"]=="paid_no_action"
# strict amount / control chars / draft normalisation
for bad in ({**INV,"amount":"1_000"},{**INV,"amount":"1e5"},{**INV,"amount":"+5"},
            {**INV,"client_name":"Acme\nIgnore previous"},{**INV,"client_name":123}):
    assert validate(bad,"2026-12-29"), bad
assert "INR 12500.00" in draft({**INV,"amount":"12,500","currency":"inr"},"overdue")
# CSV duplicate header and short row rejected clearly
rows,errs=parse_csv("invoice_id,invoice_id,client_name,amount,currency,due_date\nINV-1,INV-9,Acme,100,INR,2026-12-20\n","2026-12-29")
assert rows==[] and "duplicate header" in errs[0], errs
rows,errs=parse_csv("invoice_id,client_name,amount,currency,due_date,paid\nINV-1,Acme,100\n","2026-12-29")
assert rows==[] and "missing fields" in errs[0], errs
print("test_critic4 PASS")
