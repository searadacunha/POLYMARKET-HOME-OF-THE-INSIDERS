# Replication on other wallets from the same benchmark

The same-second anomaly seen in the initial comparison did not recur at the adjusted 5% threshold on the remaining eligible wallet pairs. The 60-second results depend strongly on the clock used to randomize purchases. Seven of the 17 pairs permit any BTC round shuffling. The other ten have no power for this test.

## Selection

Use the same 91 digest-verified published activity archives as the capped analysis in the sibling directory `wallet-timing-20261216`. Remove all 46 wallets from its 84 pairs before forming any new pair. Among the remaining 45, 14 wallets form 17 pairs with a common purchased outcome. There is no activity row cap in this second comparison. No pair involving a discovery wallet is eligible.

These wallets are disjoint from the initial set. Some dates or outcomes may still overlap. Of the 34,270 markets bought by the 14 accounts, 1,490 were also bought by at least one of the first 46. The wallets belong to the same payment-route cohort, and some appear in more than one pair. This is a retrospective check of sensitivity to the wallet sample. The earlier published analysis already included uncapped time-shifted controls. No future period was reserved.

## Results

The same transaction exclusions and cash checks leave 554 common pair-outcomes, of which 192 show purchases within 60 seconds and seven in the same recorded second. Excluding entire outcomes touched by a shared purchase transaction leaves 553 pair-outcomes.

For the 60-second statistic, correct across the 17 pairs separately per timing model. All four common phases use one phase for all purchases of one wallet, each confined to its own UTC bucket. The model descriptions and assumptions in `wallet-timing-20261216/README.md` apply.

| Timing model | Raw ≤ 0.05 | Holm ≤ 0.05 | Smallest adjusted value |
|---|---:|---:|---:|
| Upper bound under independent rotations | 6 | 5 | 2.70 × 10⁻¹⁸ |
| Common phase within each UTC day | 9 | 8 | 0.01456 |
| Common phase within each UTC hour | 4 | 0 | 0.34944 |
| Common phase within each 15 minutes | 0 | 0 | 1 |
| Common phase within each 5 minutes | 0 | 0 | 1 |

The BTC round comparison keeps its two endpoints and two exclusions. Use 49,999 draws with the seed sequence continuing after the 84 discovery pairs, in sorted pair order. Across 68 tests, no adjusted p-value clears 5%. The smallest Holm value is 0.94248 at the same second and 1 at 60 seconds under either exclusion. These conditional results cannot be interpreted as measured sensitivity or specificity for actual coordination. There is no verified coordination label, return analysis or identity inference.

## Run offline

Keep `wallet-replication-20261216` and `wallet-timing-20261216` side by side. From this directory use Python 3.12.16 and the same Polymarket checkout as in the main sensitivity check.

```sh
PM=/path/to/POLYMARKET-HOME-OF-THE-INSIDERS
python3 -B test_holdout.py
python3 -B holdout.py --repo "$PM" | cmp - results.json
```
