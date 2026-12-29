import json, os, tempfile
from agent_core import run, fingerprint
from csv_import import parse_csv
INV={"invoice_id":"INV-1","client_name":"Acme","amount":100,"currency":"INR","due_date":"2026-12-01"}
# Excel BOM CSV parses
rows,errs=parse_csv("\ufeffinvoice_id,client_name,amount,currency,due_date,paid\nINV-1,Acme,100,INR,2026-12-01,false\n","2026-12-29")
assert len(rows)==1 and not errs, (rows,errs)
# corrupt checkpoint: all steps done, no kind -> completes, no crash
p=os.path.join(tempfile.mkdtemp(),"c.json")
json.dump({fingerprint(INV):{"done":["validate","classify","draft","await_approval","send","log"]}},open(p,"w"))
r=run(INV,"2026-12-29",p,approve=True); assert r["status"]=="completed" and r["kind"]=="overdue", r
# checkpoint in missing directory is created
p2=os.path.join(tempfile.mkdtemp(),"sub","deep","c.json")
r=run(INV,"2026-12-29",p2,approve=False); assert r["status"]=="awaiting_approval" and os.path.exists(p2), r
print("ALL CRITIC2 TESTS PASS")
