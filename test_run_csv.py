from run_csv import main
c, sent, errs = main(["sample_invoices.csv", "2026-12-29"])
assert len(errs) == 1 and "line 6" in errs[0], errs
assert sent == [] and c["awaiting_approval"] == 3 and c["paid_no_action"] == 1, (c, sent)
c, sent, errs = main(["sample_invoices.csv", "2026-12-29", "--approve"])
assert len(sent) == 3 and c["completed"] == 3, (c, sent)
assert all(s["body"].startswith("Hi ") for s in sent)
print("ALL CSV DEMO TESTS PASS")
