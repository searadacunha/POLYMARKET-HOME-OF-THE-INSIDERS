"""EWMA vs 단순 표준편차 변동성 추정 — 실시간확률 모델 캘리브레이션 비교 백테스트.

방법: 1분봉으로 과거 윈도우들을 재구성해서, 각 윈도우의 20/40/60/80% 경과 시점마다
당시까지의 데이터로만(룩어헤드 없이) σ를 추정해 마감 Up확률을 계산하고, 실제 결과와 비교.

실행: cd backend && python vol_calibration_backtest.py [SYMBOL] [WINDOW_MIN]
예:  python vol_calibration_backtest.py BTCUSDT 5
"""
import asyncio
import math
import sys
from math import log, sqrt

import aiohttp
import numpy as np

import http_client
from bot import _ewma_sigma, _norm_cdf

BINANCE = "https://api.binance.com/api/v3"
_erf_vec = np.vectorize(math.erf)


def _norm_cdf_vec(x):
    return 0.5 * (1.0 + _erf_vec(x / np.sqrt(2.0)))


async def fetch_1m(symbol: str, total_minutes: int):
    out = []
    end_time = None
    remaining = total_minutes
    async with aiohttp.ClientSession(connector=http_client.connector()) as s:
        while remaining > 0:
            limit = min(1000, remaining)
            url = f"{BINANCE}/klines?symbol={symbol}&interval=1m&limit={limit}"
            if end_time:
                url += f"&endTime={end_time}"
            async with s.get(url, timeout=aiohttp.ClientTimeout(total=15)) as r:
                r.raise_for_status()
                rows = await r.json()
            if not rows:
                break
            out = rows + out
            end_time = rows[0][0] - 1
            remaining -= len(rows)
            if len(rows) < limit:
                break
    return out


def _group_windows(rows_1m, window_min):
    opens, closes = [], []
    for i in range(0, len(rows_1m) - window_min + 1, window_min):
        chunk = rows_1m[i:i + window_min]
        opens.append(float(chunk[0][1]))
        closes.append(float(chunk[-1][4]))
    return np.asarray(opens), np.asarray(closes)


def _checkpoint_price(rows_1m, win_start_idx, window_min, frac_elapsed):
    m = max(0, min(window_min - 1, int(round(frac_elapsed * window_min))))
    return float(rows_1m[win_start_idx + m][4])


def _brier(p, y):
    return float(np.mean((p - y) ** 2))


def _calib_table(p, y, bins=10):
    out = []
    edges = np.linspace(0, 1, bins + 1)
    for b in range(bins):
        lo, hi = edges[b], edges[b + 1]
        mask = (p >= lo) & ((p < hi) if b < bins - 1 else (p <= hi))
        if mask.sum() == 0:
            continue
        out.append((lo, hi, int(mask.sum()), float(p[mask].mean()), float(y[mask].mean())))
    return out


async def main():
    symbol = sys.argv[1] if len(sys.argv) > 1 else "BTCUSDT"
    window_min = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    lookback = 200
    n_windows_target = 3000
    total_minutes = (n_windows_target + lookback + 5) * window_min

    print(f"{symbol} {window_min}분 윈도우 — 1분봉 {total_minutes}개 수집 중...")
    rows = await fetch_1m(symbol, total_minutes)
    print(f"수집 완료: {len(rows)}개 1분봉")

    n_win = len(rows) // window_min
    rows = rows[:n_win * window_min]
    opens, closes = _group_windows(rows, window_min)
    win_ret = np.log(closes / opens)
    n = len(win_ret)
    print(f"윈도우 수: {n} (검증 가능 구간: {max(0, n - lookback)}개)")

    fracs_remaining = [0.8, 0.6, 0.4, 0.2]
    recs_simple, recs_ewma, actuals = [], [], []
    xs, mu_es, sigma_es, frs, win_idx = [], [], [], [], []

    for i in range(lookback, n):
        hist = win_ret[i - lookback:i]
        sigma_s = float(np.std(hist)) or 1e-6
        sigma_e = _ewma_sigma(hist, lam=0.94) or 1e-6
        mu = float(np.mean(hist))
        mu_s = max(-2 * sigma_s, min(2 * sigma_s, mu))
        mu_e = max(-2 * sigma_e, min(2 * sigma_e, mu))
        ref = opens[i]
        actual = 1.0 if closes[i] > ref else 0.0
        win_start_idx = i * window_min
        for fr in fracs_remaining:
            elapsed = 1 - fr
            price = _checkpoint_price(rows, win_start_idx, window_min, elapsed)
            x = log(price / ref)
            s_s = sigma_s * sqrt(fr) or 1e-9
            s_e = sigma_e * sqrt(fr) or 1e-9
            pu_s = _norm_cdf((x + mu_s * fr) / s_s)
            pu_e = _norm_cdf((x + mu_e * fr) / s_e)
            recs_simple.append(pu_s)
            recs_ewma.append(pu_e)
            actuals.append(actual)
            xs.append(x); mu_es.append(mu_e); sigma_es.append(sigma_e); frs.append(fr); win_idx.append(i)

    recs_simple = np.asarray(recs_simple)
    recs_ewma = np.asarray(recs_ewma)
    actuals = np.asarray(actuals)
    xs = np.asarray(xs); mu_es = np.asarray(mu_es); sigma_es = np.asarray(sigma_es)
    frs = np.asarray(frs); win_idx = np.asarray(win_idx)

    print(f"\n표본 수: {len(actuals)}개 체크포인트 (윈도우 {n - lookback}개 × 시점 {len(fracs_remaining)}개)")
    print(f"\nBrier score (낮을수록 좋음, 무작위 50% 고정=0.25):")
    print(f"  단순 표준편차 σ : {_brier(recs_simple, actuals):.5f}")
    print(f"  EWMA σ         : {_brier(recs_ewma, actuals):.5f}")

    for name, p in [("단순 표준편차", recs_simple), ("EWMA", recs_ewma)]:
        print(f"\n[{name}] 캘리브레이션 (예측확률 구간별 실제 적중률)")
        print(f"  {'구간':>12}  {'표본':>6}  {'평균예측':>8}  {'실제적중':>8}")
        for lo, hi, cnt, mp, my in _calib_table(p, actuals):
            print(f"  {lo*100:5.0f}-{hi*100:5.0f}%  {cnt:6d}  {mp*100:7.1f}%  {my*100:7.1f}%")

    # ── 모멘텀 증폭 계수 k 스윕: 윈도우 기준 train/test 분리(누수 방지) ──
    split_win = lookback + int((n - lookback) * 0.6)
    train_mask = win_idx < split_win
    test_mask = ~train_mask

    def pu_k(k, mask):
        s = sigma_es[mask] * np.sqrt(frs[mask])
        s = np.where(s > 1e-9, s, 1e-9)
        return _norm_cdf_vec((k * xs[mask] + mu_es[mask] * frs[mask]) / s)

    print(f"\n=== 모멘텀 증폭 계수(k) 스윕 — train {train_mask.sum()}개로 탐색, test {test_mask.sum()}개로 검증 ===")
    print(f"  {'k':>5}  {'train brier':>12}")
    candidates = np.arange(1.0, 2.21, 0.1)
    best_k, best_brier = 1.0, _brier(pu_k(1.0, train_mask), actuals[train_mask])
    for k in candidates:
        b = _brier(pu_k(k, train_mask), actuals[train_mask])
        flag = " ←" if b < best_brier else ""
        print(f"  {k:5.1f}  {b:12.5f}{flag}")
        if b < best_brier:
            best_brier, best_k = b, k

    print(f"\n최적 k = {best_k:.1f} (train에서 선택) — test(out-of-sample)에서 검증:")
    p_base_test = pu_k(1.0, test_mask)
    p_best_test = pu_k(best_k, test_mask)
    y_test = actuals[test_mask]
    print(f"  k=1.0(기존)  test brier: {_brier(p_base_test, y_test):.5f}")
    print(f"  k={best_k:.1f}(보정)   test brier: {_brier(p_best_test, y_test):.5f}")

    for name, p in [(f"k=1.0(기존)", p_base_test), (f"k={best_k:.1f}(보정)", p_best_test)]:
        print(f"\n[{name}] test 구간 캘리브레이션")
        print(f"  {'구간':>12}  {'표본':>6}  {'평균예측':>8}  {'실제적중':>8}")
        for lo, hi, cnt, mp, my in _calib_table(p, y_test):
            print(f"  {lo*100:5.0f}-{hi*100:5.0f}%  {cnt:6d}  {mp*100:7.1f}%  {my*100:7.1f}%")

    # ── 팻테일 보정: 정규분포 2-state 혼합(단순화된 점프-디퓨전), k=best_k 고정 ──
    def pu_mix(k, pj, j, mask):
        sig = sigma_es[mask]
        sig1 = sig / np.sqrt((1 - pj) + pj * j * j)
        sig2 = j * sig1
        z = k * xs[mask] + mu_es[mask] * frs[mask]
        s1 = sig1 * np.sqrt(frs[mask]); s1 = np.where(s1 > 1e-9, s1, 1e-9)
        s2 = sig2 * np.sqrt(frs[mask]); s2 = np.where(s2 > 1e-9, s2, 1e-9)
        return (1 - pj) * _norm_cdf_vec(z / s1) + pj * _norm_cdf_vec(z / s2)

    print(f"\n=== 팻테일 혼합(p=점프확률, j=점프시 변동성배수) 그리드서치 — k={best_k:.1f} 고정 ===")
    p_grid = [0.02, 0.05, 0.08, 0.1, 0.15, 0.2, 0.25, 0.3]
    j_grid = [1.5, 2, 3, 4, 5, 7, 10]
    base_train_brier = _brier(pu_mix(best_k, 0.0, 1.0, train_mask), actuals[train_mask])
    best_pj, best_j, best_mix_brier = 0.0, 1.0, base_train_brier
    for pj in p_grid:
        for j in j_grid:
            b = _brier(pu_mix(best_k, pj, j, train_mask), actuals[train_mask])
            if b < best_mix_brier:
                best_mix_brier, best_pj, best_j = b, pj, j
    print(f"  혼합 없음(p=0)   train brier: {base_train_brier:.5f}")
    print(f"  최적 p={best_pj}, j={best_j}  train brier: {best_mix_brier:.5f}")

    p_nomix_test = pu_mix(best_k, 0.0, 1.0, test_mask)
    p_mix_test = pu_mix(best_k, best_pj, best_j, test_mask)
    print(f"\ntest(out-of-sample) 검증:")
    print(f"  혼합 없음        test brier: {_brier(p_nomix_test, y_test):.5f}")
    print(f"  p={best_pj}, j={best_j} 혼합  test brier: {_brier(p_mix_test, y_test):.5f}")

    for name, p in [("혼합 없음", p_nomix_test), (f"p={best_pj},j={best_j} 혼합", p_mix_test)]:
        print(f"\n[{name}] test 구간 캘리브레이션")
        print(f"  {'구간':>12}  {'표본':>6}  {'평균예측':>8}  {'실제적중':>8}")
        for lo, hi, cnt, mp, my in _calib_table(p, y_test):
            print(f"  {lo*100:5.0f}-{hi*100:5.0f}%  {cnt:6d}  {mp*100:7.1f}%  {my*100:7.1f}%")

    # ── 조건부 히스토리컬 부트스트랩: (fr, 표준화모멘텀z) 버킷별로 "과거 비슷한 상황에서
    #    실제 결과가 어땠는지"를 룩어헤드 없이(이전 윈도우까지만) 누적해 그 경험적 비율로 예측 ──
    z_edges = np.linspace(-2.5, 2.5, 13)
    min_samples = 20
    pool = {}
    recs_boot = np.zeros(len(actuals))
    fallback_used = np.zeros(len(actuals), dtype=bool)

    for idx in range(len(actuals)):
        fr = float(frs[idx]); elapsed = max(1.0 - fr, 1e-6)
        z = float(xs[idx]) / (float(sigma_es[idx]) * sqrt(elapsed) or 1e-9)
        zb = int(np.digitize(z, z_edges))
        key = (round(fr, 2), zb)
        hist = pool.get(key)
        if hist and hist[1] >= min_samples:
            pu_boot = hist[0] / hist[1]
        else:
            s = sigma_es[idx] * sqrt(fr) or 1e-9
            pu_boot = _norm_cdf((best_k * xs[idx] + mu_es[idx] * fr) / s)  # 풀 부족시 파라메트릭(k보정) 폴백
            fallback_used[idx] = True
        recs_boot[idx] = pu_boot
        cur = pool.get(key, (0.0, 0))
        pool[key] = (cur[0] + actuals[idx], cur[1] + 1)

    p_boot_test = recs_boot[test_mask]
    fb_rate = fallback_used[test_mask].mean() * 100
    print(f"\n=== 조건부 히스토리컬 부트스트랩 (fr×모멘텀z 버킷, k={best_k:.1f} 폴백) ===")
    print(f"  test 구간 폴백(데이터 부족) 비율: {fb_rate:.1f}%")
    print(f"  k={best_k:.1f}(파라메트릭) test brier: {_brier(p_best_test, y_test):.5f}")
    print(f"  조건부 부트스트랩         test brier: {_brier(p_boot_test, y_test):.5f}")

    print(f"\n[조건부 부트스트랩] test 구간 캘리브레이션")
    print(f"  {'구간':>12}  {'표본':>6}  {'평균예측':>8}  {'실제적중':>8}")
    for lo, hi, cnt, mp, my in _calib_table(p_boot_test, y_test):
        print(f"  {lo*100:5.0f}-{hi*100:5.0f}%  {cnt:6d}  {mp*100:7.1f}%  {my*100:7.1f}%")


if __name__ == "__main__":
    asyncio.run(main())
