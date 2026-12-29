# Invoice Follow-Up Agent — Future AGI Hacks, Track 1

Agent that chases unpaid invoices end to end: validates records, classifies
paid / overdue / due-today / upcoming, drafts grounded reminder messages,
waits for human approval before any send, sends idempotently, and logs
every step. Atomic checkpoint after each step, so if it is stopped halfway
on a new task it resumes and finishes without duplicate sends.

## Run
```sh
python3 agent_core.py        # demo run on seeded invoices
python3 test_agent_core.py   # ALL TESTS PASS expected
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
Omega tracing/eval integration pending kit install approval re-confirmation
(package flagged by an execution-risk check 29 Dec; not installed/run).

## Demo script (≤3 min, faceless)
0:00 problem + seeded invoices; 0:30 run agent, classification output;
1:00 approval gate — reject one, approve one; 1:40 kill mid-run, resume,
show no duplicate send; 2:20 test suite PASS + checkpoint file; 2:45 close.

## Trace/eval screenshot plan
After Omega/Future AGI integration: trace view of one full run, eval scores
for grounding (no invented fields) and resume correctness, approval-gate log.
