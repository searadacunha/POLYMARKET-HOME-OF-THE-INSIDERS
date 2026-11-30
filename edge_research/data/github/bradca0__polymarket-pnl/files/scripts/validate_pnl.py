"""Validate the reconstruction against Polymarket's own numbers.

The check is on **token balances**, not on PnL, and that choice is the point of this script.

`/positions` reports `size`, the wallet's current balance of an outcome token. That is an
unambiguous integer quantity the exchange and I must agree on exactly: it is the end state of the
same sequence of buys, sells, splits, merges and redemptions I folded. If my balance matches theirs
for every position, the fold's event handling is correct. PnL, by contrast, is a *definition* --
theirs marks against an average cost basis, mine is a cash-flow accumulation, and the two can
legitimately differ. Matching a definition proves nothing; matching a quantity proves the fold.

`/positions` only lists positions still held, so the comparison runs one way: every position the
exchange reports must appear in my reconstruction at the same size. Markets a wallet has fully
exited appear in neither.

**Sampling.** Wallets are drawn from recent market tapes as well as the leaderboard, so the sample
spans ordinary traders rather than only whales. That is not just a speed concession: a fold that
works on the ten largest accounts and nowhere else would be worthless, and the leaderboard is a
sample selected on the very quantity being reconstructed.

`/activity` pages 500 rows at a time with no larger limit, so a wallet with a six-figure event
history costs hundreds of requests. Wallets past ``--max-rows`` are **skipped and counted**, never
truncated: a partial history would silently fail the balance check and look like a fold bug.

Usage:
    python scripts/validate_pnl.py --wallets 40
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from pmsr import DataClient
from pmsr.markets import MarketCatalog
from pmsr.pnl import realized_pnl_by_wallet

RESULTS = Path(__file__).resolve().parents[1] / "results"
POSITIONS_PAGE = 500

# A position is "matched" if the reconstructed balance is within this many tokens. Sizes are
# routinely in the hundreds of thousands, so a fractional tolerance absorbs float noise without
# hiding a real accounting error.
TOKEN_TOLERANCE = 1.0


def fetch_positions(data: DataClient, wallet: str, limit: int = 2000) -> list[dict[str, Any]]:
    """All open positions for a wallet, paged."""
    out: list[dict[str, Any]] = []
    offset = 0
    while offset < limit:
        page = data.get_positions(wallet, limit=POSITIONS_PAGE, offset=offset)
        if not page:
            break
        out.extend(page)
        if len(page) < POSITIONS_PAGE:
            break
        offset += POSITIONS_PAGE
    return out


def sample_wallets(data: DataClient, gamma_markets: list[str], n: int) -> list[dict[str, Any]]:
    """A size-mixed wallet sample: some leaderboard names, mostly ordinary tape traders.

    Validating only on the leaderboard would be a selected sample -- selected on exactly the
    quantity being reconstructed -- and would say nothing about the fold's behaviour on the
    thousands of small accounts that make up most of the tape.
    """
    seen: dict[str, dict[str, Any]] = {}

    # A quarter from the leaderboard: large, complex histories with splits and merges.
    for offset in (0, 50):
        for entry in data.get_leaderboard(
            time_period="MONTH", order_by="PNL", limit=50, offset=offset
        ):
            wallet = entry.get("proxyWallet")
            if wallet and str(wallet) not in seen and len(seen) < max(n // 4, 1):
                seen[str(wallet)] = {"proxyWallet": str(wallet), "source": "leaderboard"}

    # The rest from recent fills on real markets: whatever size distribution the tape has.
    for condition_id in gamma_markets:
        if len(seen) >= n:
            break
        try:
            for trade in data.iter_market_trades(condition_id, page_size=100):
                wallet = trade.get("proxyWallet")
                if wallet and str(wallet) not in seen:
                    seen[str(wallet)] = {"proxyWallet": str(wallet), "source": "tape"}
                if len(seen) >= n:
                    break
        except Exception as exc:
            print(f"  tape sample failed for {condition_id[:12]}: {type(exc).__name__} {exc}")
    return list(seen.values())[:n]


def activity_within_budget(
    data: DataClient, wallet: str, max_rows: int
) -> list[dict[str, Any]] | None:
    """Full activity history, or None if it exceeds the budget.

    Returning None rather than a truncated list is deliberate: a partial history produces wrong
    balances that are indistinguishable from a fold bug.
    """
    rows: list[dict[str, Any]] = []
    for row in data.iter_wallet_activity(wallet):
        rows.append(row)
        if len(rows) > max_rows:
            return None
    return rows


def validate_wallet(
    data: DataClient,
    catalog: MarketCatalog,
    wallet: str,
    max_rows: int,
) -> dict[str, Any]:
    """Fold one wallet's activity and compare token balances to /positions."""
    activity = activity_within_budget(data, wallet, max_rows)
    if activity is None:
        return {"wallet": wallet, "skipped": "history_exceeds_budget"}
    positions = fetch_positions(data, wallet)

    condition_ids = {str(r.get("conditionId")) for r in activity if r.get("conditionId")}
    condition_ids |= {str(p.get("conditionId")) for p in positions if p.get("conditionId")}
    metas = catalog.fetch(condition_ids)

    folded = realized_pnl_by_wallet(activity, metas).get(wallet, {})
    reconstructed: dict[str, float] = {}
    for rec in folded.values():
        for asset, size in rec.open_tokens.items():
            reconstructed[asset] = reconstructed.get(asset, 0.0) + size

    matched = mismatched = missing_meta = 0
    worst = 0.0
    examples: list[dict[str, Any]] = []
    for position in positions:
        asset = str(position.get("asset") or "")
        condition_id = str(position.get("conditionId") or "")
        reported = float(position.get("size") or 0.0)
        if condition_id not in metas:
            missing_meta += 1
            continue
        mine = reconstructed.get(asset, 0.0)
        delta = abs(mine - reported)
        if delta <= TOKEN_TOLERANCE:
            matched += 1
        else:
            mismatched += 1
            worst = max(worst, delta)
            if len(examples) < 3:
                examples.append(
                    {
                        "condition_id": condition_id,
                        "title": str(position.get("title") or "")[:60],
                        "reported_size": reported,
                        "reconstructed_size": mine,
                        "delta": delta,
                    }
                )

    n_compared = matched + mismatched
    flags: dict[str, int] = {}
    for rec in folded.values():
        for flag in rec.flags:
            flags[flag] = flags.get(flag, 0) + 1

    return {
        "wallet": wallet,
        "n_activity_rows": len(activity),
        "n_positions_reported": len(positions),
        "n_compared": n_compared,
        "n_matched": matched,
        "n_mismatched": mismatched,
        "n_missing_metadata": missing_meta,
        "match_rate": matched / n_compared if n_compared else float("nan"),
        "worst_delta_tokens": worst,
        "n_markets_folded": len(folded),
        "n_conversions_skipped": sum(r.n_skipped_conversions for r in folded.values()),
        "flags": flags,
        "examples": examples,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wallets", type=int, default=40)
    parser.add_argument("--max-rows", type=int, default=6000)
    parser.add_argument("--out", type=str, default="validation.json")
    args = parser.parse_args()

    started = time.perf_counter()
    RESULTS.mkdir(parents=True, exist_ok=True)
    data = DataClient()
    catalog = MarketCatalog()
    records: list[dict[str, Any]] = []

    try:
        markets = [
            str(m.get("conditionId"))
            for m in catalog.gamma.iter_markets(closed=True, page_size=40, max_pages=1)
            if m.get("conditionId")
        ]
        wallets = sample_wallets(data, markets, args.wallets)
        print(f"validating {len(wallets)} wallets (budget {args.max_rows} rows each)\n")
        for i, entry in enumerate(wallets, 1):
            wallet = str(entry["proxyWallet"])
            try:
                record = validate_wallet(data, catalog, wallet, args.max_rows)
            except Exception as exc:
                print(f"  [{i}/{len(wallets)}] {wallet[:12]}  FAILED {type(exc).__name__}: {exc}")
                records.append({"wallet": wallet, "error": f"{type(exc).__name__}: {exc}"})
                continue
            record["source"] = entry.get("source", "?")
            records.append(record)
            if "skipped" in record:
                print(f"  [{i}/{len(wallets)}] {wallet[:12]}  skipped: history over budget")
                continue
            print(
                f"  [{i}/{len(wallets)}] {wallet[:12]}  "
                f"rows {record['n_activity_rows']:>6}  "
                f"positions {record['n_compared']:>4}  "
                f"matched {record['match_rate']:>6.1%}  "
                f"worst {record['worst_delta_tokens']:>10.2f}"
            )
    finally:
        data.close()
        catalog.close()

    ok = [r for r in records if "error" not in r and r.get("n_compared", 0) > 0]
    total_compared = sum(r["n_compared"] for r in ok)
    total_matched = sum(r["n_matched"] for r in ok)
    payload = {
        "n_wallets_attempted": len(records),
        "n_wallets_skipped_over_budget": sum(1 for r in records if "skipped" in r),
        "max_rows_per_wallet": args.max_rows,
        "n_wallets_validated": len(ok),
        "n_positions_compared": total_compared,
        "n_positions_matched": total_matched,
        "position_match_rate": total_matched / total_compared if total_compared else float("nan"),
        "n_wallets_perfect": sum(1 for r in ok if r["n_mismatched"] == 0),
        "token_tolerance": TOKEN_TOLERANCE,
        "n_missing_metadata": sum(r["n_missing_metadata"] for r in ok),
        "elapsed_seconds": time.perf_counter() - started,
        "wallets": records,
    }
    path = RESULTS / args.out
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")

    print(
        f"\n{total_matched:,}/{total_compared:,} positions matched "
        f"({payload['position_match_rate']:.2%}) across {len(ok)} wallets; "
        f"{payload['n_wallets_perfect']} wallets exact"
    )
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
