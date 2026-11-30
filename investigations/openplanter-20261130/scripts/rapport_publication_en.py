"""Écrit le rapport anglais publiable (publication/followup-20261113/reports/FOLLOWUP_REPORT.md).

Tableaux générés depuis publication/followup-20261113/data/ (aucun identifiant retapé), texte fixe en anglais.
Sections supplémentaires (pistes Iran) : fichiers publication/followup-20261113/reports/sections/*.md, ajoutés à la fin.

Usage : python3 scripts/rapport_publication_en.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "publication" / "followup-20261113"
D = OUT / "data"


def rows(name: str) -> list[dict]:
    return list(csv.DictReader((D / name).open()))


def fmt(x: str | float) -> str:
    return f"{float(x):,.2f}"


def main() -> None:
    acc, fun, rel = rows("nobel_accounts.csv"), rows("nobel_funding_transfers.csv"), rows("nobel_relay_withdrawals.csv")
    owners = rows("owner_keys_activity.csv")
    fund = next(a["safe_owner"] for a in acc if a["owner_is_funder"] == "True")
    ud = json.loads((D / "funder_upstream_downstream.json").read_text())
    treasury = next(e["to"] for e in ud["exits"] if "across" not in e)
    l2 = json.loads((D / "ballon_l2_summary.json").read_text())
    edges = rows("ballon_l2_edges.csv")
    t_acc = "\n".join(
        f"| {a['handle']}{' (C7 roster)' if a['in_c7_public_roster'] == 'True' else ''} | `{a['proxy']}` | "
        f"{'**the funder**' if a['owner_is_funder'] == 'True' else '`' + a['safe_owner'] + '`'} | {a['profile_created_utc'][:19]} | "
        f"{a['first_funding_utc'][:19]} | {fmt(a['funded_usdc'])} | {a['first_machado_buy_utc'][:19]} at {float(a['first_machado_buy_price']):.3f} | "
        f"{fmt(a['nobel_buy_cost_before_0900_utc'])} | {fmt(a['redeemed_usdc'])} |" for a in acc)
    t_fun = "\n".join(f"| {f['utc'][:19]} | {f['handle']} | {fmt(f['usdc'])} | `{f['tx']}` |" for f in fun)
    t_rel = "\n".join(
        f"| {r['created_utc'][:19]} | {r['handle']} | {'funder' if r['recipient_is_funder'] == 'True' else 'group account `' + r['recipient'] + '`'} | "
        f"{fmt(r['usdc'])} | `{r['relay_request_id']}` | `{r['in_tx']}` |" for r in sorted(rel, key=lambda r: r["created_utc"]))
    tot_fund = sum(float(f["usdc"]) for f in fun)
    tot_back = sum(float(r["usdc"]) for r in rel if r["recipient_is_funder"] == "True")
    eth = rows("funder_and_source_ethereum_flows.csv")
    t_eth = "\n".join(f"| {e['utc'][:19]} | `{e['from']}` | `{e['to']}` | {float(e['amount']):,.6f} {e['asset']} | `{e['tx']}` |" for e in eth)
    rtp = rows("ballon_changenow_roundtrip.csv")
    t_rt = "\n".join(f"| {e['chain']} | {e['utc'][:19]} | `{e['from']}` | `{e['to']}` | {float(e['amount']):.8g} ETH | `{e['tx']}` |" for e in rtp)
    t_edges = "\n".join(f"| {e['chain']} | {e['timestamp'][:19]} | `{e['from']}` | `{e['to']}` | {float(e['amount']):.8g} {e['asset']} | `{e['tx']}` |"
                        for e in sorted(edges, key=lambda e: (e["chain"], e["timestamp"])))
    text = f"""# Follow-up of 12-13 November 2026: the Nobel 2025 distributor (C7) and the Ballon d'Or accounts on Base, Arbitrum and Optimism

Data read on 12 November 2026 from public, keyless sources (Blockscout API v2, public JSON-RPC nodes, Relay requests API v2,
Polymarket gamma public profiles and data-api v2, Polymarket CLOB price history, Across deposit status). An address is not a
person. These accounts are subjects of investigation, not demonstrated insiders. Raw responses are not published; their URLs,
SHA-256 and fetch times are listed in `data/raw_response_index.csv`. Collectors: `tools/`.

## 1. Nobel Peace Prize 2025 (case C7): one key funds eight accounts and receives all their withdrawals

### Summary

- The Gnosis Safe of the account **6741** has a single owner, `{fund}` (the funder below; threshold 1), already at the block of
  the first transfer, before the announcement.
- Between 2025-10-09 22:40:19 and 2025-10-10 03:30:43 UTC that key sends **{tot_fund:,.2f} USDC** (native Polygon USDC) in
  {len(fun)} transfers to **eight** Polymarket accounts: the six handles of the public C7 roster (6741, fmaduro, trumpdeservesit,
  aenews0, madurowilllose, dirtycup) and two accounts not on it (striketheboats, pinkuniforms).
- The public profile named **aenews0** is the proxy `0x4bac00c61a02275d681f3857cdc5ae315f1f7075` (the C7 notes on `main` list
  aenews0 without a proxy).
- Each profile was created 45 seconds to 6 minutes before its first funding (6741: 74 minutes).
- All {len(rel)} Relay withdrawal requests of the eight accounts went to the funder ({sum(1 for r in rel if r['recipient_is_funder'] == 'True')},
  {tot_back:,.2f} USDC) or to the 6741 proxy (1). On Polygon the funder's USDC inflows equal its outflows to the cent; its
  remaining balance (0.00001 USDC) is exactly the difference.
- **Not demonstrated:** that one person controls the eight accounts (seven Safes have distinct owner keys that never transacted
  on-chain), and inside information (seven accounts first bought after the public repricing, see section 1.5).

### 1.1 The eight accounts

| Handle | Polymarket proxy | Safe owner | Profile created (UTC) | First funding (UTC) | Funded USDC | First Machado buy (UTC) | Nobel buys before 09:00 UTC | Redeemed |
|---|---|---|---|---|---|---|---|---|
{t_acc}

Owner keys of the seven other Safes: no transaction on Polygon or Ethereum (`data/owner_keys_activity.csv`).

### 1.2 The {len(fun)} funding transfers (Polygon, USDC `0x3c499c542cef5e3811e1192ce70d8cc03d5c3359`)

| UTC | To | USDC | Transaction |
|---|---|---|---|
{t_fun}

### 1.3 The {len(rel)} withdrawals (Relay requests, all successful)

| Created (UTC) | Account | Recipient | USDC | Relay request | Input transaction |
|---|---|---|---|---|---|
{t_rel}

The recipient of a withdrawal is part of the Safe `execTransaction` signed by the account owner; the relayer only submits it
(checked on one request; the Relay API allows about one call per minute).

### 1.4 Capital origin and exits

- 2025-10-09 22:11-22:12 UTC, Ethereum: `0x3e2c6d068fc6958684e836998285e3a836dbd96f` (active since 2021-02-05, first ETH from a
  Binance hot wallet on 2021-02-10) sells 6.2178 stETH and hands 1.8368 WBTC to a UniswapX solver; its ETH balance rises from
  6.32 to 57.33 ETH. At 22:13:47 and 22:18:23 it sends 0.022929 and 57.333146 ETH to the funder.
- 22:20:59: the funder swaps 57.3 ETH for 249,677.38 USDC; 22:23:35: Across deposit 3253263 to Polygon, filled by
  `{ud['capital_polygon_receipt']['tx']}` ({fmt(ud['capital_polygon_receipt']['amount'])} USDC paid by an Across relayer).
- 22:26:39, Polygon: the funder's first 183.95 POL, from `0x71d4249079684479f2651745fa2fcd79c9b45f53` (Blockscout tag
  "FixedFloat 3", single source).
- After the announcement the funder sends 330,191.06 USDC (Polygon), then 39,983.21 USDC and 6.950374 ETH (Ethereum) to
  `{treasury}`; 70,000 USDC go through Across to the funder's own address on Ethereum. On 2026-04-15 that treasury sends
  165,093.03 and 164,927.94 USDC to the Relay depository.

Ethereum legs of the funder and of its source (`data/funder_and_source_ethereum_flows.csv`, official tokens and ETH only):

| UTC | From | To | Amount | Transaction |
|---|---|---|---|---|
{t_eth}

### 1.5 Timing against the price

Machado "Yes" (`data/machado_yes_price_history.json`, 5-minute points): 0.035-0.037 until 22:30 UTC on 2025-10-09, 0.075 at
22:45, 0.390 at 23:00, 0.652 at 23:30, 0.728 at 00:00, between 0.36 and 0.73 during the night. 6741 first buys at 22:42:57 at
0.048, two minutes after its funding: its purchases are part of the move. The seven other accounts first buy between 00:44:43
and 03:29:19 UTC at 0.34 to 0.68, after the public repricing, next to large buyers unrelated to the funder.

### 1.6 Verification

Three independent reviews: (1) chain replay through public JSON-RPC, not Blockscout: all {len(fun)} transfers, the Safe owner at
the current block and at block 77,472,527, all {len(rel)} Relay deliveries, the Across deposit and fill, and the exits;
(2) an attempt to refute the interpretation, which led to the wording above (ownership is shown for 6741 only; a group with a
common treasurer is not excluded; no inside information shown for seven accounts); (3) a novelty check against this repository.

### 1.7 Relation to the repository

The notes `research_notes/c5-c7-recovery-overlaps-2026-11-07/REPORT.md` and `research_notes/c1-c7-primary-anchors-2026-11-07/REPORT.md`
say that the alleged distributor of about $250k has no address and that aenews0 has no proxy. The public branch
`research/global-insider-forensics-20261102` (commit `34ff284`, 2026-11-03) already holds, in machine-generated tables, the
funder as the owner key of 6741, its upstream and its exits (`results/FUNDERS_AND_EXITS.md`, `results/graphs/nodes.json`,
`results/discovery/queue.json`). This follow-up connects those data to case C7, verifies them and adds the handle mappings,
the creation sequence, the withdrawal loop and the timing.

### 1.8 Alternative explanations

- The funder is a service (OTC desk, market maker, escrow): unlikely. Fresh wallet, first movement on 2025-10-09, counterparties
  limited to the Relay router, the Across bridge, the eight accounts and the treasury, no tag.
- A group of people with a common treasurer: plausible, not refuted.
- The relayer chose the recipients: refuted on the request read (recipient inside the owner-signed data).
- Inside information: not shown; only 6741 bought before the public move, and its own purchases may have started it.

## 2. Ballon d'Or 2026: Base, Arbitrum and Optimism

### 2.1 No direct transfer and no shared counterparty

`investigations/ballon-dor-flow-trace/STATUS.md` records Base and BSC as unread (anti-bot on `base.blockscout.com`). On
12 November 2026 the Base API answered. For the {l2['addresses']} EVM addresses of the 11 case files
(`investigations/ballon-dor-flow-trace/sources/state/pairs.json`), transactions, token transfers and internal transactions were
read on Base, Arbitrum and Optimism, with complete pagination: {l2['edges']} edges kept (native ETH and official USDC, USDbC,
USDC.e, USDT, WETH, DAI, wstETH), **{l2['direct']} direct transfers** between case files, **{l2['shared_counterparties']} shared
counterparties**. Spam NFTs, airdrop tokens and look-alike USDC tokens were excluded. BSC is still unread (no free history).

| Chain | UTC | From | To | Amount | Transaction |
|---|---|---|---|---|---|
{t_edges}

### 2.2 The 2024-12-17 ChangeNOW payout to `0x3eaef6d5` is its own ETH moved from Base

`investigations/ballon-dor-flow-trace/sources/data/walk_edges.csv` (row 49) records 0.0076965 ETH from the ChangeNOW wallet
`0xeba88149…` to `0x3eaef6d5e91ecf7b7623eb19978e145ebd417013` (a former funder of the brace227 key) on 2024-12-17 02:14:47 UTC
as funding. On Base, the same address received three payouts from the ChangeNOW hot wallet
`0x1b1d2149d656f8ca33fb633e6f642b5a2426b53d` (01:45:43, 01:54:17, 01:59:45), sent 0.008 ETH at 02:10:49 to the single-use
address `0x4450ff76f8bea943aca0e61208be7328da6f1d8f`, which forwarded 0.00798298 ETH to that ChangeNOW wallet at 02:14:11,
36 seconds before the Ethereum payout (`data/ballon_changenow_roundtrip.csv`):

| Chain | UTC | From | To | Amount | Transaction |
|---|---|---|---|---|---|
{t_rt}

The Ethereum "funding" is the output of an order paid by `0x3eaef6d5` itself
(SUPPORTED: the ChangeNOW order is not public; the hot-wallet tag is single-source).

### 2.3 Unresolved observation: gas advance on the WenZhuanBuPei key (Arbitrum)

On 2026-10-27 `0x3ab2206b98b01ba256dbdd4c50208bf17ab27d50` (the "1% service") sends 0.00001 ETH to
`0xe820ecb3c6f48a420a5538046cab73d2f40987cd` two seconds before that key transfers 27,724.00 USDC to it, and receives 0.000008 ETH
back in the same second. Two readings (service-managed deposit address, or user wallet driven by an app); the round amount
leaves 0.79 USDC behind. Not decided.

## 3. Limits

- Labels (FixedFloat, ChangeNOW hot wallet, Relay depository) come from Blockscout alone.
- Profile creation times come from Polymarket's public profile API, not from the on-chain Safe deployment.
- The sample of other Machado buyers is incomplete (data-api pagination); no calibrated base rate.
- BSC histories remain unread.
- Identity, a single operator and inside information are not established.

## 4. Reproduction

The collectors in `tools/` run from the original workspace (`scripts/` folder, Python 3.12 standard library plus the archive
helper `onchain.py`): `pm_nobel_c7.py`, `pm_nobel_financeur.py`, `pm_nobel_comptes.py` (Relay: about one call per minute),
`pm_nobel_amont_aval.py`, `pm_ballon_l2.py`. Every transaction listed above can be checked on a public explorer.
"""
    extra = sorted((OUT / "reports" / "sections").glob("*.md")) if (OUT / "reports" / "sections").exists() else []
    for f in extra:
        text += "\n" + f.read_text()
    (OUT / "reports").mkdir(parents=True, exist_ok=True)
    (OUT / "reports" / "FOLLOWUP_REPORT.md").write_text(text)
    print(f"rapport écrit : {len(text)} caractères, {len(extra)} section(s) supplémentaire(s)")


if __name__ == "__main__":
    main()
