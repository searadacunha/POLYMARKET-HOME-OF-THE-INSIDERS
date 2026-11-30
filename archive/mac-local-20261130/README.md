# Mac local working trees, 2026-11-30

These are unpublished files from local Mac checkouts of this repository, preserved on 2026-11-30. Each file was compared with `main` at `a3f7cbcfba82cb207c1e76de03136738e358b886` by git blob SHA (exact content). This directory is a side archive of copies that were not placed at their original path. It is not a claim of a new validated edge, and it does not replace any file already on `main`.

## Why a file is here

- The same path already exists on `main` with different bytes. The `main` file is unchanged.
- The file is a `.backup-*` snapshot or a `.bak` test. Those are reproducibility snapshots. When a non-backup copy of the same ChangeNOW report was also present, that copy was added at the live `reports/changenow/` path and the snapshot was kept only here.
- Two Mac checkouts had different bytes for one relative path. One copy was added at the live path (the checkout that owned that tree). The other copy is here.
- `investigations/followup-verification-20261104/` is a partial extract. Its manifest lists imported sources that were not in the unique set, and `sources/STATUS.md` does not match the manifest hash. Placing it under `investigations/` makes `scripts/validate_evidence.py` fail, so the ten files are kept here and not published as an investigation.
- Fourteen monitoring tests from the reconcile checkout call engine entry points that are not in the current `monitoring/phi_engine` (`quarantine`, `replay_quarantine`, `reconcile_alert_file`). `unittest discover` in `monitoring/tests/` would fail, so those modules are kept here.

Open pull-request heads #114, #115, #116, #120, #125 and #128 were compared the same way. No live path added by this preservation was already present on those heads. Five files in `PHI-collective-exposure-shifts/` are byte-identical to the version #116 proposes at the same path; they stay here because they differ from `main`. Other files here differ from the open pull-request version of the same path and were not used to overwrite it.

## Redaction

Four `refus_garde.jsonl` logs still contained the home-directory token `benjamindacunha` inside local scratch paths of the form `/private/tmp/claude-501/-Users-benjamindacunha/...`. That token was replaced with `$HOME` before commit. No other preserved file was edited. A scan of the placed files found no remaining `/Users/benjamindacunha`, private key, or token prefix.

## Counts

| Placement | Files |
|---|---|
| Added at the original path (absent from `main`) | 208 |
| Archived because the path differs on `main` | 55 |
| Archived `.backup-*` / `.bak` snapshots | 12 |
| Archived alternate copy of a colliding path | 2 |
| Archived partial follow-up extract (not a live investigation) | 10 |
| Archived monitoring tests that do not match the current engine | 14 |

Sources: `Polymarket-Home-of-the-Insiders`, `Polymarket-changenow-weekly-20261114`, `Polymarket-reconcile-20261114`, `Polymarket-realtime-intel-20261114`, `PHI-collective-exposure-shifts`, and the small `phi-work_*` worktrees.
