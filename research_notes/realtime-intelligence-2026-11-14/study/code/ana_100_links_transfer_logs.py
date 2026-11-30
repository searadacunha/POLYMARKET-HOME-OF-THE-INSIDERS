"""ana_100: every funding transfer behind EVERY deposit of a link, each one identified by its own log. No outcome is read.

Amendment 003. It closes, descriptively, the two limits that amendment 002 (ana_99) left:
  L1. feat_40 keeps one deposit per entry and root key (`mine[root] = (hop, tx, fo)`), so ana_99, which completes the links
      feat_40 stored, does not see the transfers behind another deposit of the same entry from the same key;
  L2. the rows of the study carry no log index, so two transfers of one transaction with the same block and amount are one
      row. Here a transfer is a log: transaction hash and log index, with block, token contract, sender, receiver, raw value.
It changes no link, no class and no test; it computes no test and writes no registry line.

Offline part (no network). The frozen rule is rerun as ana_99 does (feat_40.build_links on the inputs of feat_40.main, with
the evidence store of ana_99). For each entry, every deposit of that entry linked to a root key feat_40 kept for it is
collected with its transfers (the logic of scripts/check_other_deposits.py). Nothing is written if a link of
derived/groups.sqlite is not found again, if its first transfer is not the one feat_40 stored (the two refusals of ana_99),
or if the transfers behind the deposits feat_40 stored are not, row for row, derived/export/financial_links_transfers.csv
and the counts of its summary (the columns of that export that describe a transfer; its entry columns are not rebuilt).

Chain part (network, mode `run` only). One receipt per distinct funding transaction, read with the reader of the study:
col_40_funding.batch over net.get (errors raise; a null is believed only when every endpoint said null; at most
MAX_PER_SECOND requests a second on the endpoints of NODES). The receipts are kept in
derived/links_transfer_logs_receipts.json after each chunk, so a cut run restarts where it stopped. For each transfer row
of the study, the Transfer logs of a collateral token (chainfund.STABLES) from the key to its receiver (the wallet; the
pass-through key for a pass-through row) with the value of the row are written, one output row per log. A row of the key
that paid the deposit itself has no value in the study: every such log above zero is written, and gives it one.
  FOUND               a log of the row; several logs that match one row are all written;
  FOUND_VIA_CONTRACT  the key paid the deposit (no value in the study row) but not straight to the wallet: the log is the
                      transfer of the key that the frozen chainfund.payer_of_deposit follows in that receipt, `to` is the
                      contract that passed or wrapped the amount;
  BLOCK_DIFFERS       logs found, in a receipt whose block is not the block of the study row (`block` is the receipt's);
  NOT_FOUND           the receipt holds no such log: the row is written with the values of the study, never dropped;
  NO_RECEIPT          every endpoint answered null for the transaction (asked again on the next run);
  NOT_IN_STUDY        a log above zero from the same key to the same receiver in a receipt read for that deposit, that answers
                      no row of the study. The collectors read every transfer the receiver got in the window, so none is
                      expected: one that appears is a transfer the collection missed, listed and counted apart, never added
                      to the sums of the study rows.

Output: derived/export/financial_links_transfer_logs.csv (every link and every address: a file of the study folder, not a
public one; one row per key, wallet, deposit and log, whatever the number of entries behind the deposit;
deposit_is_the_one_feat_40_stored is 1 when feat_40 stored that deposit for that wallet and key in at least one entry) and
derived/export/financial_links_transfer_logs_summary.json (counts, sums, reconciliation with data/links_other_deposits.json
of the public note; a key behind two wallets or more is named by rank unless it is already in the public financial_links.csv,
the argument of `run`, which must not be the export of the same name inside the study: that one holds every key).

    python3 -I code/ana_100_links_transfer_logs.py selftest
    python3 -I code/ana_100_links_transfer_logs.py plan                                   (no network, writes nothing)
    python3 -I code/ana_100_links_transfer_logs.py run <public financial_links.csv>       (network)"""
import collections, csv, hashlib, json, os, sqlite3, sys, time

sys.dont_write_bytecode = True      # `python3 -I` ignores PYTHONDONTWRITEBYTECODE: no .pyc is written next to the frozen code
ETUDE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ETUDE, "code"))
import ana_99_links_all_transfers as A      # noqa: E402  (amendment 002: loader, evidence store, refusals)
import feat_40_groups as F                  # noqa: E402  (the frozen rule)
import chainfund                            # noqa: E402  (the frozen reading of Transfer logs)

D = lambda *p: os.path.join(ETUDE, "derived", *p)
# (endpoint, receipts in one request). The three nodes of col_40_funding, in its order: batches on those with a size above
# one, then single requests on every endpoint before a null is believed.
NODES = [("https://polygon-bor-rpc.publicnode.com", 25), ("https://gateway.tenderly.co/public/polygon", 15), ("https://polygon.drpc.org", 1)]
MAX_PER_SECOND = 2                  # requests, all endpoints together: they are shared with the live collectors of the machine
CHUNK = 50                          # receipts asked between two saves of the cache
CACHE = "links_transfer_logs_receipts.json"
HOW = {0: "paid the deposit", 2: "sent the money that was swapped into the deposit", 1: "paid a pass-through key"}      # the words of ana_99
COLS_002 = ["root_key", "wallets_of_this_key", "wallet", "how", "transfer_rank", "transfers_of_this_link", "pass_through_key", "funding_tx",
            "funding_block", "funding_usd", "deposit_tx"]
FIELDS = ["root_key", "wallet", "how", "pass_through_key", "deposit_tx", "deposit_is_the_one_feat_40_stored", "funding_tx", "log_index", "block",
          "token", "from", "to", "value_raw", "usd", "status"]
# data/links_other_deposits.json of the public note (scripts/check_other_deposits.py), the figures of limit L1
PUBLISHED_OTHER_DEPOSITS = {"roots_rows_with_another_deposit_of_the_same_entry": 342, "key_wallet_pairs_with_transfers_missing_from_the_export": 187,
                            "of_which_with_an_amount": 12, "missing_distinct_transfers": 221, "missing_usd": 39857.48}

say = lambda *a: print(time.strftime("%H:%M:%S"), *a, file=sys.stderr, flush=True)
key4 = lambda x: (x.get("funding_tx"), x.get("block"), x.get("value"), x.get("through"))       # what makes a transfer in amendment 002
kind_of = lambda x: 1 if x["through"] else 0 if x["funding_tx"] == x["deposit_tx"] else 2        # feat_40: kind 2 is never the deposit transaction itself
usd6 = lambda v: "" if v is None else f"{v // 10**6}.{v % 10**6:06d}"                            # exact: the three tokens have six decimals


def atomic(path, write):
    with open(path + ".tmp", "w", newline="") as f:
        write(f); f.flush(); os.fsync(f.fileno())
    os.replace(path + ".tmp", path)


def offline():
    """The transfer rows of the study behind every deposit of every link, or an exit when the frozen exports are not found
    again. Returns (rows, study counts, {root: wallets}, figures of check_other_deposits recomputed)."""
    if not A.ETUDE == F.ETUDE == ETUDE:
        sys.exit("refused: ana_99 and feat_40 were not imported from the code folder of this study")
    dep, payers, hops, inflows = A.load()
    ev = A.AllTransfers()
    links = F.build_links(dep, payers, hops, collections.Counter(), inflows, ev)
    grp = sqlite3.connect("file:" + D("groups.sqlite") + "?mode=ro", uri=True)
    frozen = grp.execute("select id, wallet, root, kind, tx, fanout, funding_tx, funding_block, funding_value, through from roots").fetchall()
    stored, problems = A.gather(frozen, ev)             # the two refusals of ana_99
    kept = {(r[0], r[2]) for r in frozen}               # (entry, root): the fan-out rule of feat_40 was applied there, as of each entry
    by_wallet = collections.defaultdict(list)
    for ts, w, root, kind, tx in links:
        by_wallet[w].append((ts, root, tx))
    deps, second = {}, 0                                # (root, wallet, deposit) -> its transfers, in the order build_links met them
    for e in map(json.loads, open(D("funding_todo.jsonl"))):
        txs, seen = {d[2] for d in e["deposits"]}, collections.defaultdict(set)
        for ts, root, tx in by_wallet.get(e["wallet"], ()):
            if tx in txs and ts < e["t"] and (e["id"], root) in kept:
                seen[root].add(tx)
                deps[(root, e["wallet"], tx)] = {"stored": 0, "transfers": ev[(e["wallet"], root, tx)]}
        second += sum(1 for v in seen.values() if len(v) > 1)
    again = []                                          # the links of groups.sqlite, with the transfers collected HERE for their deposit
    for l in stored:
        k = (l["root"], l["wallet"], l["deposit_tx"])
        if k not in deps:
            problems.append(f"deposit stored by feat_40 not among the deposits of its entry: entry {l['id']} {l['wallet']} {l['root']} {l['deposit_tx']}"); continue
        deps[k]["stored"] = 1
        again.append(dict(l, transfers=deps[k]["transfers"]))
    wallets_of = collections.defaultdict(set)
    for l in again:
        wallets_of[l["root"]].add(l["wallet"])
    # the export of ana_99, rebuilt as its main() writes it (keys behind two wallets or more), on the columns of a transfer
    mine = sorted(tuple(str(v) for v in (l["root"], len(wallets_of[l["root"]]), l["wallet"], HOW[l["kind"]], i + 1, len(l["transfers"]), x.get("through") or "",
                                         x.get("funding_tx") or "", x.get("block") or "", round(x["value"] / 1e6, 2) if x.get("value") else "", l["deposit_tx"]))
                  for l in again if len(wallets_of[l["root"]]) >= 2 for i, x in enumerate(l["transfers"]))
    with open(D("export", "financial_links_transfers.csv"), newline="") as f:
        theirs = sorted(tuple(r[c] for c in COLS_002) for r in csv.DictReader(f))
    if mine != theirs:
        problems.append(f"the transfers behind the stored deposits are not the export of ana_99: {len(mine)} rows here, {len(theirs)} there, "
                        f"{len(set(mine) ^ set(theirs))} distinct rows on one side only")
    totals = A.per_key_totals(again)
    usd = lambda evs: round(sum(e["value"] for e in evs if e.get("value")) / 1e6, 2)
    with open(D("export", "financial_links_transfers_summary.json")) as f:
        s2 = json.load(f)
    same = {"links_of_groups_sqlite": len(frozen), "links_found_again": len(again), "links_with_more_than_one_transfer": sum(len(l["transfers"]) > 1 for l in again),
            "key_wallet_pairs": len(totals), "usd_all_transfers": round(sum(usd(v.values()) for v in totals.values()), 2), "rows_written": len(mine)}
    problems += [f"summary of ana_99 differs on {k}: {v} here, {s2.get(k)} there" for k, v in same.items() if s2.get(k) != v]
    if problems:
        sys.exit("refused, nothing written:\n" + "\n".join(problems[:20]))
    every, in_002 = collections.defaultdict(set), collections.defaultdict(set)      # distinct transfers of a key-wallet pair, as check_other_deposits counts them
    for (root, w, tx), d in deps.items():
        every[(root, w)] |= {key4(x) for x in d["transfers"]}
        if d["stored"]:
            in_002[(root, w)] |= {key4(x) for x in d["transfers"]}
    new = {k: v - in_002[k] for k, v in every.items() if v - in_002[k]}
    recomputed = {"roots_rows_with_another_deposit_of_the_same_entry": second, "key_wallet_pairs_with_transfers_missing_from_the_export": len(new),
                  "of_which_with_an_amount": sum(1 for v in new.values() if any(x[2] for x in v)), "missing_distinct_transfers": sum(len(v) for v in new.values()),
                  "missing_usd": round(sum(x[2] or 0 for v in new.values() for x in v) / 1e6, 2)}
    rows = [{"root": root, "wallet": w, "deposit_tx": tx, "stored": d["stored"], "in_002": int(key4(x) in in_002[(root, w)]), "funding_tx": x.get("funding_tx"),
             "block": x.get("block"), "value": x.get("value"), "through": x.get("through")} for (root, w, tx), d in sorted(deps.items()) for x in d["transfers"]]
    study = {"links_of_groups_sqlite": len(frozen), "key_wallet_pairs": len(every), "deposits": len(deps),
             "deposits_feat_40_stored": sum(d["stored"] for d in deps.values()), "deposits_other": sum(1 - d["stored"] for d in deps.values()),
             "rows_deposit_and_transfer": len(rows), "distinct_transfers": sum(len(v) for v in every.values()),
             "distinct_transfers_in_amendment_002": sum(len(v) for v in in_002.values()),
             "distinct_transfers_with_a_value": sum(1 for v in every.values() for x in v if x[2] is not None),
             "usd_distinct_transfers": round(sum(x[2] or 0 for v in every.values() for x in v) / 1e6, 2),
             "usd_distinct_transfers_in_amendment_002": round(sum(x[2] or 0 for v in in_002.values() for x in v) / 1e6, 2),
             "distinct_funding_transactions": len({r["funding_tx"] for r in rows if r["funding_tx"]})}
    return rows, study, dict(wallets_of), recomputed


def study_reader():
    """The reader of the study, and its request counters. Imported here: the selftest and `plan` need neither."""
    import col_40_funding as C, net
    # in memory only, the frozen file is not touched; with the NODES above these are the lists of col_40 itself
    C.BATCH_RPC, C.SINGLE_RPC = [(u, n) for u, n in NODES if n > 1], [u for u, n in NODES if n == 1] + [u for u, n in NODES if n > 1]
    C.pace = net.Pace(1 / MAX_PER_SECOND)               # one pace for every request of batch()
    return (lambda txs: C.batch("eth_getTransactionReceipt", [[t] for t in txs])), net.COUNTS


def receipts(txs, reader, cache_path, n, chunk=CHUNK, pause=20):
    """{tx: {block, status, sha256, logs of the collateral tokens}}, None where every endpoint answered null (not cached, so
    asked again next time). reader(txs) returns one receipt or None per transaction, in order, and raises on an error: a
    chunk that raises is asked twice more, then the error is raised; the receipts of the earlier chunks stay in the cache."""
    cache = {}
    if os.path.exists(cache_path):
        with open(cache_path) as f:
            cache = json.load(f)
    need = [t for t in txs if t not in cache]
    n["in_cache"] += len(txs) - len(need)
    for a in range(0, len(need), chunk):
        part = need[a:a + chunk]
        for attempt in range(3):
            n["requested"] += len(part)
            try:
                recs = reader(part); break
            except Exception as e:
                n["failed"] += len(part)
                if attempt == 2:
                    raise
                n["retried"] += len(part)
                say(f"chunk at {a} failed, asked again: {str(e)[:200]}")
                time.sleep(pause * (attempt + 1))
        if len(recs) != len(part):
            raise RuntimeError(f"{len(recs)} answers for {len(part)} receipts")
        for tx, rec in zip(part, recs):
            if rec is None:
                n["null_on_every_endpoint"] += 1; continue
            if not isinstance(rec, dict) or (rec.get("transactionHash") or "").lower() != tx.lower() or not isinstance(rec.get("logs"), list):
                raise RuntimeError(f"the answer for {tx} is not its receipt")
            n["received"] += 1
            cache[tx] = {"block": int(rec["blockNumber"], 16), "status": rec.get("status"), "sha256": hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest(),
                         "logs": [l for l in rec["logs"] if (l.get("address") or "").lower() in chainfund.STABLES]}
        atomic(cache_path, lambda f: json.dump(cache, f))
        say("receipts", a + len(part), "/", len(need), dict(n))
    return {t: cache.get(t) for t in txs}


def logs_of(x, rec):
    """(status, logs) of one transfer row of the study in the receipt of its transaction; logs as chainfund.transfers gives them."""
    if rec is None:
        return "NO_RECEIPT", []
    tr = [t for t in chainfund.transfers(rec["logs"]) if t["value"] > 0]            # the collectors of the study keep values above zero
    hit = [t for t in tr if t["from"] == x["root"] and t["to"] == (x["through"] or x["wallet"]) and x["value"] in (None, t["value"])]
    status = "FOUND"
    if not hit and kind_of(x) == 0:                     # the key is the payer of the deposit through a contract: the transfer the frozen reader follows
        p = chainfund.payer_of_deposit(rec["logs"], x["wallet"])
        if p and p["payer"] == x["root"]:
            hit = [t for t in tr if t["from"] == x["root"] and t["value"] == p["value"] and (t["to"] == p["path"][-1] if p["path"] else t["to"] in chainfund.INFRA)]
            status = "FOUND_VIA_CONTRACT"
    if not hit:
        return "NOT_FOUND", []
    if any(t["log_index"] is None for t in hit):
        raise RuntimeError(f"a log without an index in the receipt of {x['funding_tx']}")
    return ("BLOCK_DIFFERS" if rec["block"] != x["block"] else status), hit


def log_rows(rows, recs):
    """One output row per log; a row of the study without a log keeps one row. Each study row also gets its status and logs."""
    out, read = [], {}                                  # read: (key, wallet, deposit, transaction, receiver) -> the log indexes its rows of the study explain
    for x in rows:
        x["status"], x["logs"] = logs_of(x, recs[x["funding_tx"]]) if x["funding_tx"] else ("NOT_FOUND", [])
        base = {"root_key": x["root"], "wallet": x["wallet"], "how": HOW[kind_of(x)], "pass_through_key": x["through"] or "", "deposit_tx": x["deposit_tx"],
                "deposit_is_the_one_feat_40_stored": x["stored"], "funding_tx": x["funding_tx"] or "", "status": x["status"]}
        if not x["logs"]:
            out.append(dict(base, log_index="", block=x["block"] if x["block"] is not None else "", token="", to=x["through"] or x["wallet"],
                            value_raw="" if x["value"] is None else x["value"], usd=usd6(x["value"]), **{"from": x["root"]}))
        for t in x["logs"]:
            out.append(dict(base, log_index=t["log_index"], block=recs[x["funding_tx"]]["block"], token=t["token"], to=t["to"], value_raw=t["value"],
                            usd=usd6(t["value"]), **{"from": t["from"]}))
        if x["funding_tx"] and recs[x["funding_tx"]]:
            read.setdefault((x["root"], x["wallet"], x["deposit_tx"], x["funding_tx"], x["through"] or x["wallet"]), (base, set()))[1].update(t["log_index"] for t in x["logs"])
    for (root, wallet, deposit, tx, to), (base, explained) in read.items():        # every log from the key to that receiver, not only those with the value of a row
        for t in chainfund.transfers(recs[tx]["logs"]):
            if t["value"] > 0 and t["from"] == root and t["to"] == to and t["log_index"] not in explained:
                if t["log_index"] is None:
                    raise RuntimeError(f"a log without an index in the receipt of {tx}")
                out.append(dict(base, status="NOT_IN_STUDY", log_index=t["log_index"], block=recs[tx]["block"], token=t["token"], to=to, value_raw=t["value"],
                                usd=usd6(t["value"]), **{"from": root}))
    out.sort(key=lambda r: (r["root_key"], r["wallet"], r["deposit_tx"]))           # stable: such a log comes after the rows of its deposit
    return out


def summarize(rows, out, study, wallets_of, recomputed, published, n, http):
    """Counts and sums. A transfer is counted once per key-wallet pair (it can stand behind two deposits), a log once per
    pair too (ana_99 adds up per pair); `usd_distinct_logs` counts each log of the chain once whatever the pair. Every
    count and sum is over the logs of the study rows; the logs that answer no row are in `logs_that_answer_no_row_of_the_study` only."""
    stray = {(r["funding_tx"], r["log_index"]): r["value_raw"] for r in out if r["status"] == "NOT_IN_STUDY"}
    uniq = {}
    for x in rows:
        uniq.setdefault((x["root"], x["wallet"]) + key4(x), x)
    usd = lambda logs: round(sum(logs.values()) / 1e6, 2)
    logs = lambda ts: {(x["root"], x["wallet"], x["funding_tx"], t["log_index"]): t["value"] for x in ts for t in x["logs"]}      # one log can answer two rows of a pair

    def part(sel):
        ts = [x for x in uniq.values() if sel(x)]
        valued, bare = [x for x in ts if x["value"] is not None], [x for x in ts if x["value"] is None]
        return {"distinct_transfers": len(ts), "with_a_value_in_the_study": len(valued), "by_status": dict(collections.Counter(x["status"] for x in ts)),
                "rows_split_into_several_logs": {"with_a_value_in_the_study": sum(len(x["logs"]) > 1 for x in valued),
                                                 "without_a_value_in_the_study": sum(len(x["logs"]) > 1 for x in bare)},
                "distinct_logs": len(logs(ts)), "usd_study_rows": round(sum(x["value"] for x in valued) / 1e6, 2),
                "usd_logs_of_rows_with_a_value": usd(logs(valued)), "usd_logs_of_rows_without_a_value": usd(logs(bare)), "usd_logs": usd(logs(ts))}
    in_002 = logs([x for x in uniq.values() if x["in_002"]])
    only = {k: v for k, v in logs(uniq.values()).items() if k not in in_002}       # a row without a value behind another deposit is often a log amendment 002 already has
    alias = {k: f"undocumented key {i + 1}" for i, k in enumerate(sorted(k for k, ws in wallets_of.items() if len(ws) >= 2 and k not in published))}   # the ranks of publish_links_transfers
    return {"read_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "nodes": NODES, "max_requests_a_second": MAX_PER_SECOND,
            "receipts": dict(n), "http_requests": dict(http), "study_rows": study,
            "log_rows_written": len(out), "logs_that_answer_no_row_of_the_study": {"distinct_logs": len(stray), "usd": usd(stray)},
            "distinct_logs": len({(x["funding_tx"], t["log_index"]) for x in rows for t in x["logs"]}),
            "usd_distinct_logs": usd({(x["funding_tx"], t["log_index"]): t["value"] for x in rows for t in x["logs"]}),
            "every_deposit": part(lambda x: True),
            "amendment_002_rows": part(lambda x: x["in_002"]),          # behind a deposit feat_40 stored: what ana_99 exported, now by log
            "other_deposits_rows": part(lambda x: not x["in_002"]),     # limit L1: behind another deposit only
            "logs_behind_another_deposit_only": {"distinct_logs": len(only), "usd": usd(only)},
            "reconciliation_with_links_other_deposits_json": {"published": PUBLISHED_OTHER_DEPOSITS, "recomputed_from_the_study_rows": recomputed,
                                                              "equal": recomputed == PUBLISHED_OTHER_DEPOSITS},
            "keys_behind_two_wallets_or_more": {alias.get(r, r): dict(part(lambda x: x["root"] == r), wallets=len(ws),
                                                                      deposits=len({(x["wallet"], x["deposit_tx"]) for x in rows if x["root"] == r}))
                                                for r, ws in sorted(wallets_of.items()) if len(ws) >= 2}}


def run(public_links_csv, reader, http, **kw):
    if os.path.realpath(public_links_csv).startswith(os.path.realpath(ETUDE) + os.sep):     # derived/export/financial_links.csv names the unpublished keys
        sys.exit("refused: the list of published keys must be the public financial_links.csv, not a file of the study folder")
    with open(public_links_csv, newline="") as f:
        published = {r["root_key"] for r in csv.DictReader(f)}
    rows, study, wallets_of, recomputed = offline()
    n = collections.Counter()
    recs = receipts(sorted({r["funding_tx"] for r in rows if r["funding_tx"]}), reader, D(CACHE), n, **kw)
    out = log_rows(rows, recs)
    summary = summarize(rows, out, study, wallets_of, recomputed, published, n, http)
    os.makedirs(D("export"), exist_ok=True)

    def table(f):
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(out)
    atomic(D("export", "financial_links_transfer_logs.csv"), table)
    atomic(D("export", "financial_links_transfer_logs_summary.json"), lambda f: json.dump(summary, f, indent=1))
    return out, summary


def main(args):
    if args == ["plan"]:
        rows, study, wallets_of, recomputed = offline()
        cached = {}
        if os.path.exists(D(CACHE)):
            with open(D(CACHE)) as f:
                cached = json.load(f)
        txs = {r["funding_tx"] for r in rows if r["funding_tx"]}
        print(json.dumps({"study_rows": study, "recomputed": recomputed, "equal_to_links_other_deposits_json": recomputed == PUBLISHED_OTHER_DEPOSITS,
                          "receipts_to_ask": len(txs - set(cached)), "receipts_in_cache": len(txs & set(cached))}, indent=1))
    elif len(args) == 2 and args[0] == "run":
        reader, http = study_reader()
        print(json.dumps(run(args[1], reader, http)[1], indent=1))
    else:
        sys.exit(__doc__)


def _selftest():
    """A synthetic study in a temporary folder, written by the frozen feat_40.main and ana_99.main themselves, and a fake
    reader of receipts. Neither the network nor the study is needed."""
    import contextlib, io, tempfile
    global ETUDE, say
    say = lambda *a: None
    K, K2, K3, P, POOL, R, W1, W2, W3, W4 = ("0x" + c * 20 for c in ("a1", "a2", "a3", "b1", "c1", "c2", "d1", "d2", "d3", "d4"))
    U, L = chainfund.USDC_E, chainfund._log
    # entry: (id, wallet, t, [(deposit tx, ts, block, payer, path)]); every deposit of an entry is before it
    entries = [(1, W1, 1000, [("0xd1", 900, 100, POOL, []), ("0xd2", 950, 30000, POOL, [])]),      # two deposits from one key, windows apart
               (2, W2, 2000, [("0xd3", 1900, 40000, POOL, []), ("0xd4", 1950, 40010, POOL, [])]),  # two deposits, one transfer behind both
               (3, W3, 3000, [("0xd5", 2900, 50000, P, []), ("0xd8", 2950, 50010, POOL, [])]),      # paid by a pass-through key; then that payment seen as an inflow
               (4, W4, 4000, [("0xd6", 3900, 60000, K3, [R]), ("0xd7", 3950, 60010, K3, [])])]      # paid by a key: through a contract, then no receipt
    row = lambda src, block, tx, value: {"from": src, "token": U, "value": value, "block": block, "tx": tx}
    twice = [row(K, 39990, "0x0e", 7_000_000)] * 2
    inflows = {(W1, "0xd1"): [row(K, 90, "0x0a", 10_000_000), row(K, 95, "0x0b", 20_000_000), row(K, 95, "0x0b", 20_000_000)],     # 0x0b: two identical transfers
               (W1, "0xd2"): [row(K, 29990, "0x0c", 5_000_000)], (W2, "0xd3"): twice, (W2, "0xd4"): twice, (W3, "0xd8"): [row(P, 50000, "0xd5", 9_000_000)]}
    rec = lambda tx, block, logs: {"transactionHash": tx, "blockNumber": hex(block), "status": "0x1", "logs": logs}
    chain = {"0x0a": rec("0x0a", 90, [L(U, K2, W1, 10_000_000, 0)]),                                 # the log of the row is missing
             "0x0b": rec("0x0b", 95, [L(U, K, W1, 20_000_000, 3), L("0x" + "99" * 20, K, W1, 20_000_000, 4), L(U, K, W1, 20_000_000, 7)]),
             "0x0c": rec("0x0C", 29990, [L(U, K, W1, 1_000_000, 0), L(U, K, W1, 5_000_000, 1)]),      # another amount is no log of the row; a node may answer in another case
             "0x0e": rec("0x0e", 39990, [L(chainfund.USDC, K, W2, 7_000_000, 4), L(chainfund.USDC, K, W2, 7_000_000, 5)]),
             "0x0f": rec("0x0f", 49995, [L(U, K2, P, 9_000_000, 0)]),
             "0xd5": rec("0xd5", 50000, [L(U, P, W3, 9_000_000, 2), L(U, P, W3, 0, 5)]),                # a transfer of nothing is not a transfer
             "0xd6": rec("0xd6", 60000, [L(U, K3, R, 4_000_000, 2), L(U, R, W4, 4_000_000, 3)]), "0xd7": None}
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as public:
        ETUDE = A.ETUDE = F.ETUDE = tmp                  # the three modules read their folder when called
        os.makedirs(os.path.join(tmp, "data")); os.makedirs(D("export"))
        fun = sqlite3.connect(os.path.join(tmp, "data", "funding.sqlite"))
        fun.executescript("create table deposits(wallet text, tx text, ts integer, usdc real, status text, payer text, via text, token text, value integer, "
                          "path text, block integer, sha256 text, note text, primary key(wallet, tx));"
                          "create table payers(address text primary key, is_contract integer, nonce_today integer, tags text, tags_status text, fetched real);"
                          "create table hops(payer text, block integer, status text, rows text, primary key(payer, block));"
                          "create table inflows(wallet text, tx text, block integer, status text, rows text, primary key(wallet, tx));")
        fun.executemany("insert into payers values(?,?,?,'[]','ok',0)", [(K, 0, 30), (K2, 0, 40), (K3, 0, 20), (P, 0, 2), (POOL, 1, 1)])
        fun.execute("insert into hops values(?,?,'ok',?)", (P, 50000, json.dumps([row(K2, 49995, "0x0f", 9_000_000)])))
        for (w, tx), rows_ in inflows.items():
            fun.execute("insert into inflows values(?,?,0,'ok',?)", (w, tx, json.dumps(rows_)))
        ent = sqlite3.connect(D("entries.sqlite"))
        ent.execute("create table entries(id integer, t integer, event_id text, condition_id text, oi integer, price real, cash real, tier1 integer)")
        with open(D("funding_todo.jsonl"), "w") as f, open(D("universe_markets.jsonl"), "w") as g:
            for eid, w, t, ds in entries:
                ent.execute("insert into entries values(?,?,?,?,0,0.5,6000.0,1)", (eid, t, f"ev{eid}", f"0xc{eid}"))
                f.write(json.dumps({"id": eid, "wallet": w, "t": t, "deposits": [[ts, 1.0, tx] for tx, ts, _, _, _ in ds]}) + "\n")
                g.write(json.dumps({"event_id": f"ev{eid}", "event_slug": f"event-{eid}"}) + "\n")
                for tx, ts, block, payer, path in ds:
                    fun.execute("insert into deposits values(?,?,?,1.0,'ok',?,'direct',?,1,?,?,'','')", (w, tx, ts, payer, U, json.dumps(path), block))
        fun.commit(); fun.close(); ent.commit(); ent.close()
        with contextlib.redirect_stdout(io.StringIO()):
            F.main(); A.main()                           # derived/groups.sqlite, then the export of amendment 002, by the frozen code
        grp = sqlite3.connect(D("groups.sqlite"))
        assert sorted(grp.execute("select id, root, kind, tx, funding_tx from roots")) == [
            (1, K, 2, "0xd2", "0x0c"), (2, K, 2, "0xd4", "0x0e"), (3, K2, 1, "0xd8", "0x0f"), (3, P, 2, "0xd8", "0xd5"), (4, K3, 0, "0xd7", "0xd7")]   # one deposit per entry and key
        pub = os.path.join(public, "financial_links.csv")
        with open(pub, "w") as f:
            f.write("root_key,wallet\n" + K + "," + W1 + "\n")
        asked, failed = [], []

        def reader(txs):
            asked.append(list(txs))
            if "0x0c" in txs and not failed:            # a receipt that fails once
                failed.append(1); raise RuntimeError("HTTP 429")
            return [chain[t] for t in txs]
        out, s = run(pub, reader, {}, chunk=3, pause=0)
        with open(D("export", "financial_links_transfer_logs.csv"), newline="") as f:
            got = [tuple(r[c] for c in FIELDS) for r in csv.DictReader(f)]
        swap, hop, paid = HOW[2], HOW[1], HOW[0]
        want = [(K, W1, swap, "", "0xd1", "0", "0x0a", "", "90", "", K, W1, "10000000", "10.000000", "NOT_FOUND"),          # kept, with the values of the study
                (K, W1, swap, "", "0xd1", "0", "0x0b", "3", "95", U, K, W1, "20000000", "20.000000", "FOUND"),              # one row of the study, two logs,
                (K, W1, swap, "", "0xd1", "0", "0x0b", "7", "95", U, K, W1, "20000000", "20.000000", "FOUND"),              # behind the deposit feat_40 did not store
                (K, W1, swap, "", "0xd2", "1", "0x0c", "1", "29990", U, K, W1, "5000000", "5.000000", "FOUND"),
                (K, W1, swap, "", "0xd2", "1", "0x0c", "0", "29990", U, K, W1, "1000000", "1.000000", "NOT_IN_STUDY"),      # a transfer the study has no row for
                (K, W2, swap, "", "0xd3", "0", "0x0e", "4", "39990", chainfund.USDC, K, W2, "7000000", "7.000000", "FOUND"),
                (K, W2, swap, "", "0xd3", "0", "0x0e", "5", "39990", chainfund.USDC, K, W2, "7000000", "7.000000", "FOUND"),
                (K, W2, swap, "", "0xd4", "1", "0x0e", "4", "39990", chainfund.USDC, K, W2, "7000000", "7.000000", "FOUND"),
                (K, W2, swap, "", "0xd4", "1", "0x0e", "5", "39990", chainfund.USDC, K, W2, "7000000", "7.000000", "FOUND"),
                (K2, W3, hop, P, "0xd5", "0", "0x0f", "0", "49995", U, K2, P, "9000000", "9.000000", "FOUND"),              # the receiver is the pass-through key
                (K2, W3, hop, P, "0xd8", "1", "0x0f", "0", "49995", U, K2, P, "9000000", "9.000000", "FOUND"),
                (K3, W4, paid, "", "0xd6", "0", "0xd6", "2", "60000", U, K3, R, "4000000", "4.000000", "FOUND_VIA_CONTRACT"),
                (K3, W4, paid, "", "0xd7", "1", "0xd7", "", "60010", "", K3, W4, "", "", "NO_RECEIPT"),
                (P, W3, paid, "", "0xd5", "0", "0xd5", "2", "50000", U, P, W3, "9000000", "9.000000", "FOUND"),              # no value in the study: the log gives it
                (P, W3, swap, "", "0xd8", "1", "0xd5", "2", "50000", U, P, W3, "9000000", "9.000000", "FOUND")]              # the same log, behind the stored deposit
        assert got == want, [g for g in got if g not in want] + [w for w in want if w not in got]
        assert asked == [["0x0a", "0x0b", "0x0c"], ["0x0a", "0x0b", "0x0c"], ["0x0e", "0x0f", "0xd5"], ["0xd6", "0xd7"]], asked
        assert s["receipts"] == {"in_cache": 0, "requested": 11, "failed": 3, "retried": 3, "received": 7, "null_on_every_endpoint": 1}, s["receipts"]
        assert s["study_rows"] == {"links_of_groups_sqlite": 5, "key_wallet_pairs": 5, "deposits": 10, "deposits_feat_40_stored": 5, "deposits_other": 5,
                                   "rows_deposit_and_transfer": 11, "distinct_transfers": 9, "distinct_transfers_in_amendment_002": 5,
                                   "distinct_transfers_with_a_value": 6, "usd_distinct_transfers": 60.0, "usd_distinct_transfers_in_amendment_002": 30.0,
                                   "distinct_funding_transactions": 8}, s["study_rows"]
        r = s["reconciliation_with_links_other_deposits_json"]
        assert r["recomputed_from_the_study_rows"] == {"roots_rows_with_another_deposit_of_the_same_entry": 5, "key_wallet_pairs_with_transfers_missing_from_the_export": 3,
                                                       "of_which_with_an_amount": 1, "missing_distinct_transfers": 4, "missing_usd": 30.0} and r["equal"] is False, r
        a2, o, al = s["amendment_002_rows"], s["other_deposits_rows"], s["every_deposit"]
        assert a2["rows_split_into_several_logs"] == {"with_a_value_in_the_study": 1, "without_a_value_in_the_study": 0}, a2    # 0x0e: one row of ana_99, two logs
        assert (a2["distinct_transfers"], a2["distinct_logs"], a2["usd_study_rows"], a2["usd_logs_of_rows_with_a_value"], a2["usd_logs_of_rows_without_a_value"]) == (5, 5, 30.0, 37.0, 0.0), a2
        assert a2["by_status"] == {"FOUND": 4, "NO_RECEIPT": 1} and o["by_status"] == {"NOT_FOUND": 1, "FOUND": 2, "FOUND_VIA_CONTRACT": 1}, (a2, o)
        assert (o["distinct_transfers"], o["usd_study_rows"], o["usd_logs_of_rows_with_a_value"], o["usd_logs"]) == (4, 30.0, 40.0, 53.0), o   # 20 once in the study, twice on the chain
        assert (al["distinct_transfers"], al["distinct_logs"], al["usd_logs"]) == (9, 8, 81.0), al                              # the log of 0xd5 answers two rows, counted once
        assert s["logs_behind_another_deposit_only"] == {"distinct_logs": 3, "usd": 44.0}, s["logs_behind_another_deposit_only"]   # not the log amendment 002 already has
        assert (s["log_rows_written"], s["distinct_logs"], s["usd_distinct_logs"]) == (15, 8, 81.0)                           # the sums leave the stray log out
        assert s["logs_that_answer_no_row_of_the_study"] == {"distinct_logs": 1, "usd": 1.0}, s["logs_that_answer_no_row_of_the_study"]
        assert list(s["keys_behind_two_wallets_or_more"]) == [K] and s["keys_behind_two_wallets_or_more"][K]["wallets"] == 2
        # a second run asks only for the receipt no endpoint had; with no published key, the key is named by rank
        open(pub, "w").write("root_key,wallet\n"); del asked[:]
        hidden = run(pub, reader, {}, chunk=3, pause=0)[1]
        assert asked == [["0xd7"]] and hidden["receipts"]["in_cache"] == 7, asked
        assert list(hidden["keys_behind_two_wallets_or_more"]) == ["undocumented key 1"] and "0x" not in json.dumps(hidden)      # no address in the summary
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            main(["plan"])
        plan = json.loads(buf.getvalue())
        assert (plan["receipts_to_ask"], plan["receipts_in_cache"], plan["study_rows"]) == (1, 7, s["study_rows"])
        # a cut run keeps what it received
        os.remove(D(CACHE)); del asked[:]

        def cut(txs):
            if "0x0e" in txs:
                raise RuntimeError("no endpoint answered")
            return reader(txs)
        try:
            run(pub, cut, {}, chunk=3, pause=0); raise AssertionError("an error of the reader must be raised")
        except RuntimeError as e:
            assert "no endpoint" in str(e)
        del asked[:]; run(pub, reader, {}, chunk=3, pause=0)
        assert asked == [["0x0e", "0x0f", "0xd5"], ["0xd6", "0xd7"]], asked
        assert logs_of({"root": K, "wallet": W1, "deposit_tx": "0xd2", "funding_tx": "0x0c", "block": 29991, "value": 5_000_000, "through": None},
                       {"block": 29990, "logs": chain["0x0c"]["logs"]})[0] == "BLOCK_DIFFERS"
        try:                                             # an answer that is another transaction's receipt is an error, not a row
            receipts(["0x0a"], lambda txs: [chain["0x0b"]], os.path.join(tmp, "other.json"), collections.Counter()); raise AssertionError
        except RuntimeError as e:
            assert "not its receipt" in str(e)
        # the refusals: nothing is written when the frozen exports are not found again
        before = open(D("export", "financial_links_transfer_logs.csv")).read()
        try:                                             # the export of ana_97 inside the study names every key: not a list of published keys
            run(D("export", "financial_links_transfers.csv"), reader, {}); raise AssertionError
        except SystemExit as e:
            assert "public" in str(e)

        def refused(word):
            try:
                run(pub, reader, {}, chunk=3, pause=0)
            except SystemExit as e:
                assert word in str(e), e
                assert before == open(D("export", "financial_links_transfer_logs.csv")).read(); return
            raise AssertionError("not refused: " + word)
        for name, old, new, word in (("financial_links_transfers.csv", "0x0e", "0x1e", "not the export of ana_99"),               # another transfer there
                                     ("financial_links_transfers_summary.json", '"rows_written": 2', '"rows_written": 3', "summary of ana_99 differs on rows_written")):
            text = open(D("export", name)).read()
            assert old in text
            open(D("export", name), "w").write(text.replace(old, new)); refused(word)
            open(D("export", name), "w").write(text)
        grp.execute("update roots set funding_tx='0x0b', funding_block=95, funding_value=20000000 where id=1"); grp.commit(); refused("first transfer differs")
        grp.execute("update roots set root=? where id=1", (K2,)); grp.commit(); refused("link not found again")
        grp.close()
    print("ana_100 selftest ok")


if __name__ == "__main__":
    _selftest() if sys.argv[1:] == ["selftest"] else main(sys.argv[1:])
