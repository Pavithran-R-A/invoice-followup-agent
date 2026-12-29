"""CSV import for invoice follow-up agent: strict, no invented fields.
Expected header: invoice_id,client_name,amount,currency,due_date,paid
paid accepts true/false/yes/no/1/0 (case-insensitive); anything else is an error row."""
import csv, io
from agent_core import validate

TRUE = {"true","yes","1"}; FALSE = {"false","no","0",""}

def parse_csv(text, today):
    rows, errors, seen = [], [], {}
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    need = {"invoice_id","client_name","amount","currency","due_date"}
    if not reader.fieldnames or not need.issubset({h.strip() for h in reader.fieldnames}):
        return [], [f"header must include {sorted(need)}, got {reader.fieldnames}"]
    stripped = [h.strip() for h in reader.fieldnames if h and h.strip()]
    if len(stripped) != len(set(stripped)):
        return [], [f"duplicate header names {reader.fieldnames}: refusing to guess which column wins"]
    for n, raw in enumerate(reader, start=2):
        if raw.get(None):  # more fields than header: malformed row, never guess
            errors.append(f"line {n}: extra fields {raw[None]!r} beyond header"); continue
        if any(v is None for v in raw.values()):
            errors.append(f"line {n}: missing fields (row shorter than header)"); continue
        inv = {k.strip(): (v.strip() if isinstance(v,str) else v) for k,v in raw.items() if k}
        p = str(inv.get("paid","")).lower()
        if p in TRUE: inv["paid"] = True
        elif p in FALSE: inv["paid"] = False
        else: errors.append(f"line {n}: paid value {p!r} not recognised"); continue
        problems = validate(inv, today)
        if problems: errors.append(f"line {n}: {'; '.join(problems)}"); continue
        if inv["invoice_id"] in seen:
            errors.append(f"line {n}: duplicate invoice_id {inv['invoice_id']} (first line {seen[inv['invoice_id']]})"); continue
        seen[inv["invoice_id"]] = n; rows.append(inv)
    return rows, errors
