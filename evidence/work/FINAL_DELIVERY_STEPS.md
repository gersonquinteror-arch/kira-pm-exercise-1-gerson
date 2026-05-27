# Final Delivery Steps — manual actions before EOD

Everything codeable is done. These are the steps that require you (Slack credentials, Google account, GitHub auth) — no AI substitute.

---

## ☑️ 1. Create the public Google Sheet (5 min)

1. Go to [sheets.new](https://sheets.new) → create blank spreadsheet.
2. Title: **`Kira PM Exercise 1 — Fee Reconciliation — Gerson Quintero`**
3. Create 3 tabs (rename them exactly):
   - `Per-Txn Reconciliation`
   - `Per-Client Summary`
   - `Gaps`
4. For each tab, do **File → Import → Upload** the corresponding CSV:
   - Tab 1 ← `evidence/work/per_txn_reconciliation.csv`
   - Tab 2 ← `evidence/work/per_client_summary.csv`
   - Tab 3 ← `evidence/work/gaps.csv`
   Pick **"Replace current sheet"** when importing.
5. Optional polish:
   - Freeze first row on each tab (View → Freeze → 1 row).
   - Format `delta_usd`, `revenue_impact_usd`, `total_kira_revenue_usd` as currency.
   - On `Per-Txn Reconciliation`: conditional format `reconcile_status` column — green=MATCH, yellow=DATA_GAP/MISSING_FEE, red=OVERCHARGE/UNDERCHARGE.
6. **Share → "Anyone with the link" → Viewer.**
7. Copy the link.

---

## ☑️ 2. Update README.md with the Sheet link (1 min)

In `/Users/gersonquintero/Documents/Prueba Kira /README.md`, replace:

```
**`<PASTE_SHEET_LINK_HERE>`**
```

…with the actual Sheet URL.

---

## ☑️ 3. Create the GitHub repo (3 min)

```bash
cd "/Users/gersonquintero/Documents/Prueba Kira /"

# Reorganize inputs into an inputs/ folder (matches README structure)
mkdir -p inputs
mv "Exercise 1 — Brief.md" inputs/
mv "Client A — Term Sheet (Exhibit C).md" inputs/
mv "Client B — Term Sheet (Exhibit C).md" inputs/
mv "Client C — Term Sheet (Exhibit C).md" inputs/
mv "Transactions — 30-Day Sample.csv" inputs/

# Init git
git init
git branch -m main
git add README.md inputs/ evidence/ CLAUDE.md
git commit -m "Kira PM Exercise 1 — fee reconciliation, gap hunt, AI evidence

- Reconcile 50 txns across 3 clients (30-day window)
- Identify $6,299 net silent revenue leak + 12 ranked gaps
- 7 Slack Q&As resolved with @Nicolle and @Diego
- pricing_spec.json structured as agent execution contract"

# Create repo on GitHub (requires `gh` CLI authenticated, or do via web)
gh repo create kira-pm-exercise-1-gerson --public --source=. --push
```

If `gh` is not installed:
```bash
brew install gh && gh auth login
```
Or create the repo via [github.com/new](https://github.com/new) as `kira-pm-exercise-1-gerson` (public), then:
```bash
git remote add origin https://github.com/<your-username>/kira-pm-exercise-1-gerson.git
git push -u origin main
```

---

## ☑️ 4. Post in #gerson-pm-challenge (1 min)

```
Submission for Exercise 1 — Fee Reconciliation & Gap Hunt:

📊 Sheet (3 tabs): <SHEET_LINK>
🐙 Repo: https://github.com/<your-username>/kira-pm-exercise-1-gerson

Headline:
• Client A — $33,214.10 (overcharged $565 — flat vs tier-blended on bank fee)
• Client B — $8,077.50 (silent $6,000 revenue leak — VA bank fee not materialized in DB)
• Client C — $3,536.35 (silent $864 same root cause + $1,440 pending @Nicolle on the 0.8% on-ramp anomaly)
• Total identified: $6,299 net silent leak + $1,440 pending = ~$7,739 on 50 txns / 30 days.

Top 5 gaps, ranked by $ impact, in the repo README. Full Slack Q&A reconstruction in evidence/ai/outreach_log.md.

Open questions still on my list:
1. @Nicolle — final verdict on Client C on-ramp 0.8% (potential refund liability $1,440).
```

---

## ☑️ 5. Final check (1 min)

Verify these files exist and aren't empty:
- `README.md` (with Sheet link substituted)
- `evidence/ai/session_transcript.md`
- `evidence/ai/outreach_log.md`
- `evidence/ai/prompts_index.md`
- `evidence/work/pricing_spec.json`
- `evidence/work/reconcile.py`
- `evidence/work/per_txn_reconciliation.csv`
- `evidence/work/per_client_summary.csv`
- `evidence/work/gaps.csv`

Verify reconcile.py reproduces the numbers:
```bash
cd "/Users/gersonquintero/Documents/Prueba Kira /evidence/work" && python3 reconcile.py
```
Expected last lines: `Client A $33,214.10`, `Client B $8,077.50`, `Client C $3,536.35`.

You're done.
