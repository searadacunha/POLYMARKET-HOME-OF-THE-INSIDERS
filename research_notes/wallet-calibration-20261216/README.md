# Could common public events mimic copying?

**Yes in this stress test.** Shuffling similar BTC rounds flags same-second timing in 199 of 200 simulated pairs reacting independently to a shared public event. It also flags all 200 pairs with deliberate copying in half the rounds. The ability to detect copies in this experiment says little about the ability to identify their cause in actual fills.

Each pair buys once per wallet on the same side of each of 20 consecutive five-minute rounds. Times are integer seconds within UTC-aligned rounds. The exercise varies the process that generates those timestamps while keeping the observed set of shared rounds fixed.

- Uniform draws are independent over seconds 0 through 299 of each round.
- Last-minute draws are independent over seconds 240 through 299.
- A public event occurs at a fresh uniform second 0 through 297 of each round. Each wallet independently reacts 0, 1 or 2 seconds later with equal probability. Neither copies the other. The shared event creates statistical dependence despite independent delays.
- For the positive control the first wallet is uniform and the second copies its exact time on alternating rounds. The other ten purchases of the second wallet are independent uniform draws.

## Error rates in percent

The first three columns count false positives for copying. The fourth counts false negatives on the injected pattern. Each cell gives the percentage and its 95% Wilson interval over 200 synthetic pairs. Flags use an unadjusted per-pair threshold of 0.05. These rates are conditional on the specified generators. The archived multiple-comparison families and real-world prevalence are outside this experiment.

| Timing model | Uniform | Last minute | Public event | Ten copies |
|---|---:|---:|---:|---:|
| Independent rotations, upper bound | 90.5 (85.6–93.8) | 100 (98.1–100) | 100 (98.1–100) | 0 (0–1.9) |
| Common phase, day | 100 (98.1–100) | 100 (98.1–100) | 100 (98.1–100) | 0 (0–1.9) |
| Common phase, hour | 69 (62.3–75.0) | 100 (98.1–100) | 100 (98.1–100) | 0 (0–1.9) |
| Common phase, 15 minutes | 19.5 (14.6–25.5) | 96 (92.3–98.0) | 27.5 (21.8–34.1) | 81 (75.0–85.8) |
| Common phase, 5 minutes | 0.5 (0.1–2.8) | 15 (10.7–20.6) | 23.5 (18.2–29.8) | 97 (93.6–98.6) |
| Round shuffle, within 60 seconds | 3.5 (1.7–7.0) | 0 (0–1.9) | 100 (98.1–100) | 10 (6.6–14.9) |
| Round shuffle, same second | 0.5 (0.1–2.8) | 2 (0.8–5.0) | 99.5 (97.2–99.9) | 0 (0–1.9) |

All comparisons except the last use the 60-second outcome count. Each round shuffle uses 1,999 draws and the plus-one estimator. Daily and hourly phases allow times outside the contract. The five-minute phase preserves its interval but has very low sensitivity to the injected pattern. Round shuffling breaks the connection to round-specific public events. The independent bound applies to the mathematical rotation model alone. The discrepancy between the nominal level and the uniform case illustrates how far that model can be from independent trading within a five-minute contract.

These are deliberately simple synthetic examples. No classifier, causal attribution or trading rule has been validated.

## Reproduce

Keep this directory next to `wallet-timing-20261216`, which provides the timing functions and their tests. The Polymarket checkout supplies only its statistical helpers. No archive or API is used by this simulation. Python 3.12.16 was used. The base seed is 1447901. Each pair gets separate generation and permutation seeds.

```sh
PM=/path/to/POLYMARKET-HOME-OF-THE-INSIDERS
python3 -B test_stress.py
python3 -B stress.py --repo "$PM" | cmp - results.json
```
