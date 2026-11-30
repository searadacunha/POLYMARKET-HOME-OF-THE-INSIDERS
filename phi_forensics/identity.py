"""Canonical form of an address or 0x-hex id for joins and set membership.

0x-hex (EVM addresses and transaction hashes, with a 0x or 0X prefix) is
case-insensitive and is lowercased. Anything else, including Base58 (Solana
addresses and signatures), is returned unchanged: two strings that differ only
by case are distinct and must not be merged. None is returned as None.

This module has no package imports so cluster, addresses and funding can all
use it without a cycle.
"""
import re

_EVM_HEX = re.compile(r"^0[xX][0-9a-fA-F]+$")


def identity(address):
    """Canonical form of an address or 0x-hex id for joins and set membership."""
    if address is None:
        return address
    text = address if isinstance(address, str) else str(address)
    return text.lower() if _EVM_HEX.fullmatch(text) else text
