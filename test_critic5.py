import os, tempfile
from agent_core import run, validate, draft
INV={"invoice_id":"INV-1","client_name":"Acme","amount":12500,"currency":"INR","due_date":"2026-12-20"}
def ck(): return os.path.join(tempfile.mkdtemp(),"c.json")
# Indian lakh grouping accepted and drafted correctly; western still works
assert validate({**INV,"amount":"12,34,567"},"2026-12-29")==[]
assert "INR 1234567.00" in draft({**INV,"amount":"12,34,567"},"overdue")
assert validate({**INV,"amount":"1,25,000.50"},"2026-12-29")==[]
assert validate({**INV,"amount":"12,500"},"2026-12-29")==[]
# malformed grouping / non-ASCII digits rejected, never guessed
for bad in ("12,34,56","1,2,3","१२५००","12,,500",",500","500,"):
    assert validate({**INV,"amount":bad},"2026-12-29"), bad
# sub-paise amounts blocked instead of drafting 0.00 / a rounded figure
for bad in (0.001, 10.999, "0.001"):
    assert validate({**INV,"amount":bad},"2026-12-29"), bad
assert validate({**INV,"amount":12500.10},"2026-12-29")==[]
# stop after every step, resume: exactly one send (judge stop-halfway criterion)
for step in ("validate","classify","draft","await_approval","send","log"):
    p,sent=ck(),[]
    run(INV,"2026-12-29",p,approve=True,stop_after=step,sent=sent)
    r=run(INV,"2026-12-29",p,approve=True,sent=sent)
    assert r["status"]=="completed" and len(sent)==1,(step,r,sent)
print("test_critic5 PASS")
