import os, tempfile
from agent_core import run, validate
from csv_import import parse_csv
T="2026-12-29"
base=dict(invoice_id="INV-1",client_name="Acme",amount="1,250.50",currency="INR",due_date="2026-12-20",paid=False)
assert validate(base,T)==[]
assert validate({**base,"amount":0},T)  # zero amount blocked (was falsy-missing before)
assert validate({**base,"due_date":"20/12/2026"},T)  # non-ISO blocked, not string-compared
assert validate({**base,"paid":"false"},T)  # text 'false' must not read as paid
assert validate({**base,"currency":"rupees"},T)
rows,errs=parse_csv("invoice_id,client_name,amount,currency,due_date,paid\nINV-1,Acme,100,INR,2026-12-20,no\nINV-1,Dup,5,INR,2026-12-20,no\nINV-2,Bad,xx,INR,2026-12-20,maybe\nINV-3,Paid Co,9,USD,2027-01-01,yes\n",T)
assert [r["invoice_id"] for r in rows]==["INV-1","INV-3"], (rows,errs)
assert len(errs)==2, errs
rows,errs=parse_csv("a,b\n1,2\n",T); assert rows==[] and errs
# corrupt checkpoint: preserved aside, run still completes to approval gate
d=tempfile.mkdtemp(); ck=os.path.join(d,"ck.json"); open(ck,"w").write("{broken")
r=run(base,T,ck,approve=False); assert r["status"]=="awaiting_approval", r
assert os.path.exists(ck+".corrupt")
sent=[]; r=run(base,T,ck,approve=True,sent=sent); assert r["status"]=="completed" and len(sent)==1
r=run(base,T,ck,approve=True,sent=sent); assert len(sent)==1  # idempotent re-run
print("ALL HARDENING TESTS PASS")
