# Ratification of amendment 001, 2026-11-14 UTC

resultats_vus: oui

This file changes no method, no file of the freeze and no number. It records the owner's decision on amendment 001
and the true times of that amendment, whose own file cannot be edited: an amendment is never rewritten.

- Decision: amendment 001 is RATIFIED by Benjamin. Instruction of 14 November 2026, given in session between 19:05 and
  19:28 UTC: ratify 001 and document its dates faithfully. Until then the amendment was a decision of the agent that
  wrote it, and was presented as such in the pull request.
- If results were seen: all of them, when the amendment was written and when it was ratified.
- The amendment ratified: `amendements/001-2026-11-14.md`, sha256
  `94e373df20610c704a92f82739a430205026bdb44a5b742d453c98fab79aff95`; the script it added,
  `code/ana_98_control_exclusions.py`, sha256 `470ae289114d5b917b31291091f541eeb11a9e24048be2c2bcfc8a70c52f6348`.
- Times, 14 November 2026, UTC, each with its source:
  - 17:12:40, the study is frozen (`PROTOCOL.lock`, `gele_le_utc`; sha256 of the lock before any addition
    `c9bccee620967984a08e629adb352d115d89307519fcd994db197dcc4baad50f`);
  - 17:13:24, last line of the registry (`registre/tests.jsonl`); 17:13:25, `derived/verdict.json` is written: every
    result of the study existed from that second;
  - 17:21:21, `amendements/001-2026-11-14.md` and `code/ana_98_control_exclusions.py` are created (creation times of
    the two files);
  - 17:21:22, `gel.py ajouter` adds the script to the freeze (`PROTOCOL.lock`, first entry of `ajouts`; sha256 of the
    lock after it `2bf040a54e373137f909122743d76ddc82663c965047570cd26311ec547ec078`).
- Correction of a date: the header of amendment 001 reads "17:40 UTC". That time is wrong; it was typed by hand. The
  amendment was written and registered at 17:21 UTC, eight minutes after the results existed, as its line
  `resultats_vus: oui` says. No test ran between the freeze and the amendment other than the frozen computation of
  17:13.
- What amendment 001 did, unchanged by this ratification: one export script, which applies the rule of
  `tests_lib.split` to the rows of `ana_95_export.py` so that the published `verify.py` can recompute the T2
  difference of C7 and M3. No frozen file, test, population, threshold or verdict changed; the script computes no test
  and writes no registry line.
- Who decided: Benjamin.
- Consequence: none on any result. Amendment 002 and every earlier hash of the freeze are unchanged.
