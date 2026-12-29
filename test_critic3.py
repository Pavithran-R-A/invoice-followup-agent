import json, os, tempfile
from agent_core import run
from csv_import import parse_csv
inv={"invoice_id":"INV-1","client_name":"A","amount":100,"currency":"INR","due_date":"2026-12-30"}
d=tempfile.mkdtemp(); ck=os.path.join(d,"c.json")
r1=run(inv,"2026-12-29",ck); assert "advance note" in r1["draft"], r1
r2=run(inv,"2027-01-05",ck); assert "overdue" in r2["draft"], r2  # stale kind redone
state=json.load(open(ck)); k=list(state)[0]; state[k].pop("draft"); json.dump(state,open(ck,"w"))
r3=run(inv,"2027-01-05",ck); assert r3["status"]=="awaiting_approval" and r3["draft"], r3  # no KeyError
rows,errs=parse_csv("invoice_id,client_name,amount,currency,due_date,paid\nINV-2,B,50,INR,2026-12-30,false,EXTRA\n","2026-12-29")
assert rows==[] and "extra fields" in errs[0], (rows,errs)
print("test_critic3 PASS")
