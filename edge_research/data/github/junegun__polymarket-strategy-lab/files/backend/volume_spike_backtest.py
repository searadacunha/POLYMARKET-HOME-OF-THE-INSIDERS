"""거래량 급등(스파이크) 직후 순추세(follow) vs 역추세(fade) 백테스트.

아이디어: 윈도우 마감 직전(진입평가시점 바로 이전 1분봉)에 거래량이 평소보다 비정상적으로
크면서 가격도 같이 움직인 경우("스파이크")를 골라내, 그 스파이크 방향이 최종 윈도우 결과
(시가 대비 종가 상승/하락)와 같은 방향이면 순추세적중, 반대면 역추세적중으로 집계한다.
train에서 스파이크 임계값(거래량비율, 움직임크기)을 탐색하고 test에서 같은 임계값으로
검증한다(룩어헤드 없음 — baseline_vol은 항상 스파이크 시점 이전 데이터만 사용).

실행: cd backend && python volume_spike_backtest.py [SYMBOL] [WINDOW_MIN]
예:  python volume_spike_backtest.py BTCUSDT 5
"""
import asyncio
import sys
from math import log

import aiohttp
import numpy as np

import http_client

BINANCE = "https://api.binance.com/api/v3"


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


def build_records(rows_1m, window_min, baseline_n=20):
    """윈도우별로 (거래량비율, 스파이크당시 움직임방향, 직전누적움직임, 최종결과) 추출."""
    opens = np.array([float(r[1]) for r in rows_1m])
    closes = np.array([float(r[4]) for r in rows_1m])
    vols = np.array([float(r[5]) for r in rows_1m])

    records = []
    n = len(rows_1m)
    for i in range(0, n - window_min + 1, window_min):
        win_open = opens[i]
        win_close = closes[i + window_min - 1]
        outcome_up = bool(win_close >= win_open)

        spike_idx = i + window_min - 2  # 진입평가시점(마지막 1분 전) 바로 이전 1분봉
        if window_min < 2 or spike_idx - baseline_n < 0:
            continue
        baseline_vol = float(np.median(vols[spike_idx - baseline_n:spike_idx]))  # 스파이크 이전만 사용(룩어헤드 없음)
        if baseline_vol <= 0 or opens[spike_idx] <= 0 or win_open <= 0:
            continue
        vol_ratio = vols[spike_idx] / baseline_vol
        spike_move = log(closes[spike_idx] / opens[spike_idx])
        pre_entry_move = log(closes[spike_idx] / win_open)

        records.append({
            "vol_ratio": vol_ratio, "spike_move": spike_move,
            "pre_entry_move": pre_entry_move, "outcome_up": outcome_up,
        })
    return records


def evaluate(records, vol_ratio_thresh, move_thresh):
    spikes = [r for r in records if r["vol_ratio"] >= vol_ratio_thresh and abs(r["spike_move"]) >= move_thresh]
    if not spikes:
        return None
    follow_hits = sum(1 for r in spikes if (r["spike_move"] > 0) == r["outcome_up"])
    baseline_up_rate = sum(1 for r in records if r["outcome_up"]) / len(records) * 100
    return {
        "n_spikes": len(spikes), "n_total": len(records),
        "follow_hit_rate": follow_hits / len(spikes) * 100,
        "fade_hit_rate": 100 - follow_hits / len(spikes) * 100,
        "baseline_up_rate": baseline_up_rate,
    }


async def main():
    symbol = sys.argv[1] if len(sys.argv) > 1 else "BTCUSDT"
    window_min = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    n_windows_target = 8000
    total_minutes = (n_windows_target + 60) * window_min

    print(f"{symbol} {window_min}분 윈도우용 1분봉 {total_minutes}개 수집 중...")
    rows = await fetch_1m(symbol, total_minutes)
    n_win = len(rows) // window_min
    rows = rows[:n_win * window_min]
    records = build_records(rows, window_min)
    print(f"전체 윈도우: {len(records)}개\n")

    split = int(len(records) * 0.7)
    train, test = records[:split], records[split:]
    print(f"train={len(train)}개 / test={len(test)}개 (시간순 분리, 룩어헤드 없음)\n")

    print("=== train: threshold 그리드 탐색 ===")
    print(f"{'vol_ratio>=':>12} {'|move|>=':>10} {'n':>6} {'순추세%':>8} {'역추세%':>8} {'베이스라인%':>10}")
    grid = []
    for vr in [2, 3, 4, 5, 7, 10]:
        for mv in [0.0005, 0.001, 0.0015, 0.002, 0.003]:
            res = evaluate(train, vr, mv)
            if res is None or res["n_spikes"] < 30:
                continue
            grid.append((vr, mv, res))
            print(f"{vr:>12} {mv:>10.4f} {res['n_spikes']:>6} {res['follow_hit_rate']:>7.1f}% "
                  f"{res['fade_hit_rate']:>7.1f}% {res['baseline_up_rate']:>9.1f}%")

    if not grid:
        print("\n표본 부족 — 스파이크 조건을 만족하는 윈도우가 너무 적음(임계값을 낮춰야 함)")
        return

    # train에서 베이스라인과 가장 크게 벌어진 조합(순추세 우위든 역추세 우위든) 선택
    best = max(grid, key=lambda g: abs(g[2]["follow_hit_rate"] - g[2]["baseline_up_rate"]))
    vr, mv, train_res = best
    direction = "순추세(follow)" if train_res["follow_hit_rate"] > train_res["baseline_up_rate"] else "역추세(fade)"
    print(f"\n[train] 최적 threshold: vol_ratio>={vr}, |move|>={mv} -> {direction} 우위로 보임")
    print(f"  스파이크 {train_res['n_spikes']}/{train_res['n_total']}건, "
          f"순추세적중={train_res['follow_hit_rate']:.1f}%, 역추세적중={train_res['fade_hit_rate']:.1f}%, "
          f"베이스라인(전체상승비율)={train_res['baseline_up_rate']:.1f}%")

    test_res = evaluate(test, vr, mv)
    print(f"\n=== test: 같은 threshold로 검증(out-of-sample) ===")
    if test_res is None or test_res["n_spikes"] < 10:
        print(f"  표본 부족(n={0 if test_res is None else test_res['n_spikes']}) — 결론 내리기 어려움")
    else:
        print(f"  스파이크 {test_res['n_spikes']}/{test_res['n_total']}건, "
              f"순추세적중={test_res['follow_hit_rate']:.1f}%, 역추세적중={test_res['fade_hit_rate']:.1f}%, "
              f"베이스라인={test_res['baseline_up_rate']:.1f}%")
        train_edge = train_res["follow_hit_rate"] - train_res["baseline_up_rate"]
        test_edge = test_res["follow_hit_rate"] - test_res["baseline_up_rate"]
        replicated = (train_edge > 0) == (test_edge > 0) and abs(test_edge) > 2
        print(f"\n  train에서 발견한 우위가 test에서도 재현됨? -> {'예' if replicated else '아니오(과적합 의심)'}")


if __name__ == "__main__":
    asyncio.run(main())
