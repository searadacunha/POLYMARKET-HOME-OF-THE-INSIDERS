# README restore, 2026-11-30

Owner policy: existing READMEs may only receive spelling or grammar fixes. The
review published on PR #124 (GitHub review 6109688824, commit `989d933`,
2026-11-30 09:31:40Z) asked that the two existing README blobs be restored from
current `main`, with any useful new technical explanations moved out.

## What was restored

| path | on `origin/main` | action |
| --- | --- | --- |
| `README.md` (root, owner-protected) | already byte-identical | not touched |
| `phi_forensics/README.md` | existed; branch had added a "How it was checked" section | restored from `origin/main` |
| `investigations/ledger-benchmark-20261128/README.md` | existed; branch had added verdict-limits, how-to-reproduce and coverage prose | restored from `origin/main` |

## Where the moved text lives

- The "How it was checked" section of `phi_forensics/README.md` did not add a
  new result. The same measurements, verdicts (`NO_EDGE_VALIDATED`,
  `REFERENCE_CLAIM_NOT_SUPPORTED`) and re-check commands are already in
  `docs/benchmarks.md`. No second copy was written.
- The ledger-benchmark README additions are in
  `investigations/ledger-benchmark-20261128/HOWTO_RECHECK.md`. Frozen evidence
  files were not edited.

## What was left in place

New READMEs that did not exist on `main` (the capability study and the
2026-11-29 toolkit-validation notes) are not "existing READMEs" and were not
removed. `docs/architecture.md` is not a README; the one-line description of
`phi_forensics/identity.py` added in `989d933` stays there.

The publication guard (`scripts/check_publication.py`) is unchanged: a change
to the owner root README still fails the publication check.
