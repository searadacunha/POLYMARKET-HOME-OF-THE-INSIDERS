# Scope of the 25 November 2026 scores, and rights in the archived inputs

This page answers the 30 November 2026 review of pull request #115. It is not a README and does not change any README already on `main`.

## The 25 November scoring is historical and exploratory

The 100-point grid in `data/scorecard.json`, and the raw scores 80 then 90 for this repository, were written on 25 November 2026 as part of this note. They are a historical, exploratory reading of public competitor repositories against a grid defined in this note.

They are **not** the later frozen 28-category capability study (baseline / final / head snapshots; published head 5/8/12/3; threshold of 20 FIRST-robust categories). This note does not replace that study, does not change its weights, and does not rewrite any published verdict, including `NO_EDGE_VALIDATED`.

## Fan-out of a shared service address

The archived graph shows that `0xf70da97812cb96acdf810712aa562db8dfa3dbef` is the same address in the Inca flows and in the vsbtc service-funder table (6,409 counterparties with the service flag). That supports classifying the address as a service and weakens attribution of the funded accounts to one named customer. It does **not** establish common beneficial ownership of the specific accounts, and it does **not** refute common beneficial ownership either. The earlier wording « Un client unique : réfuté par ce fan-out » / « réfuté comme client unique » overclaimed and has been corrected in `FINAL_GLOBAL_ASSESSMENT.md` and `ORIGINAL_FINDINGS.md`. The table count of refuted hypotheses in the tested scope is therefore 5, not 6: the four items under « Réfuté, pour le périmètre testé » in `ORIGINAL_FINDINGS.md`, plus the finding that the dePortfolio page of 100 addresses is not the Inca list of 39. The fan-out is no longer counted as a refutation of common ownership.

A credit of 42,216.196194 USDC to the same Bybit deposit address remains strongly supported as a credit to the same exchange account, and remains undetermined as a single person.

## Rights in the inputs archived in this note

Author-written reports, code, tests, and derived audit counts in this folder follow the repository notices (`LICENSE` MIT for code; `LICENSE-CONTENT.md` CC BY-NC-ND 4.0 for narrative, once those notices apply on `main`). This page grants nothing extra on third-party material.

| Input | What was archived | Source | Redistribution |
|---|---|---|---|
| `data/inca_activity.json` | Activity rows (slimmed; no profile fields) for the five Inca accounts, from the public API | `https://data-api.polymarket.com/v2/activity` | Polymarket terms keep applying. This note does not grant a right to redistribute platform activity. Kept so the cash replay can be checked offline. |
| `data/same_cell.json`, `data/same_cell_summary.json` | Same-day buys of the same outcome (slimmed trade fields) for the 45 validation alerts | `https://data-api.polymarket.com/v2/trades` | Same restriction. The comparison itself was not in the frozen protocol and does not change `NO_EDGE_VALIDATED`. |
| `data/split_merge_rows.json` | Four public activity rows (three SPLIT, one MERGE) for `0x5bab5e3413de4031639ad81ea951275c01460b20` | `data-api.polymarket.com/v2/activity` | Same restriction. |
| `w47/snapshot/`, `w47/work/`, `w47/results/` | 2026-W47 capture of the existing weekly-funding collector (chain snapshots, HTTP work caches, derived tables) | the collector already in this repository, run on 25 November 2026 from commit `9c27933` | Work caches and snapshots may contain explorer or platform answers and public chain records. No new redistribution licence is claimed on third-party answers. Derived tables follow the repository data notice, for the author's contribution only. |
| `data/deportfolio_label_addresses.json` | 100 addresses from a community label page; usernames were not stored | `https://deportfolio.live/label/Polymarket%20Potential%20Insider`, retrieved 25 November 2026 | No redistribution licence was demonstrated. Cited and kept as evidence of what was read. Do not treat this file as a redistributable label set. |
| `data/dataset_row_counts.json` | Integer row counts only (`partial: false`); the trade parquet hive was not copied | Hugging Face size endpoint for `vgregoire/polymarket-users`, 25 November 2026. Dataset card: processed data CC BY 4.0 (cite Akey, Grégoire, Harvie and Martineau, 2026); fields that originate from the Polymarket API remain under the platform's terms | Only counts are stored here. The 23 GiB trade hive is not in git. |
| `data/vsbtc_score_audit.json` | Author-computed mismatch counts against the published vsbtc formula (7,784 rows checked). The vsbtc table itself is not copied into this note | vsbtc published scores / `onchain.py` formula, as already described in the reports | Audit counts are author-produced. This is not a vendor copy of their table. |
| `data/catalog.json`, `data/address_search.json` | Repository names and search metadata from `gh search repos` on 25 November 2026 | GitHub | Names and metadata, not copies of third-party repositories. Competitor README files were read and left out of git. |
| `data/publications.json`, `data/investigations.json` | Bibliographic records of what was read | the publications and in-repo investigations named there | The papers themselves are not re-deposited. |
| `flows.csv` of 6 November | Not re-copied in this note; the graph is recomputed from the file already committed in the Inca cross-check | existing investigation in this repository | Unchanged. |

Hop lists are not used in this note. Nothing from Hop is vendored.

## What was not done

No existing README on `main` was edited. The README of this note was left unchanged. No frozen benchmark file and no published verdict was rewritten.
