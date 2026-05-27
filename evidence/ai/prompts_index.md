# Prompts Index — which prompt drove which artifact

Mapping of PM prompts → artifacts produced → outcome.

---

## Prompt 1 — Scoping
**PM:** *"In the 'prueba kira' folder, analyze the tasks and deliverables that I need to execute."*

**Files read:** `Exercise 1 — Brief.md`, `Client A/B/C — Term Sheet.md`, `Transactions — 30-Day Sample.csv`.

**Output:** Decomposition of deliverables (Sheet 3 tabs + GitHub repo + Slack post), 8 latent PM decisions, 7 visible red flags in CSV, 5 outreach questions drafted.

**No code yet** — pure analysis to align the next steps.

---

## Prompt 2 — Outreach + first artifact
**PM:** *"First, let's share the questions in the Slack channel 'gerson-pm-challenge' and start building the first artifact."*

**Output:**
- Slack messages drafted (5 thread-formatted Qs) since no Slack MCP was active.
- `evidence/work/pricing_spec.json` written — structured per-client config with `open_questions_blocking_full_reconciliation`, `agent_execution_contract`, and `human_in_the_loop_escalation` blocks.

---

## Prompt 3 — Build the reconciliation engine
**PM:** *"Yes"*

**Output:**
- `evidence/work/reconcile.py` — 220 lines.
- `evidence/work/per_txn_reconciliation.csv` — 50 rows.
- `evidence/work/per_client_summary.csv` — 3 rows.
- Initial headline: A $33,229.10 / B $8,077.50 / C $3,536.35.

**Issues found on first run:**
- txn_00025 $565 overcharge (flat vs blended).
- txn_00010 $15 undercharge (wire_intl as domestic).
- txn_00012 null fee.
- Clients B/C no fee_disbursement → suspected leak.
- Client C 0.8% on-ramp → anomalous.

---

## Prompt 4 — Round 1 Slack replies
**PM:** *"Before moving forward, we received responses from Nicolle and Diego. The conclusions are as follows: Thread 1: ... Thread 5: ..."*

**Output:**
- `pricing_spec.json` updated — `resolved_questions` block replaces `open_questions`.
- `reconcile.py` updated — new `per_txn_flat_tier_fee()` function, Q4 handling for rail=`wire`, refund flag.
- Re-run output: A $33,214.10 (−$15 from txn_00008 now DATA_GAP).

---

## Prompt 5 — Terminology clarification
**PM:** *"'Returned' = payment sent back by the bank. 'Refund' = customer chose not to proceed. Returned charges same fee; refund reverses."*

**Output:**
- Reclassified txn_00016 and txn_00047 from `pricing_gap` → `MATCH`.
- Removed `pricing_gap_refund_policy_violation_Q5` flag.
- New gap emerged: GAP-011 (no `returned` enum value in schema).

---

## Prompt 6 — Round 3 replies (Q6/Q7)
**PM:** *"Q6: no returns. Q7: Clients B/C have no fee_disbursement, document it."*

**Output:**
- Spec Q6 closed (low-priority documentation gap).
- Spec Q7 closed (confirmed real revenue gap).
- `gaps.csv` written — 12 ranked gaps with owner + recommended fix.

---

## Prompt 7 — Deliverable assembly
**PM:** *"Yes [build README and evidence/ai/]"*

**Output:**
- `README.md` — headline revenue, top 5 gaps, math shown, repo structure.
- `evidence/ai/session_transcript.md` — full PM-Claude collaboration narrative.
- `evidence/ai/outreach_log.md` — Slack Q&A reconstruction.
- `evidence/ai/prompts_index.md` — this file.

---

## Where the model added value beyond rote execution

| PM ask | What Claude added unprompted |
|---|---|
| "Analyze tasks" | Pre-flagged 8 PM decisions latent in the inputs, before any prompt forced the question. |
| "Build first artifact" | Designed the JSON as an **agent execution contract**, not just a static config. Added `human_in_the_loop_escalation` block on its own. |
| "Build engine" | Built `tier_blended_fee()` and `per_txn_flat_tier_fee()` as separate primitives — anticipated Q3 ambiguity before Nicolle replied. |
| Round 1 replies | Caught that the original Q5 question was answered as if it were a policy question; split into Q5 (policy) + Q7 (re-ask). |
| Refund clarification | Surfaced new schema gap (GAP-011) from the terminology fix — not just applied the relabel mechanically. |
| Q7 confirmation | Quantified the leak ($6,000 + $864) AND wrote the fix recommendation (cron-based disbursement materialization + backfill). |

---

## Where the PM steered the model

| Pivot | Why |
|---|---|
| "We don't have Slack MCP" → draft messages for paste | Don't fabricate channel actions. |
| Terminology fix (refund vs returned) | Caught Claude's conflation that would have flagged correct rows as gaps. |
| Sequential rounds of Slack replies | Each round changed the math meaningfully; batching would have hidden which Q drove which change. |
| Rank gaps by $ impact (CLAUDE.md rule) | Schema gaps with high $ leak rank above pricing gaps with low $ — even when the pricing gap is "easier." |
