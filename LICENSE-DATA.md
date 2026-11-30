# Data licence: CC BY 4.0 for what the author produced, nothing granted on what belongs to others

Copyright (c) 2026 Benjamin Da Cunha, for the original data of this repository.

This notice covers the data files of this repository: the tables listed in [`datasets/catalog.json`](datasets/catalog.json)
and the archived inputs and outputs under `investigations/`, `research_notes/`, `edge_research/` and `datasets/`. It
sits next to two other notices and replaces neither.

| What | Licence | Notice |
|---|---|---|
| Source code, tests, configuration | MIT | [`LICENSE`](LICENSE) |
| Written research: reports, analyses, figures | CC BY-NC-ND 4.0 | [`LICENSE-CONTENT.md`](LICENSE-CONTENT.md) |
| Data the author produced | CC BY 4.0 | this notice, section 1 |
| Public blockchain records | no right claimed | this notice, section 2 |
| Material and data that belong to others | not licensed here | this notice, section 3 |

## 1. Licensed under CC BY 4.0: what the author produced

To the extent the author holds copyright or database rights in them:

- the annotations written by the author: labels, notes, grades, evidence levels and tables of findings;
- the statistical results of the studies and their test registries;
- the values computed by the code of this repository from public blockchain records: transfers followed across
  hops and chains, classifications of counterparties, links and clusters, reconciliations;
- the schemas, manifests, lists of hashes and the catalogue;
- the selection and arrangement of each dataset.

These are offered under the **Creative Commons Attribution 4.0 International** licence.

- SPDX: `CC-BY-4.0`
- Licence text: https://creativecommons.org/licenses/by/4.0/legalcode
- Attribution: "Benjamin Da Cunha, Polymarket: Home of the Insiders,
  https://github.com/searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS, CC BY 4.0", with the commit or release used and a
  note of any change made. [`CITATION.cff`](CITATION.cff) gives the citation.

## 2. No licence needed: public blockchain records

Transaction hashes, block numbers, log positions, addresses, token identifiers, amounts and block times recorded on
public blockchains are facts. The author claims no right in them and this notice puts no condition on their reuse.

## 3. Not licensed here: what belongs to others, or was obtained under someone else's terms

The repository keeps the following as evidence, so that each finding can be checked against what was read. The
rights stay with their owners, the terms of each source keep applying, and this notice grants nothing on them:

- text and media of the trading platform: market titles, questions, descriptions, slugs, outcome names, categories,
  tags and images;
- data obtained from the interfaces of the trading platform (activity rows, fills, positions, catalogue records,
  order books), verbatim or transformed. A table computed from such data is licensed under section 1 for the
  author's own contribution only: the grant does not extend to the platform data it contains or restates, which
  remains subject to the platform's terms of use. Those terms restrict, among other things, redistributing the
  platform's data, raw or derived, to capital-market professionals and to market data distributors without its
  written agreement. A reuser who intends such a use must read them;
- verbatim answers of other third-party services: bridge and swap services, block explorers and their interfaces;
- public profile fields (display names, handles) and posts quoted from social networks;
- labels taken from third-party registries, token lists and logos;
- quotations from reports, court documents and the press.

Named sources that this notice does **not** license, and that this repository
does not present as redistributable:

- **Polymarket** (activity rows, fills, positions, catalogue records, order
  books, market titles and other platform text): the platform's terms of use
  keep applying; this notice does not grant a right to redistribute them.
- **Etherscan** and other block explorers: verbatim pages and API answers
  remain their owners'; this notice grants nothing on them.
- **Hop** (including lists such as `eliminatedSybilAttackers.csv`): cited and
  verified only, not vendored in this repository; no redistribution licence
  was demonstrated, so none is claimed.
- **Pendulum** material offered under CC BY-NC: it stays out of git.

For every table, `datasets/catalog.json` gives `rights` and `third_party_columns`:

- `author`: no column of the table holds material of the kinds listed above;
- `author_and_third_party_fields`: the table has such columns, named in `third_party_columns`; section 1 covers the
  other columns only;
- `not_reviewed`: the column names could not be read (binary files, lines without keys, raw exports). Nothing is
  licensed in these tables until they are reviewed.

The tag is computed from column names, so it cannot see where a number came from: whether a table rests on data
obtained from the platform's interfaces is stated by the report of the investigation that owns it, and
[`datasets/PROVENANCE.md`](datasets/PROVENANCE.md) lists the sources each investigation names and the terms of each
source as read on the date given there.

## 4. What this notice does not do

It gives no warranty: the data is provided as is. It does not certify that an investigation is right, does not
establish who controls a wallet, and does not authorise the use of a trademark. Some addresses may relate to natural
persons: a licence does not settle what data-protection law allows, and reuse remains the reuser's responsibility.
It waives no term of a third-party service and grants no right the author does not hold. Statutory exceptions
(quotation, research, text and data mining) are unaffected.
