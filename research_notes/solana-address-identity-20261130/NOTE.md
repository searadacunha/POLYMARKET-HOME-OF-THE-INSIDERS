# Solana Base58 identity: audit of `.lower()` / `casefold` on addresses

`phi_forensics.identity.identity()` is the canonical form for joins and set membership: 0x-hex (prefix `0x` or `0X`) is lowercased; Base58 is left unchanged. Two Solana addresses that differ only by case must not merge. EVM addresses still merge across case, including short fixtures such as `0xd0` / `0xD0`.

## Fixed (would have changed classification or joins)

| path | what | why fixed |
| --- | --- | --- |
| `phi_forensics/identity.py` | new leaf helper | no package imports, so `funding` → `cluster` → `identity` cannot cycle with `addresses` |
| `phi_forensics/addresses.py` | `fan_in`, `_own`, `_gas_payers`, `features`, `classify`, `exclude_contracts` | destination keys, sender counts and collector lookups were all `.lower()`, so two Base58 addresses that differ only by case collapsed; that can change `senders`, `recipients` and kind |
| `phi_forensics/cluster.py` | `links`, `clusters`, `partition`; classes and `population_fanout` keys | the same collapse would join or split wallets and change FINANCIAL / CONTROL grades |
| `phi_forensics/viz.py` | from/to, wallet, link a/b, via, members, start, counterparty, tx ids, and token keys | graph joins would merge distinct Base58 addresses or signatures; a Solana mint used as a graph token key stays case-sensitive (`identity`); 0x-hex token contracts and txs are still lowercased |
| `research_notes/toolkit-validation-20261129/deposit_addresses/verify.py` | `collects` keys | was `address.lower()` “because fan_in lowercases”, which is the same bug; keys now use `identity`. The frozen `comparison.csv` typography is still lowercased in `line()` (`table_addr` + sort of gas payers) so kinds, counts and the published table stay a byte-identical rebuild. `results.json` was already identical. Frozen files were not rewritten. |

`_collected` no longer has a lowercase fallback. A missing mixed-case Base58 key does not inherit the fan-in of a lowercase lookalike. Exact keys still resolve. 0x-hex keys still match across case because `identity` lowercases them. A historical archive that lowercased Base58 typography is not repaired by a join: that loss stays on the archive.

## Frozen `comparison.csv` typography (not rewritten)

`research_notes/toolkit-validation-20261129/deposit_addresses/verify.py` still lowercases destination, gas-payer and rule typography in `line()` / `table_addr` so the published `comparison.csv` and `results.json` stay a byte-identical rebuild. That helper is typography of the archive, not a live identity join. Cost of keeping the frozen file: a reader of the table cannot recover original Base58 case. Cost of rewriting it: the published hashes and the CI lock would change, which this work refuses. The live `classify` / `fan_in` API already preserves case.

## Left (would not change Solana classification or joins, or is out of scope)

| path | what | why left |
| --- | --- | --- |
| `phi_forensics/funding.py` | `address.lower()`, `wallet.lower()`, trading tx hashes | Polygon collateral flows only (`sources.transfers` of official stables, `registry`, `account_kind`). `sources._address` rejects anything that is not 0x-hex. Not a Base58 join. |

| `phi_forensics/registry.py` | protocol / known addresses lowercased | EVM registry |
| `phi_forensics/sources.py` | proxy wallets, condition ids, log `address`, ERC-20/1155 topics | Polygon / catalogue, 0x-hex |
| `phi_forensics/ledger.py`, `market.py`, `behaviour.py`, `compare.py` | tx hash and Polymarket wallet / condition lowercasing | EVM trading rows |
| `phi_forensics/evidence.py` | receipt logs, `tx.lower()`, ERC-20 claim from/to/token | Polygon receipt checks |
| `phi_forensics/mcp/server.py`, `cli` (no address `.lower()` hits in cli) | `wallet.lower()` for the Polymarket API | EVM proxy wallets |
| `phi_forensics/archive.py` | case-insensitive text and condition search | not Solana address joins |
| `investigations/changenow-*/sources/tools/*.py` and similar parsers | `.lower()` on `from`/`to` | Ethereum / BSC hex |
| `monitoring/**` | Polygon logs and wallets | EVM |
| `investigations/ledger-benchmark-20261128/sources/code/pkg/` | pinned copy of the package | frozen; not touched |

Regression tests: EVM still merges `0xa0` / `0xA0`; Solana case-variants do not merge in `fan_in` / `classify` / `cluster.links`; a missing mixed-case Base58 collects key does not inherit a lowercase lookalike's fan-in; Solana mints that differ only by case stay distinct graph token keys; every Solana address in `research_notes/iran-solana-beneficiary-2026-11-05/labels.csv` round-trips through `identity()`.
