"""Per-asset NEX state machine, following the 2026-12-16 sequencing contract.

Only websocket snapshots establish baselines. Decisions refer to receipt times;
the caller archives raw frames and reconnects when `resync` is true.
"""
from decimal import Decimal, InvalidOperation

from .decode import apply_levels, book_from_row, book_summary


def _level(row):
    price, size = Decimal(str(row["price"])), Decimal(str(row["size"]))
    if not price.is_finite() or not size.is_finite() or not 0 <= price <= 1 or size < 0:
        raise ValueError("invalid book level")
    return {**row, "price": format(price.normalize(), "f"), "size": format(size.normalize(), "f")}


class Books:
    def __init__(self, assets, received):
        self.assets = tuple(assets)
        self.slots = {}
        self.reset(received)

    def reset(self, received):
        self.slots.clear()
        self.slots.update({asset: {"status": "quarantined", "since": received,
                                  "epoch": "", "seq": 0} for asset in self.assets})

    def quarantine(self, received, reason):
        for slot in self.slots.values():
            slot["since"] = slot.get("since", slot.get("last_received", received))
            slot["status"] = "quarantined"
            slot["reason"] = reason

    def consume(self, row, received):
        asset = str(row.get("asset_id") or "")
        kind = row.get("event_type")
        decision = {"asset_id": asset, "event_type": kind, "received": received,
                    "epoch": row.get("epoch"), "seq": row.get("seq"), "resync": False}
        if asset not in self.slots or kind not in {"book", "price_change"}:
            return {**decision, "action": "unrelated"}
        slot = self.slots[asset]

        def gap(reason):
            slot["since"] = slot.get("since", slot.get("last_received", received))
            slot.update(status="quarantined", reason=reason)
            return {**decision, "action": reason, "resync": True,
                    "quarantine_start": slot["since"]}

        epoch, seq = row.get("epoch"), row.get("seq")
        if epoch is None:
            epoch, seq = "", 0
        elif not isinstance(epoch, str) or not epoch or type(seq) is not int or seq < 0:
            return gap("invalid_cursor")
        try:
            if kind == "book":
                row = {**row, **{side: [_level(level) for level in row[side]] for side in ("bids", "asks")}}
                for side in ("bids", "asks"):
                    if len({level["price"] for level in row[side]}) != len(row[side]):
                        raise ValueError("duplicate numeric price in snapshot")
                if epoch and epoch == slot["epoch"] and seq < slot["seq"]:
                    return {**decision, "action": "stale_book"}
                interval = None
                if "since" in slot:
                    interval = {"start": slot.pop("since"), "end": received}
                slot.update(levels=book_from_row(row), epoch=epoch, seq=seq,
                            status="sequenced" if epoch else "baseline_unsequenced",
                            last_received=received, server_timestamp=row.get("timestamp"))
                return {**decision, "action": "snapshot", "closed_quarantine": interval}
            row = _level(row)
            if row["side"] not in {"BUY", "SELL"}:
                return gap("invalid_side")
            if slot["status"] == "quarantined" or "levels" not in slot:
                return {**decision, "action": "drop_until_snapshot"}
            if not epoch and slot["epoch"]:
                return gap("unsequenced_after_cursor")
            if slot["epoch"]:
                if epoch != slot["epoch"]:
                    return gap("epoch_change")
                if seq <= slot["seq"]:
                    return {**decision, "action": "duplicate_or_old"}
                if seq != slot["seq"] + 1:
                    return gap("sequence_gap")
            slot.update(levels=apply_levels(slot["levels"], row), epoch=epoch, seq=seq,
                        status="sequenced" if epoch else "baseline_unsequenced",
                        last_received=received, server_timestamp=row.get("timestamp"))
            return {**decision, "action": "apply"}
        except (KeyError, TypeError, ValueError, InvalidOperation):
            return gap("invalid_book_payload")

    def status(self):
        result = {}
        for asset, slot in self.slots.items():
            item = {k: v for k, v in slot.items() if k != "levels"}
            if "levels" in slot:
                item.update(book_summary({"asset_id": asset, **{
                    side: [{"price": p, "size": s} for p, s in slot["levels"][side].items()]
                    for side in ("bids", "asks")}}))
            result[asset] = item
        return result
