# Independent labelled sources that could validate C13 and C20

C13 is "Anomaly detection" (C13d asks for a measured false-positive rate or precision on labelled or negative-control data). C20 is "False-positive control" (C20b measured FP rate or precision on a defined population; C20c rules against known FP mechanisms such as shared services). The scientific gap recorded on 2026-11-29 is the lack of an independent labelled set for a **named** hypothesis (coordination, common control, or a named false-positive class). This note lists public, citable candidates. **No labels were created. No dataset whose licence forbids it was downloaded or vendored.**

Recorded 2026-11-30 08:30:08 WET (Europe/Lisbon).

## 1. Hop Protocol eliminated-sybil list (best current candidate)

- **Name:** Hop Airdrop eliminated Sybil attackers, plus the issue reports that named groups.
- **URLs:** https://github.com/hop-protocol/hop-airdrop — in particular `src/data/eliminatedSybilAttackers.csv`; Sybil Attacker Report issues on the same repository.
- **What the labels actually are:** addresses (and, in issues, groups) **excluded from a 2022 Hop airdrop** as alleged Sybil attackers. Some reports are self-reports with signatures; the README says methodology that might eliminate legitimate users is refused. The label is "eliminated from this airdrop as Sybil", not "these wallets share a key" and not "these wallets coordinated a prediction-market trade".
- **Named hypothesis:** closest public match for **common control / coordinated farming** (C13d labelled precision; C20c named FP class if contrasted with shared-service intermediaries). It is **not** a prediction-market label and must not be stretched into market-outcome truth.
- **Licence / ToS:** the public repository does **not** state a licence in the material reviewed today (no LICENSE file cited on the landing README). Until a licence is confirmed, the list can be **cited and verified by anyone who can read the public GitHub files**; it must **not** be vendored into this repository.
- **Archive vs verify-with-access:** public raw files; archiving is deferred until the licence is clear.
- **Pre-exists our detector:** yes (Hop airdrop process, 2022).
- **Usable?** Yes as a *candidate* for an out-of-domain labelled check of coordination-style or named-FP rules, after a licence check, and only with the label meaning stated above. Not usable as confirmatory C13d/C20d evidence on Polymarket.

## 2. Hugging Face pack derived from Hop (same labels, extra features)

- **Name:** `enes0o0/cross-chain-sybil-detection`
- **URL:** https://huggingface.co/datasets/enes0o0/cross-chain-sybil-detection
- **Labels:** binary `is_sybil_attacker` on 196,477 wallets; the card says ground truth comes from the Hop airdrop campaign, plus later clustering / temporal / funding checks.
- **Hypothesis:** same as (1), with engineered co-temporal and funding-graph features already in the table.
- **Licence:** the card as fetched on 2026-11-30 did not display a clear dataset licence in the extracted text. Do not vendor until the licence is explicit.
- **Pre-exists our detector:** the Hop labels do; the 2026 feature pack is a later derivation.
- **Usable?** Only as a convenience packaging of (1). **Caution:** its co-temporal and funding-graph features may overlap features a detector already uses; an evaluation that reused those features as labels or as inputs would not be independent.

## 3. LayerZero community sybil-report list

- **Name:** LayerZero `initialList.txt` / `LayerZero-Labs/sybil-report`.
- **URL:** https://github.com/LayerZero-Labs/sybil-report (commonly cited as `initialList.txt`).
- **Labels:** addresses **reported** during a public bounty, then (separately) reviewed by LayerZero. Contemporary coverage (Odaily / BlockBeats, 2024) quotes the project saying a report is not itself a confirmed Sybil: many reports were spam or lacked methodology.
- **Hypothesis:** intended as Sybil/common-control, but the public "reported" list is not a clean true/false set.
- **Licence:** not established for this data repo today. LayerZero software often uses a non-open "LayerZero Business License"; that is not automatically the licence of the report list. Do not vendor.
- **Pre-exists our detector:** yes (2024 airdrop).
- **Usable?** Not as a primary labelled set without a confirmed, post-review list and a clear licence. Useful only as a pointer to a process, not as ground truth.

## 4. BAB airdrop Sybil addresses (academic paper, 2025)

- **Name:** labels described in "Detecting Sybil Addresses in Blockchain Airdrops" (arXiv:2505.09313): 193,701 addresses, 23,240 confirmed Sybils, Jan 2023–May 2024, from the Binance Account Bound airdrop, after manual review and appeal.
- **URL:** https://arxiv.org/abs/2505.09313
- **Labels:** "confirmed Sybil" after reward reclaim and a failed or absent appeal — still an airdrop-exclusion label, with Arkham used in cleaning.
- **Licence:** the paper describes the collection; a redistributable, licensed file is not identified here. Do not vendor.
- **Archive:** likely **verify only if one already has access** to the authors' release, unless they publish a licence later.
- **Pre-exists our detector:** the event does; the paper is 2025.
- **Usable?** A real candidate if the authors release the address list under a clear licence. Not usable until then.

## 5. Elliptic / Elliptic++ (licit vs illicit Bitcoin)

- **Name:** Elliptic transaction set and Elliptic++ wallets.
- **URLs:** https://github.com/git-disl/EllipticPlusPlus ; Kaggle Elliptic set; Elmougy & Liu, KDD 2023 (doi:10.1145/3580305.3599803).
- **Labels:** licit / illicit / unknown on Bitcoin transactions (investigator attribution) and, in Elliptic++, addresses derived from contact with illicit transactions. **Not** coordination, **not** common control, **not** a named prediction-market FP class.
- **Licence:** the Elliptic++ repository, as reviewed, does not state a clear dataset licence; third parties note that the licit/illicit labels belong to Elliptic and should not be redistributed casually (e.g. Leakage-Resistant-Elliptic_pp redistributes recomputed features under CC BY 4.0 and explicitly does **not** redistribute the labels).
- **Pre-exists our detector:** yes (2019/2023).
- **Usable?** **No** for C13d/C20d as currently gapped: wrong label semantics, and redistribution is restricted. Do not vendor.

## 6. On-chain common-control proofs the detector already uses

Public Safe / smart-wallet owner keys on Polygon are independently verifiable and pre-exist the detector. They are **already a feature** of `cluster.links` (`SAME_OWNER_KEY` / `COMMON_CONTROL_DEMONSTRATED`). They cannot be used as an independent labelled validation of that same feature.

## 7. Court and regulator dockets

CFTC, OFAC, and similar public dockets name **persons or entities**, sometimes with a few addresses in an exhibit. They are citable, usually public-domain or official-public, and they pre-exist the detector. They almost never provide a wallet-level labelled set for coordination vs shared-service vs copy-trade on a defined population. No specific docket found today was rich enough to be a C13d/C20d set without inventing a mapping from "this entity was sanctioned" to "these wallets coordinated". Not used.

## Preference

Document (1), the Hop eliminated-sybil list, as the real candidate, with its licence still to be confirmed before any archive, and with its label meaning left unstretched. Do not substitute market outcomes or synthetic rings.
