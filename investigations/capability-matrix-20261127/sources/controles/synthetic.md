# Positive controls of the aggregation and verdict code

Command: `python3 -I code/ana_10_aggregate.py selftest`, run 2026-11-27T08:03:16Z before the freeze, on synthetic rows only.

```
ok   FIRST: self 4.00 against a rival tested at 3.00
ok   LEAD_NOT_ROBUST: self 3.00 against a rival implemented at 2.00 (optimistic 3.00)
ok   LEAD_NOT_ROBUST: self 3.00 against an unread README claim (base 1.00, optimistic 3.00)
ok   FIRST: an unread system that does not claim the category counts 0
ok   TIED: self 3.00 against a rival at 3.00
ok   TIED: a difference of 0.20 is below the resolution of 0.25
ok   BEHIND: self 2.00 against a rival at 3.00
ok   a closed platform never enters the ranking
ok   a dataset is ranked in C18
ok   a dataset is not ranked outside C17 and C18
ok   a claimed tier whose source was read stays at 1 in the optimistic score
ok   a claimed tier whose source was not read counts 3 in the optimistic score
ok   an MCP server is ranked like a repository
ok   a category review owes rows only for the categories it claims
ok   tier 2 without evidence is refused
ok   tier 3 without a test or run pointer is refused
ok   tier 4 without a validation pointer is refused
ok   an unknown sub-capability is refused
ok   a score for an undeclared system is refused
ok   a full review with a missing row is refused
ok   this repository with a missing row is refused
ok   a category review missing a claimed sub-capability is refused
ok   overall: 20 FIRST and 0 BEHIND is SUPPORTED
ok   overall: 19 FIRST and 0 BEHIND is NOT_SUPPORTED
ok   overall: 27 FIRST and 1 BEHIND is NOT_SUPPORTED
ok   overall: nothing above the rival is NOT_SUPPORTED
ok   two snapshots of this repository are judged separately
ok   the rubric has 28 categories and 121 sub-capabilities
28/28 controls pass
```

No real system had been scored when these controls ran. Power is not applicable: the plan states the resolution of the instrument (0.25) instead.
