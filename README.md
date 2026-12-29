# Invoice Follow-Up Agent — Future AGI Hacks, Track 1

Agent that chases unpaid invoices end to end: validates records, classifies
paid / overdue / due-today / upcoming, drafts grounded reminder messages,
waits for human approval before any send, sends idempotently, and logs
every step. Atomic checkpoint after each step, so if it is stopped halfway
on a new task it resumes and finishes without duplicate sends.

## Run
```sh
python3 agent_core.py        # demo run on seeded invoices
python3 run_csv.py           # CSV demo on sample_invoices.csv, drafts only, sent=0
python3 test_agent_core.py   # ALL TESTS PASS expected
python3 test_hardening.py    # ALL HARDENING TESTS PASS expected
python3 test_run_csv.py      # CSV demo tests
python3 test_critic2.py      # BOM CSV / checkpoint recovery tests
python3 test_critic3.py      # stale-kind resume / corrupt-record repair tests
python3 test_critic4.py      # duplicate-send / paid-rerun / resume-validation tests
python3 test_critic5.py      # Indian lakh grouping / sub-paise / stop-at-every-step tests
```
Pure Python 3 stdlib, no API keys, no network.

## Anti-hallucination
Drafts state only fields present in the invoice record; missing fields block
drafting instead of being invented. Amounts, dates and names are copied
verbatim from the record. Paid invoices get no action; incomplete records
are reported, never guessed.

## Disclosure
Built for Future AGI Hacks (Track 1, Problem 01) starting 29 Dec 2026 with
AI assistance (Nadia, Pavithran's Muse agent); entrant Pavithran R A,
Chennai, India. No pre-15-Dec code reused; invoice-ladder concept only.
Omega kit @future-agi/omega 1.16.0 installed 29 Dec 2026 after entrant's
explicit approval (tarball had tripped an execution-risk check).

## Demo script (≤3 min, faceless)
0:00 problem + seeded invoices; 0:30 run agent, classification output;
1:00 approval gate — reject one, approve one; 1:40 kill mid-run, resume,
show no duplicate send; 2:20 test suite PASS + checkpoint file; 2:45 close.

## Omega tracing/evals (installed 29 Dec 2026)
```sh
npm install            # @future-agi/omega 1.16.0, exact
npx omega validate --spec omega.agent.json --json   # ok:true
npx omega eval --spec omega.agent.json --suite omega.eval.json --trace-out evidence/omega-trace.json --json
python3 trace_eval.py  # local spans + grounding/approval/resume evals
```
Evidence: `evidence/omega-eval.json` (8/8 smoke cases passed, echo provider,
score 1 — scaffold proof, not model quality), `evidence/omega-trace.json`,
`evidence/local-trace-eval.json` (grounding/approval_gate/resume_idempotent/
classification all 1.0). Future AGI Observe export activates automatically
when `FI_API_KEY` + `FI_SECRET_KEY` are set in the environment (keys from
Future AGI Build > Keys; never committed). Without keys, nothing is exported.
Screenshot plan for submission: Omega eval output, local-trace-eval scores,
approval-gate + resume demo frames.

## Hardening merged 29 Dec 2026
Strict validation (amount > 0 numeric, ISO dates, 3-letter currency,
`paid` must be boolean not text), corrupt-checkpoint recovery (preserved
as `.corrupt`, run recovers clean), and `csv_import.py` strict CSV import
(header check, duplicate `invoice_id` rejected with line numbers, bad rows
reported with line numbers, never guessed). Demo entry point added so
`python3 agent_core.py` shows classification + approval gate holding
(nothing sent without approval).

Critic pass 29 Dec 15:54 IST: non-finite amounts (nan/inf), non-letter
currency, blank names, compact/impossible dates now block drafting;
semantically corrupt checkpoint records recover clean. Tests extended.

CSV demo 29 Dec 16:09 IST: `python3 run_csv.py` runs sample_invoices.csv (overdue/due-today/upcoming/paid + 1 rejected bad row), drafts only, sent=0; `--approve` simulates human approval. test_run_csv.py PASS.

Critic pass 2, 29 Dec 16:24 IST: Excel BOM CSVs parse (utf-8-sig), checkpoint save creates missing dirs + fsync before atomic replace, corrupt all-done checkpoint without kind completes instead of crashing. test_critic2.py PASS.

Critic pass 3, 29 Dec 2026: stale-kind resume invalidates classify/draft/approval when an invoice's kind changes before send (no stale "upcoming" draft after it turns overdue); corrupt checkpoint draft/send records are repaired and redone instead of crashing; CSV rows with extra fields beyond the header are rejected with a line error. test_critic3.py PASS.

Critic pass 4, 29 Dec 2026: same invoice in a different representation (12500 vs "12,500.00", inr vs INR) maps to one checkpoint record, and an invoice_id already sent under another record never sends twice; paid-invoice rerun returns paid_no_action instead of crashing; validation runs on every resume (malformed today blocks, never sends); corrupt approval/kind records are repaired; strict amount format (no 1_000/1e5), control characters in text fields rejected; CSV duplicate headers and short rows rejected clearly. test_critic4.py PASS.

Critic pass 5, 29 Dec 2026: Indian lakh grouping (12,34,567) accepted alongside Western grouping, malformed grouping and non-ASCII digits rejected; sub-paise amounts (0.001, 10.999) blocked instead of drafting a rounded/0.00 figure; stop-after-every-step then resume verified to complete with exactly one send. test_critic5.py PASS.
