## followup-20261113: Nobel 2025 common funder (case C7) and Ballon d'Or keys on Base, Arbitrum and Optimism

New investigation folder `investigations/followup-20261113/` only. README, `MASTER_REPORT.md`, `INVENTORY.md` and other investigations are untouched.

### What it adds

- **C7, the alleged ~$250k distributor:** the owner key of the 6741 Safe sends 372,521.54 USDC to eight Polymarket accounts between 2025-10-09 22:40:19 and 2025-10-10 03:30:43 UTC: the six handles of the C7 roster (6741, fmaduro, trumpdeservesit, aenews0, madurowilllose, dirtycup) and two accounts not on it (striketheboats, pinkuniforms). All 16 Relay withdrawals of these accounts go back to that key (15) or to the 6741 proxy (1). CONFIRMED.
- **aenews0** is the proxy `0x4bac00c61a02275d681f3857cdc5ae315f1f7075` (public profile name). SUPPORTED.
- Each profile was created 45 s to 6 min before its first funding (6741: 74 min). SUPPORTED (platform timestamp).
- **Capital:** 57.333146 ETH from `0x3e2c6d068fc6958684e836998285e3a836dbd96f` (active since 2021), swapped to USDC and bridged through Across. CONFIRMED.
- **Timing:** seven of the eight accounts first bought Machado Yes after the public repricing (0.037 at 22:30, 0.390 at 23:00 UTC); 6741 bought at 22:42:57 at 0.048. A single operator and inside information are not demonstrated.
- **Ballon d'Or:** no direct transfer and no shared counterparty between the eleven case files on Base, Arbitrum or Optimism (REFUTED); a ChangeNOW payout recorded as funding of `0x3eaef6d5…` is a self round trip (SUPPORTED); one unresolved gas-advance observation.

### Relation to existing material

The C7 notes on `main` (`research_notes/c5-c7-recovery-overlaps-2026-11-07/REPORT.md`, `research_notes/c1-c7-primary-anchors-2026-11-07/REPORT.md`) say the distributor has no address and aenews0 no proxy. The branch `research/global-insider-forensics-20261102` (commit `34ff284`) already held the funder as the owner key of 6741 in machine-generated tables. This folder connects those data to C7, verifies them and adds the handle mappings, the creation sequence, the withdrawal loop and the timing. See the `Contradictions` section of `FINDINGS.md`.

### Verification

Every transaction of the findings was replayed through public JSON-RPC nodes (not Blockscout) by an independent review; a second review tried to refute the interpretation (the wording follows its corrections); a third checked novelty against this repository.

### Checks run on the candidate

- `scripts/check_publication.py --target main --candidate HEAD --base-ref origin/main`: OK (14 protected files).
- `scripts/test_phi.py`, `scripts/test_integrity_regressions.py`, `scripts/test_publication.py`, `scripts/validate_evidence.py` (0 errors), `research_notes/relay-followup-2026-11-04/verify.py`: OK.
- `scripts/build_master_report.py --check`: reports `MASTER_REPORT.md` and `INVENTORY.md` as stale, as expected for a new investigation folder; CONTRIBUTING reserves their regeneration to the central session after the merge.

### Not included

Follow-ups on the Iran leads (L13, L14, L16) were started but not completed or verified; nothing from them is in this folder.

### Not published

Raw API responses (their URLs, SHA-256 and fetch times are in `sources/data/raw_response_index.csv`); no profile field other than the public handle and the profile creation time.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
