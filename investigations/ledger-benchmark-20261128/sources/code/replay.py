"""The readers the package calls, answered from the archived inputs of one account: nothing touches the network.

Used to run the shipped functions of phi_forensics (investigate.wallet_ledger, funding.cash_flows) on the same bytes
at every run. What was not archived is answered empty and named here: the platform's list of current positions.
"""
import gzip
import json
from pathlib import Path


def load(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


class Replay:
    def __init__(self, study, account):
        data = Path(study) / "data"
        self.api = load(data / "api_rows" / f"{account}.json.gz")
        self.chain = load(data / "chain_rows" / f"{account}.json.gz")
        self.catalogue = load(data / "catalogue" / f"{account}.json.gz")
        funding = data / "collateral_full" / f"{account}.json.gz"
        self.collateral = load(funding) if funding.exists() else None
        if not self.api["account"] == self.chain["account"] == self.catalogue["account"] == account:
            raise ValueError(f"archives of {account} name another account")
        self.account, self.cutoff, self.requests = account, self.api["cutoff_ts"], []

    def clock(self):
        return self.cutoff

    def head(self):
        return self.chain["to_block"]

    def block_time(self, number):
        if number != self.chain["to_block"]:
            raise ValueError("only the time of the end block is archived")
        return self.cutoff

    def block_at(self, timestamp):
        """The block a search on a live node returns for `timestamp`, answered from the archive.

        The package asks it for the times of the account's first and last rows. A row is a transaction of the account,
        so its block is the block of the account's own log at that time: the latest archived log at or before the
        timestamp gives it. With no log that early, the start of the archived scan is returned, which is earlier.
        """
        blocks = [r["block"] for name in ("collateral_in", "collateral_out", "tokens_in", "tokens_out") for r in self.chain[name]
                  if r["ts"] <= timestamp]
        return max(blocks) if blocks else self.chain["from_block"] + 10

    def activity(self, wallet, start=None, end=None, kind=None, max_rows=200_000):
        self._mine(wallet)
        rows = [r for r in self.api["activity"]["rows"] if (end is None or r["timestamp"] <= end) and (kind is None or r.get("type") == kind)]
        return {"rows": rows[:max_rows], "complete": len(rows) <= max_rows, "pages": 0}

    def _mine(self, address):
        if address.lower() != self.account:
            raise ValueError("this replay holds one account")

    def _rows(self, name, from_block, to_block):
        to_block = self.chain["to_block"] if to_block is None else to_block
        if from_block < self.chain["from_block"] or to_block > self.chain["to_block"]:
            raise ValueError(f"blocks {from_block}-{to_block} were not archived for {self.account}")
        return {"rows": [r for r in self.chain[name] if from_block <= r["block"] <= to_block], "from_block": from_block, "to_block": to_block, "calls": 0}

    def transfers(self, address, direction, from_block=0, to_block=None, tokens=None):
        self._mine(address)
        if self.collateral is not None and from_block < self.chain["from_block"]:  # the full-history scan, when it was collected
            to_block = self.collateral["to_block"] if to_block is None else to_block
            rows = [r for r in self.collateral[f"collateral_{direction}"] if from_block <= r["block"] <= to_block]
            return {"rows": rows, "from_block": from_block, "to_block": to_block, "calls": 0}
        return self._rows(f"collateral_{direction}", from_block, to_block)

    def position_transfers(self, address, direction, from_block=0, to_block=None):
        self._mine(address)
        return self._rows(f"tokens_{direction}", from_block, to_block)

    def markets(self, conditions):
        return {c.lower(): self.catalogue["markets"][c.lower()] for c in conditions if c.lower() in self.catalogue["markets"]}

    def markets_by_tokens(self, token_ids):
        return {str(t): self.catalogue["tokens"][str(t)] for t in token_ids if str(t) in self.catalogue["tokens"]}

    def positions(self, wallet, max_rows=50_000):
        return {"rows": [], "complete": True, "pages": 0}  # not archived: the platform check of the ledger is not part of the benchmark
