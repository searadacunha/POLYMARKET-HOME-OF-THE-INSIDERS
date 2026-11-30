"""Stage 5 - the Informed-Trading Likelihood Score & ranking.

Two layers, fully explainable:

PER-BET (wallet x reveal-market) -> m_score, how informed a single entry looks:
    s_cheap  = 1 - avg_entry_price        (bought the $1 winner at a discount)
    s_size   = mkt_share / 0.10           (position vs. market liquidity, capped at 10%)
    s_conv   = one_sided                  (no hedging)
    s_time   = pre_jump_frac              (accumulated before the reveal)
    s_edge   = log10(paper_edge)/6        (magnitude of the captured edge, $1M=1.0)
    m_score  = 0.32*cheap +0.18*size +0.15*conv +0.15*time +0.20*edge

PER-WALLET -> score, combining the best bet with track-record / lifecycle:
    base_m   = max m_score                (most suspicious single bet)
    repeat   = n(bets with m_score>0.5)/3 (serial insider)
    s_acc    = (accuracy-0.60)/0.35, sample-gated  (wins beyond chance)
    s_conc   = top_event_share/0.5        (concentration in one event/domain)
    s_fresh  = (4-n_markets)/3            (single-purpose wallet)
    score    = 0.45*base_m +0.13*repeat +0.20*s_acc +0.10*s_conc +0.12*s_fresh
    x0.65 net-loser penalty; + up to 0.15 on-chain bonus (added by the on-chain stage)

Output: data/processed/wallet_rankings.csv  (the ranked investigation artifact)
"""
import numpy as np
import pandas as pd
import config as C


def clip01(x):
    return np.clip(x, 0.0, 1.0)


def main():
    wm = pd.read_csv(C.PROC / "wallet_market_features.csv")
    # idempotent re-runs: drop any score-computed columns left from a prior run
    wm = wm.drop(columns=[c for c in ["s_cheap", "s_size", "s_conv", "s_time", "s_edge",
                          "m_score_raw", "m_score", "susceptibility", "susc_score",
                          "susc_weight"] if c in wm.columns])
    # ---- per-bet suspicion ----
    wm["s_cheap"] = clip01(1 - wm.avg_entry_price)
    wm["s_size"]  = clip01(wm.mkt_share / 0.10)
    wm["s_conv"]  = clip01(wm.one_sided)
    wm["s_time"]  = clip01(wm.pre_jump_frac)
    wm["s_edge"]  = clip01(np.log10(wm.paper_edge.clip(lower=1)) / 6.0)
    wm["m_score_raw"] = (0.32 * wm.s_cheap + 0.18 * wm.s_size + 0.15 * wm.s_conv
                         + 0.15 * wm.s_time + 0.20 * wm.s_edge)

    # ---- market-susceptibility weighting (Opus 4.8 insider-ability classifier) ----
    # A cheap pre-reveal bet only matters where insider information can exist. Multiply
    # each bet's suspicion by its market's susceptibility score, so bets in price/forecast
    # markets (NONE ~0) are zeroed and genuine private-reveal venues (HIGH) dominate.
    susc_path = C.PROC / "market_insiderability.csv"
    if susc_path.exists():
        ins = pd.read_csv(susc_path, dtype=str).drop_duplicates("conditionId")
        ins["susc_score"] = pd.to_numeric(ins["score"], errors="coerce")
        wm = wm.merge(ins[["conditionId", "susceptibility", "susc_score"]],
                      on="conditionId", how="left")
        wm["susc_weight"] = wm["susc_score"].fillna(0.7).clip(0, 1)
    else:
        wm["susceptibility"] = ""
        wm["susc_score"] = np.nan
        wm["susc_weight"] = 1.0
    wm["m_score"] = wm["m_score_raw"] * wm["susc_weight"]
    wm.to_csv(C.PROC / "wallet_market_features.csv", index=False)

    # ---- per-wallet rollup ----
    g = wm.groupby("proxyWallet")
    agg = g.agg(
        username=("username", "first"),
        base_m=("m_score", "max"),
        n_susp_bets=("m_score", lambda s: int((s > 0.5).sum())),
        n_reveal_markets=("conditionId", "nunique"),
        total_paper_edge=("paper_edge", "sum"),
        max_paper_edge=("paper_edge", "max"),
        min_avg_price=("avg_entry_price", "min"),
        max_mkt_share=("mkt_share", "max"),
        categories=("tags", lambda s: "|".join(sorted({t for x in s.dropna()
                                                       for t in str(x).split("|")})[:5])),
    ).reset_index()
    agg["repeat"] = clip01(agg.n_susp_bets / 3.0)

    # most suspicious single bet, for the dossier
    top = wm.loc[g.m_score.idxmax(), ["proxyWallet", "question", "avg_entry_price",
                                      "paper_edge", "mkt_share", "jump_time", "susceptibility"]]
    top = top.rename(columns={"question": "top_bet", "avg_entry_price": "top_bet_avg_price",
                              "paper_edge": "top_bet_edge", "mkt_share": "top_bet_mkt_share",
                              "susceptibility": "top_bet_susceptibility"})
    agg = agg.merge(top, on="proxyWallet", how="left")

    # ---- enrichment (track record / lifecycle) ----
    try:
        en = pd.read_csv(C.PROC / "wallet_enrichment.csv")
        agg = agg.merge(en[["proxyWallet", "accuracy", "mean_entry_price", "calib_edge",
                            "luck_pvalue", "neg_log10_p", "exit_cash", "pct_realized_by_exit",
                            "n_resolved", "n_markets", "first_trade", "realized_pnl",
                            "top_event_share"]],
                        on="proxyWallet", how="left")
    except FileNotFoundError:
        for c in ["accuracy", "mean_entry_price", "calib_edge", "luck_pvalue", "neg_log10_p",
                  "exit_cash", "pct_realized_by_exit",
                  "n_resolved", "n_markets", "first_trade", "realized_pnl", "top_event_share"]:
            agg[c] = np.nan

    # calibration edge = realized win-rate minus the implied prob they paid (beats the odds)
    agg["s_calib"] = (clip01(agg.calib_edge / 0.30) * clip01(agg.n_resolved / 10.0)).fillna(0.0)
    agg["s_conc"] = clip01(agg.top_event_share / 0.5).fillna(0.0)
    agg["s_fresh"] = clip01((4 - agg.n_markets) / 3.0).fillna(0.0)
    agg["s_chain"] = 0.0   # filled by the on-chain stage
    # informed-exit signal: realized a large profit by SELLING the winning side into
    # strength (>=0.90) BEFORE resolution, on a market it bought cheap enough to score
    # (base_m gate, so the susceptibility weighting still applies). Selling out early is
    # deliberate footprint-reduction — itself a suspicion signal — and the cash-flow P&L
    # is what makes such an early-exiter visible at all (held-to-resolution showed ~$0).
    agg["s_exit"] = (clip01(agg.pct_realized_by_exit.fillna(0))
                     * clip01(agg.realized_pnl.fillna(0) / 200000.0)
                     * clip01(agg.base_m / 0.5))

    base = (0.45 * agg.base_m + 0.12 * agg["repeat"] + 0.22 * agg.s_calib
            + 0.09 * agg.s_conc + 0.12 * agg.s_fresh)
    penalty = np.where(agg.realized_pnl.fillna(0) < 0, 0.65, 1.0)
    agg["score"] = clip01(base * penalty + 0.15 * agg.s_chain + 0.08 * agg.s_exit)

    agg["tier"] = pd.cut(agg.score, [-1, 0.30, 0.45, 2], labels=["Low", "Medium", "High"])
    agg = agg.sort_values("score", ascending=False).reset_index(drop=True)
    agg.insert(0, "rank", agg.index + 1)

    cols = ["rank", "proxyWallet", "username", "score", "tier", "base_m", "repeat",
            "s_calib", "s_conc", "s_fresh", "s_chain", "s_exit", "top_bet", "top_bet_avg_price",
            "top_bet_edge", "top_bet_mkt_share", "top_bet_susceptibility", "jump_time",
            "n_reveal_markets", "n_susp_bets",
            "accuracy", "mean_entry_price", "calib_edge", "neg_log10_p", "luck_pvalue",
            "n_resolved", "realized_pnl", "pct_realized_by_exit", "exit_cash",
            "top_event_share", "n_markets", "first_trade", "total_paper_edge", "categories"]
    agg[cols].to_csv(C.PROC / "wallet_rankings.csv", index=False)

    print(f"Scored {len(agg)} wallets.  tiers: "
          f"High={(agg.tier=='High').sum()}  Medium={(agg.tier=='Medium').sum()}  Low={(agg.tier=='Low').sum()}")
    pd.set_option("display.width", 240)
    show = ["rank", "username", "score", "tier", "base_m", "s_calib", "top_bet_avg_price",
            "calib_edge", "neg_log10_p", "accuracy", "realized_pnl", "n_reveal_markets"]
    print(agg.head(20)[show].to_string(index=False))


if __name__ == "__main__":
    main()
