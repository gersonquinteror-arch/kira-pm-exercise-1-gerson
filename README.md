# Kira PM Exercise 1 — Fee Reconciliation & Gap Hunt

**Author:** Gerson Quintero
**Window:** 2026-04-26 → 2026-05-26 (30 days, 50 transactions, 3 clients)
**Submission date:** 2026-05-26

---

## 📊 Google Sheet (public, read-access)

**https://docs.google.com/spreadsheets/d/1JEqgNnEIALUMpzShiZQT-9pYqrldaHss9nLpL9NTdq4/edit**

Tabs:
- `Per-Txn Reconciliation` — every txn, expected fee, recorded fee, delta, status, gap flags
- `Per-Client Summary` — 30-day revenue rollup per client with line items + tier math
- `Gaps` — 12 gaps ranked by revenue impact USD, with recommended fix and owner

---

## 💰 Headline revenue (30-day window)

| Client | Kira Revenue (expected) | Booked in DB | Delta | Notes |
|---|---:|---:|---:|---|
| **Client A** | **$33,214.10** | $33,779.10 | **−$565** | Bank fee was charged flat 0.08% instead of tier-blended → client overcharged |
| **Client B** | **$8,077.50** | $2,077.50 | **+$6,000** | VA bank fee earned but not materialized as `fee_disbursement` row in DB |
| **Client C** | **$3,536.35** | $2,672.35 | **+$864** | Same disbursement gap + onboarding $995 not booked |
| **Total Kira revenue** | **$44,827.95** | $38,528.95 | **+$6,299 net silent revenue leak** | |
| (Reserve held, NOT revenue) | $9,995 (Client B) | | | Excluded per CLAUDE.md rule |

---

## 🔝 Top 5 gaps (by revenue impact)

| # | Gap | Category | $ Impact | Direction |
|---|---|---|---:|---|
| 1 | Client B VA bank fee never materialized in DB | schema/data | **$6,000** | revenue leak |
| 2 | Client C on-ramp Tier I priced at 0.8% (likely typo for 0.08%) | pricing — pending @Nicolle | **$1,440** | potential refund liability |
| 3 | Client C VA bank+platform fee never materialized in DB | schema/data | **$864** | revenue leak |
| 4 | Client A `txn_00025`: bank fee billed flat 0.08% instead of tier-blended | pricing | **$565** | client overcharged |
| 5 | `txn_00010` wire_international to BR priced as wire_domestic | pricing | **$15** | revenue leak |

Full list (12 ranked items): see [evidence/work/gaps.csv](evidence/work/gaps.csv) or the `Gaps` tab of the Sheet.

---

## 🧮 The math, shown

### Client A — bank fee tier-blending (GAP-002)

Final VA inbound volume in window: **$20,650,000** (16 completed inbound deposits + 1 refund − 1 failed wire_intl excluded).

**Tier-blended expected (correct):**
```
Tier I:  $15,000,000 × 0.08% = $12,000.00
Tier II: $ 5,650,000 × 0.07% = $ 3,955.00
                              ─────────────
                              $15,955.00  ← expected
```
**Recorded in `txn_00025`:** $16,520.00 = $20,650,000 × 0.08% flat
**Delta:** Kira overcharged Client A by **$565**.

### Client B — intro Tier II flat (no blending during intro window)

Client B is Month 2 of a 3-month introductory Tier II window (2026-04-10 → 2026-07-10). All tiered % products price at Tier II flat rate, no blending:
```
VA bank fee:  $12,000,000 × 0.05% = $6,000  ← expected (NOT booked in DB)
On-ramp:      $ 3,000,000 × 0.05% = $1,500  (matches recorded)
Off-ramp std: $ 1,000,000 × 0.05% = $  500  (matches recorded)
Reserve $9,995 held — NOT revenue.
```

### Client C — Month 1, $0 floor, onboarding billable

```
VA bank+platform (combined): $540,000 × 0.16% Tier I = $864  ← expected (NOT booked in DB)
On-ramp (PENDING Q1):        $200,000 × 0.8% as written = $1,600
                             (would be $160 at 0.08% if typo confirmed → $1,440 refund liability)
Onboarding & Setup:          $995 billable (within 30-day onboarding window)
```

---

## 🤖 Built with Claude Code (CLI)

Per the exercise requirement, AI did the substantive work — parsing term sheets into structured config, computing tier-blended math, classifying every txn, and surfacing silent breakage. Full prompts and session transcripts are in [`evidence/ai/`](evidence/ai/).

**How I worked with the model (PM-first, not engineer-only):**
1. Designed the **pricing spec as the agent's source-of-truth** ([evidence/work/pricing_spec.json](evidence/work/pricing_spec.json)) — including an explicit `open_questions_blocking_full_reconciliation` block, an `agent_execution_contract`, and `human_in_the_loop_escalation` conditions. That spec is what a vertical reconciliation agent reads at runtime.
2. Iterated the spec **three times** as @Nicolle / @Diego replied — each Q resolution updated the spec, re-ran the engine, surfaced new gaps. The terminology clarification on `refund` vs `returned` reclassified two txns from gap → match and exposed a new schema gap (GAP-011).
3. Treated the hand-reconciliation as **a spec for production**, not a one-off: `reconcile.py` mirrors the decision graph the agent will run. `per_txn_flat_tier_fee()` vs `tier_blended_fee()` are separate primitives so the agent picks the right one per product line.

---

## ❓ Outreach to @Nicolle (PD) and @Diego (Eng)

Posted in `#gerson-pm-challenge`. Full Q&A reconstruction in [evidence/ai/outreach_log.md](evidence/ai/outreach_log.md).

| Q | Owner | Resolution | Impact |
|---|---|---|---|
| Q1 — Client C on-ramp 0.8% real or typo? | @Nicolle | PENDING — likely bug, investigating | $1,440 refund liability if typo |
| Q2 — What counts toward monthly minimum? | @Nicolle | VA + pass-through + ramps + SWIFT + bank_platform; **excl. onboarding** | $0 today, critical for low-activity months |
| Q3 — Tier-blending scope? | @Nicolle | **Inbound volume only** (VA bank fee). Ramps are per-txn flat at start-of-txn tier | $0 in sample, fixes spec for high-volume months |
| Q4 — rail=`wire` + failed txn fee policy | @Diego | Document as issue (don't auto-resolve). Failed = no extra fee | txn_00008 → DATA_GAP, txn_00014 → match |
| Q5 — Failed vs returned vs refund | @Diego + clarification | Refund = customer didn't proceed (reverse fee). Returned = bank sent back (charge same fee again) | Reclassified refund rows → MATCH; exposed schema gap GAP-011 |
| Q6 — Returned txn schema | @Diego | None in window; document for future | $0 today, schema observation |
| Q7 — Why Clients B/C have no fee_disbursement? | @Diego | Confirmed — gap to document | **$6,864 silent revenue leak** |

---

## 📁 Repo structure

```
.
├── README.md                              ← this file
├── evidence/
│   ├── ai/                                ← prompts + Claude Code transcripts (mandatory)
│   │   ├── session_transcript.md          ← full PM-Claude collaboration
│   │   ├── outreach_log.md                ← Slack Q&A with @Nicolle / @Diego
│   │   └── prompts_index.md               ← key prompts that drove each artifact
│   └── work/                              ← scripts, intermediate CSVs
│       ├── pricing_spec.json              ← structured term sheet (agent input)
│       ├── reconcile.py                   ← per-txn reconciliation engine
│       ├── per_txn_reconciliation.csv     ← Sheet Tab 1
│       ├── per_client_summary.csv         ← Sheet Tab 2
│       └── gaps.csv                       ← Sheet Tab 3
└── inputs/                                ← original term sheets + CSV (read-only)
    ├── Exercise 1 — Brief.md
    ├── Client A — Term Sheet (Exhibit C).md
    ├── Client B — Term Sheet (Exhibit C).md
    ├── Client C — Term Sheet (Exhibit C).md
    └── Transactions — 30-Day Sample.csv
```

---

## 🎯 What this exercise teaches the production agent

This hand-reconciliation **is the spec**. The vertical agent built next quarter will lift, verbatim:
- The decision graph in [`pricing_spec.json`](evidence/work/pricing_spec.json) → `agent_execution_contract`
- The escalation conditions → `human_in_the_loop_escalation`
- The gap taxonomy (schema / data quality / pricing / ambiguity) → 4 dashboards on day 1
- The flat-vs-blended distinction (Q3 resolution) → core billing logic

**Reaching 99% automated reconciliation accuracy** depends on closing GAPs 1, 3, 4, 6, 7 first (the silent ones), then 2 and 5 (the explicit ones). The ambiguity gaps (10, 11, 12) prevent regression as new term sheets are signed.
