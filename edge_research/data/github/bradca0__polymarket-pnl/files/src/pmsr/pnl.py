"""PnL reconstruction from wallet activity.

Cash/token effects per activity row. Outcome tokens settle at $1 or $0, `size` is in tokens,
`price` is per token, `usdcSize` is USDC actually moved:

    TRADE BUY    cash -= usdcSize    tokens[asset] += size
    TRADE SELL   cash += usdcSize    tokens[asset] -= size
    SPLIT        cash -= usdcSize    +size of BOTH tokens (burn $1, mint 1 YES + 1 NO)
    MERGE        cash += usdcSize    -size of BOTH tokens
    REDEEM       cash += usdcSize    -size of the redeemed token
    REWARD       cash += usdcSize    liquidity-provision income, excluded by default
    CONVERSION   negRisk conversion, rare. Counted and skipped in v1.

Two things the API makes harder than the arithmetic:

**`usdcSize` is authoritative, not `size * price`.** They agree to the cent on the rows inspected,
but `usdcSize` is the USDC that actually moved, so cash follows it. `size * price` is a fallback for
when the field is absent.

**SPLIT, MERGE and REDEEM rows carry an empty `asset`.** They still carry `outcomeIndex`, so the
token has to be recovered from the market's `clobTokenIds`. Without market metadata those rows
cannot be folded at all, which is why :class:`MarketMeta` is a required argument rather than an
optional enrichment -- dropping them would understate redemptions and overstate open positions on
exactly the wallets that trade resolved markets most.

**`outcomeIndex` is sometimes the sentinel 999.** On REDEEM rows from older markets the API does not
say which token was redeemed. Since redemption only ever pays out on the winner, the winning token
is the only thing it can mean, and that is the fallback used.

Realized PnL for a resolved market is terminal cash once tokens are flat. Wallets frequently do not
bother redeeming worthless losing tokens, so residual balances are settled at their outcome price
rather than assumed away: see :meth:`WalletMarketPnL.settled_pnl`.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

# Windowed pagination overlaps at seams, so the same fill can arrive twice. A transaction hash
# alone is not unique -- one transaction can carry several fills against different assets or at
# different prices -- so the identity of a row is the whole economic tuple.
DEDUPE_KEY_FIELDS = (
    "transactionHash",
    "type",
    "asset",
    "side",
    "size",
    "price",
    "timestamp",
    "conditionId",
)

TRADE, SPLIT, MERGE, REDEEM, REWARD, CONVERSION = (
    "TRADE",
    "SPLIT",
    "MERGE",
    "REDEEM",
    "REWARD",
    "CONVERSION",
)

# Cash and token bookkeeping is in USDC and tokens; a cent of float noise per row is expected.
CENT = 0.01
DUST = 1e-6

# The API uses 999 as "not applicable" in outcomeIndex, chiefly on REDEEM rows from older markets.
# Any index past the market's token count means the same thing.
OUTCOME_INDEX_UNKNOWN = 999


@dataclass(frozen=True)
class MarketMeta:
    """What the fold needs to know about one market.

    ``token_ids`` is ordered by outcome index, so ``token_ids[i]`` is the token for ``outcomes[i]``.
    ``settle_prices`` is each token's value in USDC -- 1.0 for the winner and 0.0 for the loser once
    resolved, or the last mark while still open.
    """

    condition_id: str
    token_ids: tuple[str, ...]
    settle_prices: tuple[float, ...]
    resolved: bool
    question: str = ""

    @property
    def winner_index(self) -> int | None:
        if not self.resolved or not self.settle_prices:
            return None
        best = max(range(len(self.settle_prices)), key=lambda i: self.settle_prices[i])
        return best if self.settle_prices[best] > 0.5 else None

    @property
    def winner_asset(self) -> str | None:
        index = self.winner_index
        return None if index is None else self.token_ids[index]

    def settle_price(self, asset: str) -> float:
        try:
            return self.settle_prices[self.token_ids.index(asset)]
        except ValueError:
            return 0.0


@dataclass
class WalletMarketPnL:
    """One wallet's cash and token position in one market."""

    wallet: str
    condition_id: str
    realized_cash: float = 0.0
    open_tokens: dict[str, float] = field(default_factory=dict)
    n_trades: int = 0
    n_skipped_conversions: int = 0
    volume_usdc: float = 0.0
    rewards_usdc: float = 0.0
    first_ts: int | None = None
    last_ts: int | None = None
    flags: list[str] = field(default_factory=list)

    def settled_pnl(self, meta: MarketMeta) -> float:
        """Cash plus residual tokens marked at their settlement price.

        Traders routinely leave losing tokens unredeemed, so treating leftover balances as zero
        would overstate PnL on winners and understate it on losers.
        """
        return self.realized_cash + sum(
            size * meta.settle_price(asset) for asset, size in self.open_tokens.items()
        )

    @property
    def net_tokens(self) -> float:
        return sum(self.open_tokens.values())


def dedupe_activity(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop rows repeated by pagination seams, preserving first-seen order."""
    seen: set[tuple[object, ...]] = set()
    out: list[dict[str, Any]] = []
    for row in rows:
        key = tuple(row.get(f) for f in DEDUPE_KEY_FIELDS)
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def _usdc(row: dict[str, Any]) -> float:
    """USDC moved by a row. Falls back to size*price when the API omits usdcSize."""
    usdc = row.get("usdcSize")
    if usdc is not None:
        return float(usdc)
    return float(row.get("size") or 0.0) * float(row.get("price") or 0.0)


def _asset_of(row: dict[str, Any], meta: MarketMeta) -> str | None:
    """Token this row moves, recovered from outcomeIndex when `asset` is blank."""
    asset = row.get("asset")
    if asset:
        return str(asset)
    index = row.get("outcomeIndex")
    if index is None:
        return None
    try:
        return meta.token_ids[int(index)]
    except (ValueError, IndexError, TypeError):
        return None


def fold_wallet_market(
    rows: Sequence[dict[str, Any]],
    meta: MarketMeta,
    *,
    wallet: str = "",
    include_rewards: bool = False,
) -> WalletMarketPnL:
    """Fold one wallet's rows for one market into cash and token balances.

    Rows need not be pre-sorted -- every effect is additive, so the fold is order-independent -- but
    they must all belong to the same wallet and market.
    """
    if not wallet and rows:
        wallet = str(rows[0].get("proxyWallet", ""))
    out = WalletMarketPnL(wallet=wallet, condition_id=meta.condition_id)

    for row in rows:
        kind = str(row.get("type") or "").upper()
        size = float(row.get("size") or 0.0)
        usdc = _usdc(row)
        raw_ts = row.get("timestamp")
        if raw_ts is not None:
            ts = int(raw_ts)
            out.first_ts = ts if out.first_ts is None else min(out.first_ts, ts)
            out.last_ts = ts if out.last_ts is None else max(out.last_ts, ts)

        if kind == TRADE:
            asset = _asset_of(row, meta)
            if asset is None:
                out.flags.append("trade_without_asset")
                continue
            side = str(row.get("side") or "").upper()
            if side == "BUY":
                out.realized_cash -= usdc
                out.open_tokens[asset] = out.open_tokens.get(asset, 0.0) + size
            elif side == "SELL":
                out.realized_cash += usdc
                out.open_tokens[asset] = out.open_tokens.get(asset, 0.0) - size
            else:
                out.flags.append(f"trade_unknown_side:{side}")
                continue
            out.n_trades += 1
            out.volume_usdc += usdc

        elif kind in (SPLIT, MERGE):
            # A split burns `size` USDC and mints `size` of every outcome token; a merge is the
            # exact inverse. Both touch all tokens, not the one named by outcomeIndex.
            sign = 1.0 if kind == SPLIT else -1.0
            out.realized_cash -= sign * usdc
            for token in meta.token_ids:
                out.open_tokens[token] = out.open_tokens.get(token, 0.0) + sign * size
            if abs(usdc - size) > CENT:
                out.flags.append(f"{kind.lower()}_usdc_size_mismatch")

        elif kind == REDEEM:
            # Redemption only ever pays out on the winning token -- losers are worth nothing, so
            # nobody redeems them for value. When outcomeIndex is the 999 sentinel (common on
            # pre-2022 markets) the winner is therefore the only token it can refer to. Without
            # this fallback, split/merge arbitrage wallets -- which redeem constantly and trade
            # rarely -- accumulate phantom token balances and fail validation outright.
            asset = _asset_of(row, meta) or meta.winner_asset
            out.realized_cash += usdc
            if asset is None:
                out.flags.append("redeem_without_asset")
            else:
                out.open_tokens[asset] = out.open_tokens.get(asset, 0.0) - size

        elif kind == REWARD:
            out.rewards_usdc += usdc
            if include_rewards:
                out.realized_cash += usdc

        elif kind == CONVERSION:
            out.n_skipped_conversions += 1

        else:
            out.flags.append(f"unknown_type:{kind}")

    # Drop dust so a wallet that closed out cleanly reads as flat rather than holding 1e-9.
    out.open_tokens = {a: s for a, s in out.open_tokens.items() if abs(s) > DUST}
    if any(size < -DUST for size in out.open_tokens.values()):
        # There is no native short: a negative balance means missing SPLITs or dropped rows.
        out.flags.append("negative_token_balance")
    return out


def realized_pnl_by_wallet(
    activity_rows: Iterable[dict[str, Any]],
    markets_meta: dict[str, MarketMeta],
    *,
    include_rewards: bool = False,
) -> dict[str, dict[str, WalletMarketPnL]]:
    """Fold every (wallet, market) pair present in ``activity_rows``.

    Rows whose market is missing from ``markets_meta`` are skipped rather than folded against a
    guessed token map: a wrong token id silently corrupts the position, which is worse than a gap.
    """
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in dedupe_activity(activity_rows):
        wallet = str(row.get("proxyWallet") or "")
        condition_id = str(row.get("conditionId") or "")
        if not wallet or not condition_id:
            continue
        grouped.setdefault((wallet, condition_id), []).append(row)

    out: dict[str, dict[str, WalletMarketPnL]] = {}
    for (wallet, condition_id), rows in grouped.items():
        meta = markets_meta.get(condition_id)
        if meta is None:
            continue
        out.setdefault(wallet, {})[condition_id] = fold_wallet_market(
            rows, meta, wallet=wallet, include_rewards=include_rewards
        )
    return out


def wallet_totals(
    by_market: dict[str, WalletMarketPnL],
    markets_meta: dict[str, MarketMeta],
    *,
    resolved_only: bool = True,
) -> dict[str, float]:
    """Aggregate one wallet's per-market folds into headline numbers."""
    total = volume = 0.0
    n_markets = n_trades = flagged = 0
    for condition_id, rec in by_market.items():
        meta = markets_meta.get(condition_id)
        if meta is None or (resolved_only and not meta.resolved):
            continue
        total += rec.settled_pnl(meta)
        volume += rec.volume_usdc
        n_markets += 1
        n_trades += rec.n_trades
        flagged += bool(rec.flags)
    return {
        "settled_pnl": total,
        "volume_usdc": volume,
        "n_markets": float(n_markets),
        "n_trades": float(n_trades),
        "n_flagged_markets": float(flagged),
    }
