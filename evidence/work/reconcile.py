#!/usr/bin/env python3
"""
Per-transaction reconciliation engine for Kira PM Exercise 1.

Inputs:
  - ../../Transactions — 30-Day Sample.csv  (50 txns, 3 clients, 30 days)
  - ./pricing_spec.json                     (structured term sheets + assumptions)

Outputs:
  - ./per_txn_reconciliation.csv            (one row per txn: expected, recorded, delta, status, gap_flags)
  - ./per_client_summary.csv                (revenue rollup per client with line items)

Design choices (all defensible against the term sheets + CLAUDE.md):
  - Process txns chronologically per client so tier-blended math sees the correct
    running monthly volume BEFORE the current txn.
  - Volume buckets are independent: VA inbound, on_ramp, off_ramp_std, off_ramp_swift.
  - Failed txns: expected_fee = 0 and do NOT contribute to any volume bucket.
  - Refunds: expected_fee = -pass_through_per_rail (signed reversal); subtract from VA volume.
  - Reserve: held, not revenue. expected_fee = 0; do not roll into revenue.
  - VA bank fee materializes as fee_disbursement rows (per Q5 assumption); reconcile
    the disbursement row's recorded amount against the tier-blended expected.
  - Client B intro window (2026-04-10 -> 2026-07-10): flat Tier II rate on all tiered %
    products; tier-blending disabled during intro.
  - Client C On-Ramp Tier I = 0.8% as literally written, pending Q1 (Slack outreach).
  - txn_00008 rail=`wire` -> treated as wire_domestic + schema gap flag.
"""

import csv
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent.parent
TXNS_CSV = PROJECT_ROOT / "inputs" / "Transactions — 30-Day Sample.csv"
SPEC_JSON = ROOT / "pricing_spec.json"
OUT_PER_TXN = ROOT / "per_txn_reconciliation.csv"
OUT_PER_CLIENT = ROOT / "per_client_summary.csv"

PASS_THROUGH_RAIL_MAP_CLIENT_DEFAULT = {
    "fednow": 0.60,
    "ach_same_day": 0.75,
    "ach_standard": 0.40,
    "wire_domestic": 15.00,
    "wire_international": 30.00,
}


def load_spec():
    with open(SPEC_JSON) as f:
        return json.load(f)


def load_txns():
    with open(TXNS_CSV) as f:
        rows = list(csv.DictReader(f))
    # normalize numerics
    for r in rows:
        r["amount_source"] = float(r["amount_source"]) if r["amount_source"] else None
        r["amount_destination"] = float(r["amount_destination"]) if r["amount_destination"] else None
        r["recorded_fee"] = float(r["recorded_fee"]) if r["recorded_fee"] else None
        r["created_at"] = date.fromisoformat(r["created_at"])
    return rows


def per_txn_flat_tier_fee(amount: float, prior_volume: float, tiers: list) -> float:
    """Per-txn flat rate: pick tier based on prior_volume (start-of-txn cumulative)
    and apply that single rate to the full txn amount. Used for on/off-ramp/SWIFT
    per Q3 resolution (tier-blending only applies to VA bank fee inbound volume).
    """
    if amount == 0:
        return 0.0
    cursor = abs(prior_volume)
    for tier in tiers:
        tmin = tier["min"]
        tmax = tier["max"] if tier["max"] is not None else float("inf")
        if tmin <= cursor < tmax:
            return amount * tier["rate"]
    # fallback: top tier
    return amount * tiers[-1]["rate"]


def tier_blended_fee(amount: float, prior_volume: float, tiers: list) -> float:
    """Compute marginal % fee on `amount` given `prior_volume` already booked in the bucket.

    Walks the amount across tier boundaries — the portion of `amount` that falls
    within each tier is priced at that tier's rate.

    Example: prior=$14M, amount=$3M, tiers I:[0,15M]@0.08%, II:[15M,30M]@0.07%
      slice 1: 14M -> 15M (=$1M)  @ 0.08% = $800
      slice 2: 15M -> 17M (=$2M)  @ 0.07% = $1,400
      total = $2,200
    """
    if amount == 0:
        return 0.0
    sign = 1 if amount > 0 else -1
    remaining = abs(amount)
    cursor = abs(prior_volume) if amount > 0 else abs(prior_volume) + amount  # for refunds, prior decreases first
    # Simpler: treat refunds as negative slices priced at the tier of (prior_volume + slice)
    # For now, refunds rebate the most-recent tier(s). We'll handle by walking backwards.
    if amount < 0:
        # walk down tiers from `prior_volume` down to `prior_volume + amount` (smaller)
        new_volume = prior_volume + amount  # smaller
        fee = 0.0
        for tier in tiers:
            tmin = tier["min"]
            tmax = tier["max"] if tier["max"] is not None else float("inf")
            slice_top = min(prior_volume, tmax)
            slice_bot = max(new_volume, tmin)
            if slice_top > slice_bot:
                fee += (slice_top - slice_bot) * tier["rate"]
        return -fee

    fee = 0.0
    cursor = prior_volume
    end = prior_volume + amount
    for tier in tiers:
        tmin = tier["min"]
        tmax = tier["max"] if tier["max"] is not None else float("inf")
        slice_bot = max(cursor, tmin)
        slice_top = min(end, tmax)
        if slice_top > slice_bot:
            fee += (slice_top - slice_bot) * tier["rate"]
        if end <= tmax:
            break
    return sign * fee if sign == -1 else fee


def in_intro_window(client_cfg: dict, txn_date: date) -> bool:
    iw = client_cfg.get("intro_window")
    if not iw:
        return False
    return date.fromisoformat(iw["start"]) <= txn_date <= date.fromisoformat(iw["end"])


def get_tiered_product(client_cfg: dict, product_key: str) -> Optional[dict]:
    """Return the product config dict regardless of slight naming differences."""
    products = client_cfg["products"]
    # Client C uses 'virtual_account_bank_and_platform_combined' for what others call VA bank fee
    if product_key == "virtual_account_bank_fee":
        return products.get("virtual_account_bank_fee") or products.get("virtual_account_bank_and_platform_combined")
    return products.get(product_key)


def get_tiers(product: dict) -> list:
    # tier list may live under tiers_usd, tiers_usd_post_intro, or tiers_usd_as_written
    for k in ("tiers_usd", "tiers_usd_post_intro", "tiers_usd_as_written"):
        if k in product:
            return product[k]
    raise KeyError(f"No tiers found in product: {product}")


def reconcile():
    spec = load_spec()
    txns = load_txns()
    # sort chronologically per client
    txns.sort(key=lambda r: (r["client_id"], r["created_at"], r["transaction_id"]))

    # running monthly volume buckets, per client
    vol = defaultdict(lambda: defaultdict(float))  # vol[client][bucket]

    out_rows = []

    for r in txns:
        client = r["client_id"]
        ccfg = spec["clients"][client]
        ttype = r["transaction_type"]
        rail = r["rail"]
        amt = r["amount_source"] or 0.0
        recorded = r["recorded_fee"]
        status = r["status"]
        gap_flags = []
        notes = []
        expected: Optional[float] = None
        product_line = ""

        # ---- fiat-to-fiat guard (Kira does not do fiat-to-fiat) ----
        cs = r["currency_source"]
        cd = r["currency_destination"]
        fiat = {"USD", "MXN", "EUR", "GBP", "BRL", "COP"}
        if cs and cd and cs != cd and cs in fiat and cd in fiat:
            gap_flags.append("fiat_to_fiat_violation")

        # ---- VA inbound deposits ----
        if ttype == "inbound_deposit":
            product_line = "pass_through"
            effective_rail = rail
            if rail == "wire":
                # Q4 RESOLVED_AS_GAP: rail='wire' cannot be auto-resolved to
                # domestic/international. expected_fee = None, full DATA_GAP.
                # Still count toward VA volume since the deposit completed.
                gap_flags.append("schema_gap_rail_enum_unresolved_Q4")
                expected = None
                notes.append("rail='wire' unresolved per Q4 — do not auto-resolve; flag and review")
                if status != "failed":
                    vol[client]["va_inbound"] += amt
            else:
                pass_through = ccfg["products"]["pass_through_per_txn_fixed_usd"]
                rate = pass_through.get(effective_rail)
                if rate == "NOT_LISTED_IN_TERM_SHEET":
                    gap_flags.append("pricing_gap_rail_not_in_term_sheet")
                    expected = None
                    notes.append(f"{effective_rail} not in {client} term sheet")
                elif rate is None:
                    gap_flags.append("schema_gap_unknown_rail")
                    expected = None
                else:
                    expected = float(rate)

                if status == "failed":
                    expected = 0.0
                    notes.append("failed txn -> expected_fee=0 per Q4; excluded from VA volume")
                else:
                    vol[client]["va_inbound"] += amt

            if recorded is None:
                gap_flags.append("data_quality_gap_missing_fee")

        # ---- Refunds (customer chose not to proceed) ----
        # Q5 clarification: REFUND != RETURNED. Refunds reverse the original
        # pass-through (customer didn't consume the service). Recorded -$0.40
        # in sample IS the correct treatment.
        # Returned (bank-sent-back) events DO charge an additional same-amount
        # fee; none observed in the 30-day sample (schema_gap_no_returned_txn_type).
        elif ttype == "refund":
            product_line = "refund"
            effective_rail = rail if rail != "wire" else None
            pass_through = ccfg["products"]["pass_through_per_txn_fixed_usd"]
            rate = pass_through.get(effective_rail) if effective_rail else None
            if isinstance(rate, (int, float)):
                expected = -float(rate)
                notes.append("refund = customer did not proceed; pass-through reversed (Q5)")
            else:
                expected = None
                gap_flags.append("pricing_gap_refund_unknown_rail")
            # refund reduces VA volume (deposit being reversed)
            vol[client]["va_inbound"] += amt  # amt is already negative

        # ---- On-ramps ----
        elif ttype == "on_ramp":
            product_line = "on_ramp"
            product = get_tiered_product(ccfg, "on_ramp")
            tiers = get_tiers(product)
            if status == "failed":
                expected = 0.0
            elif in_intro_window(ccfg, r["created_at"]):
                rate = product["effective_rate_during_intro_window"]
                expected = amt * rate
                notes.append("intro window flat Tier II")
                vol[client]["on_ramp"] += amt
            else:
                expected = per_txn_flat_tier_fee(amt, vol[client]["on_ramp"], tiers)
                vol[client]["on_ramp"] += amt
            if client == "client_c":
                gap_flags.append("pricing_gap_pending_Q1_client_c_on_ramp_rate")

        # ---- Off-ramps (standard) ----
        elif ttype == "off_ramp":
            product_line = "off_ramp_standard"
            product = get_tiered_product(ccfg, "off_ramp_standard")
            tiers = get_tiers(product)
            if status == "failed":
                expected = 0.0
            elif in_intro_window(ccfg, r["created_at"]):
                rate = product["effective_rate_during_intro_window"]
                expected = amt * rate
                notes.append("intro window flat Tier II")
                vol[client]["off_ramp_std"] += amt
            else:
                expected = per_txn_flat_tier_fee(amt, vol[client]["off_ramp_std"], tiers)
                vol[client]["off_ramp_std"] += amt

        # ---- Off-ramps (SWIFT) ----
        elif ttype == "off_ramp_swift":
            product_line = "off_ramp_swift"
            product = get_tiered_product(ccfg, "off_ramp_swift")
            tiers = get_tiers(product)
            if status == "failed":
                expected = 0.0
            elif in_intro_window(ccfg, r["created_at"]):
                rate = product["effective_rate_during_intro_window"]
                expected = amt * rate
                notes.append("intro window flat Tier II (SWIFT)")
                vol[client]["off_ramp_swift"] += amt
            else:
                expected = per_txn_flat_tier_fee(amt, vol[client]["off_ramp_swift"], tiers)
                vol[client]["off_ramp_swift"] += amt

        # ---- Reserve deposit ----
        elif ttype == "reserve_deposit":
            product_line = "reserve"
            expected = 0.0
            notes.append("reserve held, not revenue")

        # ---- Bank fee disbursement (VA tier-blended materialization) ----
        elif ttype == "fee_disbursement":
            product_line = "va_bank_fee"
            product = get_tiered_product(ccfg, "virtual_account_bank_fee")
            tiers = get_tiers(product)
            # Total VA inbound volume known at end of window for this client
            final_volume = vol[client]["va_inbound"]
            # In intro window? Client B/C don't have a disbursement row in sample, so this is A.
            if in_intro_window(ccfg, r["created_at"]):
                rate = product["effective_rate_during_intro_window"]
                expected = final_volume * rate
                notes.append(f"intro window flat rate on full VA volume ${final_volume:,.2f}")
            else:
                expected = tier_blended_fee(final_volume, 0.0, tiers)
                notes.append(f"tier-blended on VA volume ${final_volume:,.2f}")

        else:
            product_line = f"UNKNOWN_TYPE:{ttype}"
            gap_flags.append("schema_gap_unknown_transaction_type")

        # ---- Status classification ----
        if expected is None:
            cls = "DATA_GAP"
            delta = None
        elif recorded is None:
            cls = "MISSING_FEE"
            delta = None
        else:
            delta = round(recorded - expected, 6)
            if abs(delta) < 0.01:
                cls = "MATCH"
            elif delta > 0:
                cls = "OVERCHARGE"  # Kira recorded more than expected
            else:
                cls = "UNDERCHARGE"

        out_rows.append({
            "transaction_id": r["transaction_id"],
            "created_at": r["created_at"].isoformat(),
            "client_id": client,
            "product_line": product_line,
            "transaction_type": ttype,
            "rail": rail,
            "status": status,
            "amount_source": amt,
            "currency_source": cs,
            "currency_destination": cd,
            "recorded_fee": recorded if recorded is not None else "",
            "expected_fee": round(expected, 4) if expected is not None else "",
            "delta_usd": round(delta, 4) if delta is not None else "",
            "reconcile_status": cls,
            "gap_flags": ";".join(gap_flags),
            "notes": " | ".join(notes),
        })

    # write per-txn CSV
    with open(OUT_PER_TXN, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    # ---- per-client summary ----
    summary_rows = build_summary(spec, out_rows, vol)
    with open(OUT_PER_CLIENT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    print_summary_to_stdout(summary_rows, vol)


def build_summary(spec, out_rows, vol):
    """Roll up revenue per client with line items. Reserve excluded from revenue."""
    rows = []
    for client in ["client_a", "client_b", "client_c"]:
        ccfg = spec["clients"][client]
        client_rows = [r for r in out_rows if r["client_id"] == client]

        # line items based on EXPECTED fees (so the summary is the "what should have been billed")
        def sum_expected(filter_fn):
            return sum(float(r["expected_fee"]) for r in client_rows
                       if r["expected_fee"] != "" and filter_fn(r))

        pass_through = sum_expected(lambda r: r["product_line"] in ("pass_through", "pass_through_reversal", "refund"))
        on_ramp = sum_expected(lambda r: r["product_line"] == "on_ramp")
        off_ramp_std = sum_expected(lambda r: r["product_line"] == "off_ramp_standard")
        off_ramp_swift = sum_expected(lambda r: r["product_line"] == "off_ramp_swift")

        # VA bank fee: if there's a fee_disbursement row, use the EXPECTED from it.
        # If there is NO disbursement row, compute it ourselves from the final VA volume.
        disb = [r for r in client_rows if r["product_line"] == "va_bank_fee"]
        if disb:
            va_bank = float(disb[0]["expected_fee"])
            va_bank_source = "from fee_disbursement (expected, tier-blended)"
        else:
            product = get_tiered_product(ccfg, "virtual_account_bank_fee")
            tiers = get_tiers(product)
            final_volume = vol[client]["va_inbound"]
            iw = ccfg.get("intro_window")
            if iw and date.fromisoformat(iw["start"]) <= date.fromisoformat(spec["reconciliation_window"]["end"]) <= date.fromisoformat(iw["end"]):
                rate = product["effective_rate_during_intro_window"]
                va_bank = final_volume * rate
                va_bank_source = f"computed (intro flat {rate*100:.2f}% on ${final_volume:,.0f})"
            else:
                va_bank = tier_blended_fee(final_volume, 0.0, tiers)
                va_bank_source = f"computed (tier-blended on ${final_volume:,.0f})"

        # Onboarding
        onb = ccfg["onboarding_setup"]
        onboarding = onb["amount_usd"] if onb.get("billable_in_window") else 0

        # Bank platform fee
        bpf = ccfg["bank_platform_fee"]
        bank_platform = bpf["amount_usd"] if not bpf.get("waived") else 0

        # Subtotal Kira revenue (pre-floor)
        subtotal = pass_through + va_bank + on_ramp + off_ramp_std + off_ramp_swift + onboarding + bank_platform

        # Monthly minimum top-up
        floor = ccfg["monthly_minimum"]["applicable_floor_usd_this_window"]
        # what counts toward floor: assumed all kira revenue except onboarding (one-time)
        counts_toward_floor = pass_through + va_bank + on_ramp + off_ramp_std + off_ramp_swift + bank_platform
        floor_topup = max(0.0, floor - counts_toward_floor)

        total_revenue = subtotal + floor_topup

        rows.append({
            "client_id": client,
            "va_inbound_volume_usd": round(vol[client]["va_inbound"], 2),
            "on_ramp_volume_usd": round(vol[client]["on_ramp"], 2),
            "off_ramp_std_volume_usd": round(vol[client]["off_ramp_std"], 2),
            "off_ramp_swift_volume_usd": round(vol[client]["off_ramp_swift"], 2),
            "pass_through_fees_usd": round(pass_through, 2),
            "va_bank_fee_usd": round(va_bank, 2),
            "va_bank_fee_source": va_bank_source,
            "on_ramp_fees_usd": round(on_ramp, 2),
            "off_ramp_std_fees_usd": round(off_ramp_std, 2),
            "off_ramp_swift_fees_usd": round(off_ramp_swift, 2),
            "onboarding_usd": round(onboarding, 2),
            "bank_platform_fee_usd": round(bank_platform, 2),
            "subtotal_pre_floor_usd": round(subtotal, 2),
            "monthly_min_floor_usd": floor,
            "counts_toward_floor_usd": round(counts_toward_floor, 2),
            "monthly_min_topup_usd": round(floor_topup, 2),
            "total_kira_revenue_usd": round(total_revenue, 2),
            "reserve_held_not_revenue_usd": ccfg.get("reserve", {}).get("amount_usd", 0) if ccfg.get("reserve", {}).get("applies") else 0,
        })
    return rows


def print_summary_to_stdout(rows, vol):
    print("\n" + "=" * 80)
    print("PER-CLIENT REVENUE SUMMARY (30-day window 2026-04-26 → 2026-05-26)")
    print("=" * 80)
    for r in rows:
        print(f"\n{r['client_id'].upper()}")
        print(f"  Volumes — VA: ${r['va_inbound_volume_usd']:>14,.2f}   On-ramp: ${r['on_ramp_volume_usd']:>12,.2f}   Off-ramp std: ${r['off_ramp_std_volume_usd']:>10,.2f}   SWIFT: ${r['off_ramp_swift_volume_usd']:>10,.2f}")
        print(f"  Pass-through (VA inbound rails):  ${r['pass_through_fees_usd']:>12,.2f}")
        print(f"  VA bank fee:                      ${r['va_bank_fee_usd']:>12,.2f}   ({r['va_bank_fee_source']})")
        print(f"  On-ramp fees:                     ${r['on_ramp_fees_usd']:>12,.2f}")
        print(f"  Off-ramp std fees:                ${r['off_ramp_std_fees_usd']:>12,.2f}")
        print(f"  Off-ramp SWIFT fees:              ${r['off_ramp_swift_fees_usd']:>12,.2f}")
        print(f"  Onboarding:                       ${r['onboarding_usd']:>12,.2f}")
        print(f"  Bank platform fee:                ${r['bank_platform_fee_usd']:>12,.2f}")
        print(f"  ----------------------------------------------------")
        print(f"  Subtotal (pre-floor):             ${r['subtotal_pre_floor_usd']:>12,.2f}")
        print(f"  Monthly min floor:                ${r['monthly_min_floor_usd']:>12,.2f}    (counts toward: ${r['counts_toward_floor_usd']:,.2f})")
        print(f"  Floor top-up:                     ${r['monthly_min_topup_usd']:>12,.2f}")
        print(f"  TOTAL KIRA REVENUE:               ${r['total_kira_revenue_usd']:>12,.2f}")
        if r['reserve_held_not_revenue_usd']:
            print(f"  (Reserve held, NOT revenue:       ${r['reserve_held_not_revenue_usd']:>12,.2f})")


if __name__ == "__main__":
    reconcile()
