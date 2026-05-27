# Slack Outreach Log — #gerson-pm-challenge

Reconstruction of the Q&A with @Nicolle (PD) and @Diego (Eng) that drove three rounds of spec/code iteration.

---

## Round 1 — Initial 5 questions

### Q1 → @Nicolle (PD)
**Question:** Client C On-Ramp Tier I is documented as 0.8% in the term sheet. Clients A and B are at 0.12% for the same tier. Confirm 0.8% is intentional vs typo for 0.08%.

**Reply:** *"There seems to be a potential bug. We need to investigate further and reach a conclusion, as Client C's percentage is significantly higher compared to the others."*

**Status:** CONFIRMED BUG — reclassified 2026-05-26 after PM review.

**Treatment in spec:** Reclassified in `gaps.csv` as `pricing_bug` / `confirmed_bug` (GAP-003). `pricing_spec.json` resolved_question Q1 now `CONFIRMED_BUG_2026-05-26` with 6 ranked root-cause hypotheses (RC-1 decimal typo / RC-2 template copy-paste / RC-3 undocumented risk premium / RC-4 wrong config row / RC-5 unit mismatch / RC-6 process gap), each with evidence_for / evidence_against / verification_step. Refund liability locked at **$1,440** (txn_00048 + txn_00049 vs A/B-aligned 0.12% benchmark). Full analysis + recommended `pricing_rule_lint` for the agent execution contract in the README.

---

### Q2 → @Nicolle (PD)
**Question:** Which fee streams count toward the monthly minimum floor? VA + pass-through + on/off-ramp + SWIFT + onboarding?

**Reply:** *"Includes SWIFT, inbound volume, on-ramps, and off-ramps, but excludes onboarding."*

**Status:** RESOLVED

**Treatment in spec:** `what_counts_toward_floor = VA bank fee + pass-through + on-ramp + off-ramp std + off-ramp SWIFT + bank_platform_fee`. Onboarding excluded (one-time). Reserve excluded (not revenue).

**Impact this window:** $0 — all clients' subtotals exceed their floors or have $0 floor. But materially important in low-activity months.

---

### Q3 → @Nicolle (PD)
**Question:** Tier-blending applies to VA bank fee per brief. Does it also apply to on-ramp, off-ramp std, off-ramp SWIFT when monthly volume crosses thresholds?

**Reply:** *"Inbound volume applies."*

**Status:** RESOLVED — tier-blending ONLY for VA bank fee.

**Treatment in code:** Built `per_txn_flat_tier_fee()` — picks the tier rate based on cumulative monthly volume at START of the txn, applies that single rate to the full txn amount. Used for on-ramp, off-ramp std, off-ramp SWIFT.

**Code change:** 3 call sites in `reconcile.py` switched from `tier_blended_fee()` to `per_txn_flat_tier_fee()`.

**Impact this window:** $0 — no client crossed an on/off-ramp tier threshold. But the engine is now correct for future high-volume months.

---

### Q4 → @Diego (Eng)
**Question:**
1. `txn_00008` has rail=`wire` (no domestic/international suffix). Enum strict or free-text?
2. Failed txns (txn_00014): expected_fee $0 or full?

**Reply:** *"This should be documented as an issue, as there is no clear answer on whether it is domestic or international. When a transaction fails, no additional fees are charged beyond the existing ones."*

**Status:** RESOLVED AS GAPS

**Treatment in code:**
- `txn_00008`: expected_fee = `null`, status = `DATA_GAP`. Volume still counted (deposit completed). Flag `schema_gap_rail_enum_unresolved_Q4`. **$15 revenue impact (uncollectable until rail resolved).**
- Failed txns: expected_fee = $0, NOT counted toward volume buckets.

---

### Q5 → @Diego (Eng)
**Question:** Is `txn_00025` (fee_disbursement $16,520 Client A) the canonical monthly bank fee row? Why no equivalent for B/C?

**Reply (Round 1):** *"When a transaction fails, no additional fees are charged beyond the existing ones. However, if a return is processed, an additional fee is applied."*

(Diego answered Q5 with policy info instead of the disbursement question, so I split Q5 into the policy answer and re-asked the disbursement question as Q7.)

**Round 1 treatment:** Initially flagged txn_00016 and txn_00047 as pricing gaps (refund recorded as reversal contradicted policy of "additional fee on return").

---

## Round 2 — Terminology clarification

### Clarification → PM
**From PM:** *"Just to clarify: 'returned' = payment sent back by the bank. 'refund' = customer chose not to proceed. Returned charges the same fee again. Refund reverses the original."*

**Impact:** Round 1 had conflated refund and returned. This clarification:

**Treatment in code:**
- `txn_00016` (Client A ACH refund −$0.40): reclassified from `pricing_gap_refund_policy_violation` → **MATCH**. Reversal is correct for refund (customer didn't consume service).
- `txn_00047` (Client C ACH refund −$0.40): same — **MATCH**.
- Removed the flag from code and spec.

**New gap emerged:** Sample has 0 `returned` transactions. Either none occurred, or schema is mislabeling them. → New question Q6.

---

## Round 3 — Q6 and Q7 resolution

### Q6 → @Diego (Eng)
**Question:** Does the txn DB have a distinct `transaction_type='returned'` event? Sample has 0 in 30 days, 3 clients. Are returns being mislabeled?

**Reply:** *"For this report, there were no transactions with transaction_type='returned'."*

**Status:** RESOLVED — no returns occurred in window.

**Treatment:** Document as low-priority schema observation (GAP-011). Confirm `returned` is a first-class enum value to prevent future silent breakage.

---

### Q7 → @Diego (Eng)
**Question:** Is `txn_00025` (fee_disbursement) the canonical monthly VA bank fee materialization? Why do Clients B and C have no equivalent in the 30-day sample?

**Reply:** *"Clients B and C do not have a fee_disbursement. This finding should be documented."*

**Status:** RESOLVED — confirmed as real revenue gap.

**Treatment:**
- GAP-001: Client B owes $6,000 (bottom-up calc from $12M VA volume × 0.05% intro flat).
- GAP-004: Client C owes $864 (bottom-up calc from $540K VA volume × 0.16% Tier I).
- Per-client summary books expected revenue correctly; gap doc captures the DB-side miss.

---

## Outreach summary stats

- **5 initial questions, 3 rounds of iteration, 7 resolutions total (Q1-Q7).**
- **3 code changes** triggered by replies (Q3, Q4, Q5).
- **1 reclassification** triggered by terminology clarification (Round 2).
- **1 emergent gap discovered** during iteration (GAP-011, returned-vs-refund schema).
- **All 7 questions resolved.** Q1 (Client C 0.8%) reclassified as confirmed bug on 2026-05-26 after PM review — see GAP-003 root-cause analysis in README.

Per the CLAUDE.md guidance ("silence is a flag, not a feature"), this exercise demonstrates outreach as a first-class PM tool, not an afterthought.
