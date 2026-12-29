"""Run the agent over a CSV of invoices. Default: drafts only, nothing sent.
Usage: python3 run_csv.py [csv] [today YYYY-MM-DD] [--approve]
--approve simulates the human approving every draft (demo only)."""
import os, sys, tempfile
from collections import Counter
from agent_core import run
from csv_import import parse_csv

def main(argv):
    approve = "--approve" in argv
    args = [a for a in argv if a != "--approve"]
    path = args[0] if args else "sample_invoices.csv"
    today = args[1] if len(args) > 1 else "2026-12-29"
    rows, errors = parse_csv(open(path, encoding="utf-8-sig").read(), today)
    for e in errors: print("REJECTED", e)
    ckpt = os.path.join(tempfile.mkdtemp(), "csv-checkpoint.json")
    sent, counts = [], Counter()
    for inv in rows:
        r = run(inv, today, ckpt, approve=approve, sent=sent)
        counts[r["status"]] += 1
        print(inv["invoice_id"], r["status"], r.get("kind", ""))
        if r.get("draft"): print("  draft:", r["draft"])
    print("summary:", dict(counts), f"sent={len(sent)} rejected={len(errors)}")
    return counts, sent, errors

if __name__ == "__main__":
    main(sys.argv[1:])
