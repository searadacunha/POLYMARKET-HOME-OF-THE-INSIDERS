"""The DEV / TEST split of the benchmark, fixed before any ground-truth row of a TEST account is read.

An account is DEV when the first 8 hex digits of sha256(lower-case address) are divisible by 3, TEST otherwise:
about one third for development, two thirds held out. The rule depends on the address only.
"""
import hashlib


def split_of(address):
    return "DEV" if int(hashlib.sha256(address.lower().encode()).hexdigest()[:8], 16) % 3 == 0 else "TEST"
