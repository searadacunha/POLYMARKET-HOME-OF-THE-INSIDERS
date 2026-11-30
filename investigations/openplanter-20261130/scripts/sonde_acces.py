"""Teste les accès publics gratuits utilisés par les enquêtes (une requête légère chacun). Aucune clé n'est affichée.

Usage : python3 scripts/sonde_acces.py
"""
from __future__ import annotations

import time

from onchain import fingerprint, helius_keys, http_json, rpc

CASE = "_sondes"
USDCE = "0x2791bca1f2de4661ed88a30c99a7a9449aa84174"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
PROXY = "0xa430506774f9efaf39903ee7e0db1351f66891ca"  # proxy Nobel (piste L11), pour tester eth_getLogs filtré


def probe(name: str, fn) -> None:
    t0 = time.time()
    try:
        info = fn()
        print(f"OK    {name:<46} {time.time() - t0:5.1f}s  {info}")
    except Exception as exc:  # une sonde doit tout rapporter, sans s'arrêter
        print(f"ÉCHEC {name:<46} {time.time() - t0:5.1f}s  {str(exc)[:150]}")


def main() -> None:
    for k in helius_keys():
        probe(f"Helius pool {fingerprint(k)}", lambda k=k: rpc(CASE, f"https://mainnet.helius-rpc.com/?api-key={k}",
                                                               "getSlot", [], retries=1)[0])
    probe("Solana RPC public api.mainnet-beta",
          lambda: rpc(CASE, "https://api.mainnet-beta.solana.com", "getSlot", [], retries=1)[0])
    for url in ("https://polygon-bor-rpc.publicnode.com", "https://polygon.drpc.org", "https://polygon-rpc.com"):
        def poly(url=url):
            head = int(rpc(CASE, url, "eth_blockNumber", [], retries=1)[0], 16)
            res = {}
            for span in (10_000, 100_000):
                try:
                    logs = rpc(CASE, url, "eth_getLogs", [{"fromBlock": hex(head - span), "toBlock": hex(head),
                               "address": USDCE, "topics": [TRANSFER, None, "0x" + PROXY[2:].rjust(64, "0")]}],
                               retries=1)[0]
                    res[span] = len(logs)
                except Exception as exc:
                    res[span] = f"refus ({str(exc)[:60]})"
            return f"bloc {head}, getLogs filtré {res}"
        probe(f"Polygon RPC {url.split('//')[1]}", poly)
    for host in ("polygon.blockscout.com", "eth.blockscout.com", "base.blockscout.com", "arbitrum.blockscout.com",
                 "optimism.blockscout.com"):
        probe(f"Blockscout {host}", lambda host=host: http_json(CASE, f"https://{host}/api/v2/stats", retries=1)[0]
              .get("total_blocks"))
    probe("Polymarket data-api /activity", lambda: len(http_json(
        CASE, f"https://data-api.polymarket.com/activity?user={PROXY}&limit=5", retries=1)[0]))
    probe("Polymarket gamma /markets", lambda: len(http_json(
        CASE, "https://gamma-api.polymarket.com/markets?limit=1", retries=1)[0]))
    probe("deBridge DLN stats-api", lambda: http_json(
        CASE, "https://stats-api.dln.trade/api/Orders/filteredList",
        {"skip": 0, "take": 1, "creator": "0x0000000000000000000000000000000000000000"}, retries=1)[0].get("totalCount"))
    probe("Relay requests/v2", lambda: len(http_json(
        CASE, f"https://api.relay.link/requests/v2?user={PROXY}&limit=1", retries=1)[0].get("requests", [])))
    probe("TronGrid sans clé", lambda: http_json(
        CASE, "https://api.trongrid.io/wallet/getnowblock", {}, retries=1)[0].get("block_header", {})
        .get("raw_data", {}).get("number"))


if __name__ == "__main__":
    main()
