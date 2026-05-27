# PM Exercise 1 of 3 — Fee Reconciliation & Gap Hunt

**Time-box:** 2 days. **Window:** Mon 9am CST → Tue 11:59pm CST. **Format:** Public Google Sheet + GitHub repo link.

## Why this exercise
Automated fee reconciliation is being built right now and is a top-priority project for the company. Today, nobody at Kira can tell you with confidence how much revenue each client generated last month — not at a transaction level, not even at a total level — because the transaction DB and the commercial term sheets were designed by different people in different years. Every pricing change, tier negotiation, and COGS conversation downstream depends on closing that gap.

**Step into the role.** Treat this as your first week as the PM leading the reconciliation project. The hand-reconciliation you do here is the spec for what gets automated. Build it like the engineer reading it next quarter will lift your logic, your edge cases, and your gap list directly into production.

## Required: build with AI (especially Claude Code)
**Mandatory.** Use [Claude Code](https://claude.com/claude-code) (CLI), Claude.ai, or both — but AI must do real work: parsing term sheets, generating reconciliation formulas, spotting outliers, drafting your gap list. Save your prompts and Claude Code session transcripts to `evidence/ai/` in the repo. We grade *how* you use AI, not whether — copy-paste is obvious; iterating with the model is the signal.

## Scope
You are reconciling three product lines from the term sheets:
1. **Virtual USD accounts** — bank account fees on monthly volume + pass-through fees per inbound rail (FedNow / ACH same-day / ACH standard / Wire domestic / Wire international). All USD-to-USD, no fiat conversion.
2. **On-ramps** — USD → USDT/C, charged as % of monthly on-ramp volume by tier.
3. **Off-ramps** — USDT/C → USD, charged as % of monthly off-ramp volume by tier. SWIFT variant has its own pricing.

Plus the account-level economics: **monthly minimum, onboarding & setup, bank platform fee, reserve.**

Kira does not do fiat-to-fiat (e.g., USD → MXN). Anything implying that is a data issue worth flagging.

## What you get
1. **Transaction sample DB** — `Transactions — 30-Day Sample.csv`, 50 rows across 3 clients over the last 30 days, mirroring the shape of Kira's real DB (with its real gaps).
2. **3 term sheets (anonymized as Client A / B / C):**
   - **Client A** — Effective Date **2025-03-15** (Month 14, **past full ramp-up**; monthly min $13,995)
   - **Client B** — Effective Date **2026-04-10** (Month 2, **inside 3-month intro Tier II window**; monthly min $4,995; Reserve $9,995)
   - **Client C** — Effective Date **2026-05-05** (Month 1; monthly min $0; combined bank+platform pricing)
3. **Master Fees Calculator** (reference, read-only): [Google Sheet](https://docs.google.com/spreadsheets/d/1CZCBXFk4q9HG4PWRVYZAPcAmfECH9IEz/edit?gid=1362962716#gid=1362962716). Use it to translate term sheet pricing → expected fee per transaction.
4. **Freedom to ask.** @Nicolle (PD) and @Diego (Eng) are in your Slack channel. The term sheets and DB will leave you with real questions — silence is a flag, not a feature.

## What to do
1. **Reconcile every transaction.** For each row, compute the *expected* fee from the term sheet (pass-through per rail for VA inbounds; % of amount per tier for on-ramps and off-ramps) and compare to the *recorded* fee. Flag every delta.
2. **Roll up per client, for the 30-day window.** Total Kira revenue per client = **VA pass-through fees** + **VA bank account fee** (% on monthly VA volume, tier-blended where it crosses a threshold) + **on-ramp fees** (% of monthly on-ramp volume by tier) + **off-ramp fees** (standard + SWIFT, each tiered separately) + **monthly minimum floor** (where applicable, accounting for ramp-up month — and you'll need to decide *what* counts toward the floor) + **onboarding & setup** (if billable in window) + **bank platform fee** (if not waived). **Reserve is held, not revenue** — don't count it. Show the math.
3. **List every gap.** Schema gaps (what's missing from the DB), data quality gaps (what's wrong in the rows), pricing gaps (where recorded ≠ term sheet), and ambiguity gaps (where the term sheet itself doesn't tell you what to do). Rank by revenue impact.

## Deliverable
**A.** Public **Google Sheet** with three tabs minimum:
   - `Per-Txn Reconciliation` — every txn, expected fee, recorded fee, delta, status.
   - `Per-Client Summary` — 30-day revenue per client with line items.
   - `Gaps` — ranked list, each row: gap, where you saw it, revenue impact, recommended fix.

**B.** Public **GitHub repo** named `kira-pm-exercise-1-<yourname>` containing:
   - `README.md` — link to the Sheet, your top 5 gaps, your headline revenue number per client.
   - `evidence/ai/` — prompts, Claude Code transcripts. **Required.**
   - `evidence/work/` — any scripts, intermediate CSVs, screenshots.

Drop both links in your Slack channel by EOD Tuesday.

## How we'll grade it
- **Reconciliation accuracy** (35%) — do your numbers tie out, with the math shown?
- **Gap depth** (30%) — did you find the silent breakage, or only the obvious nulls? Did you rank by impact, not by ease?
- **Communication** (20%) — did you reach out to @Nicolle (PD) and @Diego (Eng) in your channel to clarify what was ambiguous? PMs who silently guess get worse answers than PMs who ask. We will check the channel and DMs for evidence. Zero outreach is a flag, not a feature.
- **AI usage** (15%) — does `evidence/ai/` show you thinking *with* the model, not just dumping the CSV into a prompt?

## Success metric this exercise ladders into
> **Automatic reconciliation by end of month, at 99% accuracy.**

If your gap list would move that number, you're on the right track.

## What's next
Exercise 2 (Wed 9am → Thu 11:59pm CST) is API integration. Exercise 3 (Friday) is the open prompt. Three different muscles across the week — none of the data carries forward, but the bar each time is the same.
