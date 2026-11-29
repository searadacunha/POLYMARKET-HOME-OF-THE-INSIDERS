# Provenance of the published data, and the terms of its sources

This page supports [`LICENSE-DATA.md`](../LICENSE-DATA.md). It says where the published data comes from, what the
terms of each upstream source say about keeping and redistributing it, and which tables hold material that belongs
to others. It is a record of what was read on the dates given, not legal advice.

## 1. Kinds of data in this repository

| Kind | Examples | Who holds rights | Licence here |
|---|---|---|---|
| Public blockchain records | transaction hashes, blocks, log positions, addresses, token identifiers, amounts, block times | nobody: facts | none needed |
| Values computed from blockchain records | transfers followed across hops and chains, counterparty classes, links, clusters, reconciliations | the author, to the extent a right exists | CC BY 4.0 |
| Annotations, statistical results, registries | labels, grades, evidence levels, tables of findings, test registries | the author | CC BY 4.0 |
| Schemas, manifests, hash lists, the catalogue | `datasets/catalog.json`, `data_manifest.json`, `EVIDENCE.md` tables | the author | CC BY 4.0 |
| Data obtained from the trading platform's interfaces, verbatim or transformed | activity rows, fills, positions, catalogue records, order books; tables computed from them | the platform's terms apply | not licensed here; the author's own contribution to a computed table is |
| Text and media of the trading platform | market titles, questions, slugs, outcome names, categories, tags, images | the platform | not licensed here |
| Verbatim answers of other services | bridge and swap services, block explorers | their terms apply | not licensed here |
| Profile fields and quoted posts | display names, handles, posts | their authors | not licensed here |
| Third-party labels, token lists, logos | registry labels, token metadata | their publishers | not licensed here |
| Quotations | reports, court documents, press | their authors | not licensed here |

## 2. What the terms of each source say

Read on 2026-11-29. Quotes are short fragments as returned by a page reader; the source page is the reference and
should be read before relying on a wording. "Not read" means the page could not be fetched that day.

| Source | Terms read (date on the page) | What they say about storing and redistributing | Quote |
|---|---|---|---|
| Polymarket | [Terms of Use](https://polymarket.com/tos) (effective 11 August 2026), section 4.2 and 5.1 | Automated extraction from the site, interfaces or features is listed as prohibited conduct. "Data" is defined to cover data reached through an API or on chain, raw, derived or aggregated; its use by, and its redistribution to, a capital-market professional or a market data distributor needs written agreement. The licence of section 5.1 is personal and non-sublicensable. No separate terms were found for the data, catalogue and order-book interfaces. | "whether in raw, derived, aggregated, or anonymized form (the “Data”)"; "or (ii) a market data distributor, in each case unless otherwise agreed to in writing by us" |
| Etherscan interfaces | [API Terms of Service](https://etherscan.io/apiterms) (updated 1 October 2026) | Archiving or mirroring the datasets and redistributing the answers in raw or similar form are listed as prohibited; the free plans are for personal and research use; attribution is required when data is displayed. The page does not name the explorers of other chains. | "Bulk-download, mirror, replicate or archive our datasets"; "in no event sell, license or redistribute API Content in raw or substantially similar form"; "Powered by Etherscan.io APIs" |
| Blockscout hosted explorers | [General terms](https://eaas.blockscout.com/terms-and-conditions) (December 2024) | Nothing found on the data returned by the public instances, nor a licence for the public tags. | none on data |
| Relay | not read (the terms page refused the request) | unknown | |
| ChangeNOW interface | [API terms](https://changenow.io/terms-of-use/changenow-api) (July 2025) | The licence is limited and non-sublicensable and is granted to let one's users use the service; nothing found on keeping the returned transaction status. | "non-exclusive, non-sublicensable, non-transferable basis, revocable and limited license" |
| Public Polygon and Ethereum nodes | [PublicNode](https://publicnode.com/terms), [dRPC](https://drpc.org/terms-of-use), [Tenderly](https://tenderly.co/terms-of-service), 1RPC | PublicNode states that blockchain data returned by its endpoints is not its content and may be used in one's own applications, not resold as a standalone product. The others are silent on returned data. | "Blockchain data returned by the Endpoints is not Service Content." |
| Solana nodes (public endpoint, Helius) | not read for the public endpoint; Helius general agreement only | unknown for returned data | |
| Label registries (Kleros, Open Labels Initiative) | code licences only (MIT) | No licence found for the label data itself. | |
| Token lists and logos (CoinGecko links inside archived token metadata) | [CoinGecko API terms](https://www.coingecko.com/en/api_terms) (September 2025) | Storing and redistributing data of that interface is restricted and attribution is required. The repository did not call that interface; the links appear inside answers of other services. | "you are not allowed to duplicate, reproduce, copy, store, derive from or translate any Data" |
| X | [Terms of Service](https://x.com/en/tos) (effective 9 October 2026) | Automated collection without written consent is prohibited; authors keep their rights in their posts. The developer terms were not read. | "You retain your rights to any Content" |

On raw blockchain data: facts are not protected by copyright (in United States law, *Feist v. Rural*, 499 U.S. 340:
"That there can be no valid copyright in facts is universally understood."). In the European Union the maker of a
database may hold a separate right where the obtaining, verification or presentation of its contents required a
substantial investment (Directive 96/9/EC, article 7). How that right applies to tables rebuilt from a public chain
was not researched.

## 3. Questions these terms raise for this repository

They are for the maintainer to decide; nothing in this page settles them.

1. **Data obtained from the platform's interfaces.** Most investigations read them (section 4), and the repository
   publishes archived answers and tables computed from them as evidence. The platform's definition of "Data"
   reaches derived data. `LICENSE-DATA.md` therefore grants nothing on that data and licenses only the author's own
   contribution to a table computed from it.
2. **Raw exports of explorer interfaces.** `investigations/changenow-outflows` and `investigations/hacks-parallel`
   publish raw exports of token transfers and internal transactions obtained from an explorer interface whose terms
   list archiving and redistribution in raw form as prohibited. The same facts can be read from public nodes.
   These files are tagged `not_reviewed` or carry no licence here; whether they stay published is a decision.
3. **Posts and handles.** The notes that reconcile public posts with chain records quote claims and handles. They are
   kept as quotations with their source; they are not licensed.

## 4. Sources named by each owner of tables

For each folder that owns catalogued tables: how its tables are tagged (section 5), and whether its scripts,
reports or manifests name a source of each family. A "yes" means at least one file of the folder names a host of
that family: it is an indication of what was read, not a proof, and an empty cell is not a proof of absence (a
table can be computed from data another folder collected).

| Owner | Tables: author / with third-party fields / not reviewed | Platform interfaces | Explorer interfaces | Public nodes | Relay | ChangeNOW | Solana nodes | X | Subgraph |
|---|---|---|---|---|---|---|---|---|---|
| `datasets` | 0 / 1 / 0 |  |  |  |  |  |  |  |  |
| `edge_research` | 5 / 1 / 1 |  |  |  |  |  |  |  |  |
| `investigations/ballon-dor-audit` | 1 / 0 / 0 | yes | yes | yes | yes |  | yes |  |  |
| `investigations/ballon-dor-census` | 7 / 10 / 2 | yes | yes | yes | yes |  | yes | yes |  |
| `investigations/ballon-dor-flow-trace` | 12 / 3 / 0 | yes | yes | yes | yes |  | yes |  |  |
| `investigations/ballon-dor-wallets` | 10 / 17 / 0 | yes | yes | yes | yes |  | yes | yes |  |
| `investigations/changenow-outflows` | 96 / 5 / 61 | yes | yes | yes |  |  |  |  |  |
| `investigations/changenow-polymarket` | 10 / 0 / 0 | yes | yes |  | yes |  | yes |  |  |
| `investigations/changenow-proof` | 9 / 5 / 0 |  | yes | yes |  | yes |  |  |  |
| `investigations/collective-exposure-falsification` | 2 / 3 / 0 | yes | yes |  |  |  |  |  |  |
| `investigations/collective-exposure-shifts` | 6 / 11 / 2 | yes |  |  |  |  |  |  | yes |
| `investigations/data-completion-20261123` | 12 / 3 / 2 | yes | yes | yes | yes |  |  |  | yes |
| `investigations/edge-polymarket` | 5 / 0 / 0 | yes | yes |  | yes |  |  |  |  |
| `investigations/followup-20261113` | 6 / 4 / 0 | yes |  | yes | yes |  | yes |  |  |
| `investigations/fresh-wallet-clusters` | 19 / 7 / 0 | yes |  | yes |  |  |  |  | yes |
| `investigations/hacks-parallel` | 76 / 1 / 0 | yes | yes | yes | yes |  |  | yes |  |
| `investigations/ledger-benchmark-20261128` | 4 / 0 / 0 | yes |  | yes |  |  |  |  |  |
| `investigations/maduro-iran` | 138 / 15 / 0 | yes | yes | yes | yes |  | yes |  | yes |
| `investigations/polysentinel` | 13 / 7 / 0 | yes |  | yes | yes | yes |  | yes |  |
| `investigations/weekly-funding-intelligence` | 2 / 0 / 0 | yes | yes | yes | yes |  |  |  |  |
| `research_notes/c1-c7-primary-anchors-2026-11-07` | 1 / 1 / 0 |  |  |  |  |  |  |  |  |
| `research_notes/c5-c7-recovery-overlaps-2026-11-07` | 1 / 1 / 0 |  |  |  |  |  |  | yes |  |
| `research_notes/cross-investigation-mechanisms-2026-11-20` | 0 / 1 / 0 |  |  |  |  |  |  |  |  |
| `research_notes/cross-investigation-relay-transfers-2026-11-20` | 3 / 2 / 0 |  |  | yes |  |  |  |  |  |
| `research_notes/early-detection-2026-11-13` | 6 / 9 / 0 | yes |  | yes |  |  |  |  |  |
| `research_notes/external-market-abuse-corpus-20261117` | 0 / 1 / 0 |  |  |  |  |  |  | yes |  |
| `research_notes/external-polymarket-cases-2026-11-07` | 1 / 1 / 0 |  |  |  |  |  |  | yes |  |
| `research_notes/f2020-bet-reconstruction-2026-11-22` | 2 / 3 / 0 | yes |  | yes |  |  |  |  |  |
| `research_notes/financial-links-replay-2026-11-07` | 10 / 3 / 0 | yes |  | yes | yes |  | yes |  |  |
| `research_notes/forensic-engine-2026-11-13` | 0 / 2 / 0 | yes |  | yes |  |  |  |  | yes |
| `research_notes/inca-bridged-exits-2026-11-06` | 2 / 0 / 0 | yes | yes | yes | yes |  | yes |  |  |
| `research_notes/inca-crosscheck-2026-11-06` | 3 / 0 / 0 | yes | yes | yes | yes |  |  |  |  |
| `research_notes/independent-forensic-audit-2026-11-08` | 2 / 1 / 0 |  |  | yes |  |  | yes |  |  |
| `research_notes/iran-cluster-e-network-2026-11-05` | 2 / 0 / 0 | yes | yes | yes | yes |  | yes |  |  |
| `research_notes/iran-exit-rarity-2026-11-06` | 1 / 0 / 0 | yes |  | yes | yes |  | yes |  |  |
| `research_notes/iran-pulser-cashy-crossmarket-2026-11-06` | 1 / 0 / 0 |  |  |  |  |  |  |  |  |
| `research_notes/iran-solana-beneficiary-2026-11-05` | 3 / 1 / 0 | yes | yes | yes | yes |  | yes |  |  |
| `research_notes/kpmg-election-integrity-2026-11-07` | 2 / 2 / 0 |  |  |  |  |  |  |  |  |
| `research_notes/nobel-funder-exit-2026-11-20` | 4 / 4 / 0 |  | yes |  |  |  |  |  |  |
| `research_notes/nobel-strict-replay-2026-11-20` | 1 / 4 / 0 | yes |  | yes |  |  |  |  |  |
| `research_notes/phase8-wallet-age-sensitivity-2026-11-20` | 1 / 0 / 0 |  |  |  |  |  |  |  |  |
| `research_notes/realtime-intelligence-2026-11-14` | 7 / 0 / 0 | yes | yes | yes |  |  |  |  | yes |
| `research_notes/toolkit-validation-20261129` | 2 / 0 / 0 | yes |  | yes |  |  |  |  |  |
| `research_notes/triagent-campaign` | 0 / 3 / 0 |  |  |  |  |  |  | yes |  |
| `research_notes/x-corpus-reconciliation-2026-11-06` | 0 / 1 / 0 |  |  |  |  |  |  | yes |  |
| `research_notes/x-history-2026-11-06` | 4 / 7 / 0 | yes | yes | yes | yes |  |  | yes |  |

Totals on 2026-11-29: 700 catalogued tables; 492 tagged `author` (403 MB), 140 `author_and_third_party_fields`
(131 MB), 68 `not_reviewed` (65 MB). 30 of the 46 owners name a platform interface, 20 an explorer interface.

## 5. How a table is tagged

`scripts/build_dataset_catalog.py` reads the column names of each table and compares them with a fixed list of
names that hold material written by others (market text and media, profile fields, quoted posts and claims, labels
of registries). A table with one of them is `author_and_third_party_fields` and lists those columns; a table with
none is `author`; a table whose column names could not be read is `not_reviewed`. The list errs on the side of the
third party: a column named `label` or `name` is treated as someone else's even when the author wrote it.

Limits of the tag: it looks at names, not at values, so a third-party text under an unusual column name is not
seen, and it cannot tell where a number came from. The archived inputs that are not tables (compressed JSON answers
under `sources/` folders) are not in the catalogue: they are covered by section 3 of `LICENSE-DATA.md` according to
their kind.
