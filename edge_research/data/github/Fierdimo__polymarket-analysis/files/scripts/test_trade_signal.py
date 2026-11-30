#!/usr/bin/env python
"""
¿Las features de trade-flow (grabador 24/7) detectan patrón sobre la data
acumulada HASTA HOY?

Tarea: P(BTC(t+5m) >= BTC(t)) — k_delta=0, horizon=1.

Compara, SOLO en la ventana donde existen trades grabados:
  - baseline : TI + cross-asset + funding + temporal   (sin trade, sin fractal)
  - +trade   : baseline + 7 features de trade-flow
  - +trade+fractal : añade hurst_dfa, mfdfa_width

Metodología idéntica a test_fractal_signal.py:
  TimeSeriesSplit CV · multi-seed · deltas pareados por (fold, seed).
Ancla absoluta: BCE de un modelo constante (predice la tasa base) ≈ "random".
"""
from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass
from typing import List

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from features.technical import FeatureBuilder, _OHLCV  # noqa

DATA_DIR = "data/history"
SYMBOL = "BTC/USDT"
INTERVAL = "5m"
HORIZON = 1
K_DELTA = 0.0
FOLDS = 5
SEEDS = 5

TRADE_FEATS = [
    "trade_n", "trade_buy_pressure", "trade_buy_vol", "trade_sell_vol",
    "trade_mean_size", "trade_large_ratio", "trade_vwap_dev",
]
FRACTAL_FEATS = ["hurst_dfa", "mfdfa_width"]


@dataclass
class RunResult:
    variant: str
    fold: int
    seed: int
    auc: float
    bce: float


def train_one(Xtr, ytr, Xv, yv, seed):
    import lightgbm as lgb
    from sklearn.metrics import roc_auc_score, log_loss

    model = lgb.LGBMClassifier(
        n_estimators=500, learning_rate=0.03, num_leaves=31,
        min_child_samples=200, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.8, reg_lambda=1.0,
        random_state=seed, verbose=-1,
    )
    model.fit(Xtr, ytr, eval_set=[(Xv, yv)],
              callbacks=[lgb.early_stopping(30, verbose=False)])
    p = model.predict_proba(Xv)[:, 1]
    return roc_auc_score(yv, p), log_loss(yv, p, labels=[0, 1])


def main() -> None:
    sym = SYMBOL
    fname = sym.replace("/", "_") + f"_{INTERVAL}.parquet"
    df = pd.read_parquet(os.path.join(DATA_DIR, fname))
    print(f"[load] OHLCV {len(df):,} barras  {df.index[0]} → {df.index[-1]}")

    tpath = os.path.join(DATA_DIR, sym.replace("/", "_") + f"_trades_{INTERVAL}.parquet")
    tdf = pd.read_parquet(tpath)
    print(f"[load] trades {len(tdf):,} bins  {tdf.index[0]} → {tdf.index[-1]}")
    df = df.join(tdf, how="left")

    print("[features] construyendo …")
    t0 = time.time()
    enriched = FeatureBuilder().build_all({sym: df})[sym]
    print(f"  done en {time.time()-t0:.1f}s")

    label = (np.log(enriched["Close"].shift(-HORIZON) / enriched["Close"]) >= K_DELTA).astype(np.int8)

    all_feats = [c for c in enriched.columns if c not in _OHLCV]
    base_feats = [c for c in all_feats if c not in TRADE_FEATS and c not in FRACTAL_FEATS]
    trade_feats = base_feats + [c for c in TRADE_FEATS if c in enriched.columns]
    tf_feats = trade_feats + [c for c in FRACTAL_FEATS if c in enriched.columns]

    # Restringir a la ventana donde HAY trades grabados (todas las trade cols notna)
    have_trade = enriched[[c for c in TRADE_FEATS if c in enriched.columns]].notna().all(axis=1)
    X_all = enriched[tf_feats].astype(np.float32)
    mask = X_all.notna().all(axis=1) & label.notna() & have_trade
    mask.iloc[-HORIZON:] = False

    X_all = X_all.loc[mask].reset_index(drop=True)
    y = label.loc[mask].values
    n = len(X_all)
    base_rate = y.mean()
    # Ancla: BCE de predecir SIEMPRE la tasa base (modelo sin información)
    eps = 1e-12
    p0 = np.clip(base_rate, eps, 1 - eps)
    bce_const = -(base_rate * np.log(p0) + (1 - base_rate) * np.log(1 - p0))

    print(f"\n  filas utilizables (ventana con trades): {n:,}")
    print(f"  rango efectivo: {enriched.loc[mask].index[0]} → {enriched.loc[mask].index[-1]}")
    print(f"  YES rate = {base_rate:.4f}  ·  BCE constante (random) = {bce_const:.5f}")
    print(f"  #feat base={len(base_feats)}  +trade={len(trade_feats)}  +trade+fractal={len(tf_feats)}")

    from sklearn.model_selection import TimeSeriesSplit
    splits = list(TimeSeriesSplit(n_splits=FOLDS).split(X_all))

    variants = {
        "baseline": base_feats,
        "+trade": trade_feats,
        "+trade+frac": tf_feats,
    }
    Xby = {k: X_all[v].values for k, v in variants.items()}

    results: List[RunResult] = []
    total = FOLDS * SEEDS * len(variants)
    done = 0
    t = time.time()
    for fi, (tr, vl) in enumerate(splits):
        for seed in range(SEEDS):
            for name, Xm in Xby.items():
                auc, bce = train_one(Xm[tr], y[tr], Xm[vl], y[vl], seed)
                results.append(RunResult(name, fi, seed, auc, bce))
                done += 1
                print(f"  [{done:>2}/{total}] fold={fi} seed={seed} "
                      f"{name:<12} AUC={auc:.4f} BCE={bce:.5f}", end="\r")
    print()
    print(f"  {done} runs · {time.time()-t:.1f}s")

    rdf = pd.DataFrame([r.__dict__ for r in results])
    print("\n" + "=" * 70)
    print("RESUMEN — mean ± std (todas las combinaciones fold×seed)")
    print("=" * 70)
    agg = rdf.groupby("variant").agg(
        AUC_mean=("auc", "mean"), AUC_std=("auc", "std"),
        BCE_mean=("bce", "mean"), BCE_std=("bce", "std"),
    ).reindex(["baseline", "+trade", "+trade+frac"])
    print(agg.to_string())
    print(f"\n  Ancla random (BCE constante) = {bce_const:.5f}")
    print("  → AUC>0.5 y BCE < ancla ⇒ hay señal aprovechable.")

    # Deltas pareados +trade vs baseline
    piv_auc = rdf.pivot_table(index=["fold", "seed"], columns="variant", values="auc")
    piv_bce = rdf.pivot_table(index=["fold", "seed"], columns="variant", values="bce")
    d_auc = piv_auc["+trade"] - piv_auc["baseline"]
    d_bce = piv_bce["+trade"] - piv_bce["baseline"]
    npair = len(d_auc)
    t_auc = d_auc.mean() / (d_auc.std(ddof=1) / np.sqrt(npair) + 1e-12)
    t_bce = d_bce.mean() / (d_bce.std(ddof=1) / np.sqrt(npair) + 1e-12)
    print("\n" + "=" * 70)
    print("DELTAS PAREADOS  (+trade − baseline)  por (fold, seed)")
    print("=" * 70)
    print(f"Δ AUC  mean={d_auc.mean():+.5f}  std={d_auc.std(ddof=1):.5f}  "
          f"wins={int((d_auc>0).sum())}/{npair}  t≈{t_auc:+.2f}")
    print(f"Δ BCE  mean={d_bce.mean():+.5f}  std={d_bce.std(ddof=1):.5f}  "
          f"wins={int((d_bce<0).sum())}/{npair}  t≈{t_bce:+.2f}  (negativo = mejor)")

    pf = piv_auc.copy()
    pf["delta"] = pf["+trade"] - pf["baseline"]
    print("\nPor fold (Δ AUC +trade−baseline):")
    print(pf.groupby("fold")["delta"].agg(["mean", "std", "min", "max"]).to_string())

    print("\n" + "=" * 70)
    best_auc = agg.loc["+trade", "AUC_mean"]
    best_bce = agg.loc["+trade", "BCE_mean"]
    if abs(t_auc) >= 2.0 and d_auc.mean() > 0 and best_bce < bce_const:
        v = "SEÑAL CONSISTENTE — trade-flow aporta de forma reproducible."
    elif d_auc.mean() > 0 and int((d_auc > 0).sum()) / npair >= 0.6:
        v = "TENDENCIA POSITIVA — débil; más wins que losses, vigilar con más data."
    elif abs(d_auc.mean()) < 0.002:
        v = "EMPATE TÉCNICO — trade-flow ni ayuda ni daña (aún)."
    else:
        v = "SIN SEÑAL — la varianza domina; no hay patrón aprovechable hoy."
    print(f"Veredicto: {v}")
    print(f"  AUC +trade={best_auc:.4f} (0.5=azar)  ·  "
          f"BCE +trade={best_bce:.5f} vs random {bce_const:.5f}")
    print("=" * 70)


if __name__ == "__main__":
    main()
