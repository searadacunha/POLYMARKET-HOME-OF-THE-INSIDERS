"""Where did a held-out (TEST) account of the benchmark appear before the protocol was frozen?

Reads every transcript of the sessions that worked on the mission (main loops and their sub-agents) and reports each
block that cites a TEST address, with the truth-table markers found in the same block. Every digit of the printed
context is masked: this scan must not itself show a held-out value. Read-only.

An address is found by its first 10 characters, or written short (0x, 4 to 9 hex digits, an ellipsis, and possibly its
last digits). It does not see an alias ("W4"), a value shown without an address, a file that is not a transcript of the
sessions given, nor anything displayed after it ran.

usage: exposure_scan.py REPO OUT.json SESSION_ID [SESSION_ID ...]
"""
import csv
import glob
import hashlib
import json
import os
import re
import sys

repo, out_path, sessions = sys.argv[1], sys.argv[2], sys.argv[3:]
BASE = os.path.expanduser("~/.claude/projects")
TRUTH_FILES = ("wallet_summary", "wallet_position_summary", "ledger_results", "archived_vs_chain", "position_ledger", "wallet_ledger")
TRUTH_FIELDS = ("trading_pnl", "net_position_pnl", "realized_pnl", "unrealized_pnl", "cash_pnl", "non_trading_cash", "collateral_reconciled",
                "inventory_value", "remaining_inventory", "archived_total_pnl")


def split_of(address):
    return "DEV" if int(hashlib.sha256(address.lower().encode()).hexdigest()[:8], 16) % 3 == 0 else "TEST"


accounts = [r["account"].lower() for r in csv.DictReader(open(f"{repo}/investigations/data-completion-20261123/results/wallet_summary.csv"))]
test = {a for a in accounts if split_of(a) == "TEST"}
prefixes = {a[:10]: a for a in test}
needle = re.compile("|".join(re.escape(p) for p in prefixes))
SHORT = re.compile(r"0x([0-9a-f]{4,9})(?:\u2026|\.{3})([0-9a-f]{0,8})")


def short_forms(text_lower):
    """TEST addresses written short in the text. A form that fits more than three accounts names none of them."""
    found = set()
    for head, tail in SHORT.findall(text_lower):
        fits = [a for a in test if a[2:].startswith(head) and a.endswith(tail)]
        if len(fits) <= 3:
            found.update(fits)
    return found


def blocks(obj):
    content = obj.get("message", {}).get("content")
    for b in ([{"type": "text", "text": content}] if isinstance(content, str) else (content or [])):
        if not isinstance(b, dict):
            continue
        if b.get("type") == "text":
            yield "text", b.get("text", "")
        elif b.get("type") == "thinking":
            yield "thinking", b.get("thinking", "")
        elif b.get("type") == "tool_use":
            yield "tool_use", json.dumps(b.get("input"), ensure_ascii=False)
        elif b.get("type") == "tool_result":
            c = b.get("content")
            yield "tool_result", c if isinstance(c, str) else " ".join(x.get("text", "") for x in (c or []) if isinstance(x, dict))


report = {"test_accounts": len(test), "sessions": sessions, "files_scanned": 0, "hits": [], "truth_file_reads_without_test_address": []}
for sid in sessions:
    files = glob.glob(f"{BASE}/*/{sid}.jsonl") + glob.glob(f"{BASE}/*/{sid}/subagents/**/*.jsonl", recursive=True)
    for path in sorted(files):
        report["files_scanned"] += 1
        short_name = path.replace(BASE + "/", "")
        for n, line in enumerate(open(path, errors="replace")):
            low = line.lower()
            cites_truth_file = any(t in low for t in TRUTH_FILES)
            if not cites_truth_file and not needle.search(low) and not SHORT.search(low.replace("\\u2026", "\u2026")):
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            for kind, text in blocks(obj):
                tl = text.lower()
                found = sorted(set(needle.findall(tl)))
                short = sorted(short_forms(tl) - {prefixes[p] for p in found})
                files_cited = sorted(t for t in TRUTH_FILES if t in tl)
                if short and not found:
                    first = SHORT.search(tl).start()
                    report["hits"].append({"file": short_name, "line": n, "ts": obj.get("timestamp"), "role": obj.get("type"), "block": kind,
                                           "test_addresses": short, "written_short": True, "truth_files": files_cited,
                                           "truth_fields": sorted(f for f in TRUTH_FIELDS if f in tl), "block_chars": len(text),
                                           "context_masked": re.sub(r"\d", "#", text[max(0, first - 260):first + 420].replace("\n", " | "))})
                if found:
                    first = tl.find(found[0])
                    # a value is exposed only when a truth field name or a truth file sits in the same block
                    report["hits"].append({"file": short_name, "line": n, "ts": obj.get("timestamp"), "role": obj.get("type"), "block": kind,
                                           "test_addresses": [prefixes[p] for p in found] + short, "truth_files": files_cited,
                                           "truth_fields": sorted(f for f in TRUTH_FIELDS if f in tl), "block_chars": len(text),
                                           "context_masked": re.sub(r"\d", "#", text[max(0, first - 260):first + 420].replace("\n", " | "))})
                elif files_cited and kind == "tool_use":
                    report["truth_file_reads_without_test_address"].append({"file": short_name, "line": n, "ts": obj.get("timestamp"),
                                                                            "truth_files": files_cited, "command_masked": re.sub(r"\d", "#", text[:700])})
json.dump(report, open(out_path, "w"), indent=1)
by_file = {}
for h in report["hits"]:
    by_file.setdefault(h["file"], []).append(h)
print("TEST accounts:", len(test), "| files scanned:", report["files_scanned"], "| blocks citing a TEST address:", len(report["hits"]),
      "| tool calls citing a truth file without a TEST address in the call:", len(report["truth_file_reads_without_test_address"]))
for f, hs in by_file.items():
    print("==", f, len(hs))
    for h in hs:
        print("  line", h["line"], h["ts"], h["role"], h["block"], "addresses", [a[:10] for a in h["test_addresses"]], "files", h["truth_files"], "fields", h["truth_fields"])
