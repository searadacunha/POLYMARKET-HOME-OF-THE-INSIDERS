# Behavioral reconstruction — recurring execution across Polymarket accounts

**Research snapshot submitted 26 December 2026.** Original analysis completed 25 December; source commit `a3f7cbcfba82cb207c1e76de03136738e358b886`.

- [Full report (French)](REPORT.fr.md)
- [Replay script](rejouer.py) and [input/output fingerprint manifest](manifest.json)
- [Derived tables and console output](results/)

## Findings and scope

The historical replay identifies a 21-address group using recurring execution on the same contract across multiple days. One address outside the historical G38 is a candidate for behavioral association. The record supports coordinated execution as a hypothesis. A shared operator, common capital, or privileged information has not been established. A distinct comparison group took the opposite side. The two archived trade representations expose materially different participant-level activity and must not be added as independent trades.

The cutoffs, case, and window lengths were selected retrospectively. The analysis is exploratory and has no independent event-level validation or verified executable net return. The standing `NO_EDGE_VALIDATED` conclusion remains unchanged. See the report for the counterexamples, execution limitations and distinction between settlement and order submission times.

## Reproduce

From the repository root, create a Python environment with pandas 2.2.3, numpy 2.3.5 and pyarrow 25.0.1. Run:

```bash
python3 research_notes/behavioral-execution-2026-12-25/verify.py
python3 research_notes/behavioral-execution-2026-12-25/verify.py --replay
```

The first command verifies the pinned input files, original script and all archived output bytes (after decompression where applicable). The second runs the original replay in an isolated temporary output directory and compares the generated CSV and console output byte for byte. It does not modify the source datasets or archived results. Large tables are losslessly gzip-compressed in `results/`. The report and replay script are preserved from the original study.
