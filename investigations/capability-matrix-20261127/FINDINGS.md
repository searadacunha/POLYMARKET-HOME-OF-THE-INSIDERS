## F-001 | CONFIRMED | Under a rule frozen before any other project was read, the claim that this repository is the reference among public Polymarket investigation projects is not supported: at its latest scored commit it is first with a robust margin in 5 of the 28 categories, where the rule asks for 20, and behind in 3
- Sources: results/results.md ; sources/derived/extended/verdict.json ; sources/derived/frozen/verdict.json ; sources/analysis_plan.md ; sources/PROTOCOL.lock ; scripts/verify.py
- Method: A rubric of 28 categories and 121 sub-capabilities, a plan and an aggregation code frozen on 2026-11-27, before the source of any other project was read. Every row is scored from source at a recorded commit and carries a file and a line range. The rows of this repository were given to reviewers who could only lower them, the rows of the other projects to reviewers who could only raise them. The verdicts are computed by the frozen code on the published evidence table and recomputed offline by the verifier.
- Limits: The evaluator works for the owner of this repository and is not independent. The verdict follows from the rows by a frozen rule; the rows are readers' judgements. The count is the one of the extended population of amendment 001 (49 projects read in full, 385 at screen level); in the plan's population of 30 the same commit is first in 5 and behind in 2. The verdict is the same at the three commits scored.
- Links: none

## F-002 | CONFIRMED | The rule counts every project that was screened and not read as good as it claims, which puts the best other score at 3.00 or more in 27 of the 28 categories and asks 3.25 of this repository there; without that allowance it leads in 13 categories, ties in 12 and is behind in 3
- Sources: results/results.md ; sources/derived/extended/variants.json ; sources/analysis_plan.md
- Method: Optimistic reading written in the frozen plan: an unread claim and an implemented, untested row of another project count 3. The count without the allowance is variant (b) of the plan, reported and never used to decide.
- Limits: 385 projects are at screen level. FIRST needs S >= 3.25. In a category of 3 or 4 sub-capabilities that is one validated row and the others tested; in a category of 5 sub-capabilities (C01, C02, C07, C09, C10, C16, C18, C19, C24, C28) one validated row and four tested rows score only 3.20, so two validated rows are required. Variant (a), the five repositories named in the brief alone, gives 23 categories first; it ignores every other project and decides nothing.
- Links: none

## F-003 | SUPPORTED | At its latest scored commit another project is scored ahead of this repository in three categories: anomaly detection, false-positive control, and security and maintainability
- Sources: results/results.md ; sources/derived/extended/verdict.json ; sources/derived/extended/rows.jsonl ; results/self/scores/head_reviewed.json
- Method: A category score is the mean of the tiers of its sub-capabilities. Behind means that the best other project, as scored, is ahead by a quarter of a tier or more.
- Limits: Each of the three rests on rows where readers applied the tier definitions differently. Rows C13d and C20d of this repository are kept at tier 2, where a blind adjudicator gave 3 on the same evidence. In security and maintainability the reader of the leading project gave tier 3 to its maintenance and licence rows, citing the evaluator's own lookup as the test, where the readers of this repository gave 2 to the same kind of fact. No step of the plan lowers a row of another project. The adversarial review can only lower rows of this repository; the paired adjudication of amendment 003 raised five of them at `dc96e27` and lowered none, which is why that commit is FIRST in 5 categories rather than 3. In the plan's population of 30 the third category is tied.
- Links: none

## F-004 | SUPPORTED | Among the 47 projects read in full that the plan ranks overall, this repository has the highest mean category score under every weighting tried: 3.01 against 1.64 for the next project at its latest scored commit
- Sources: results/results.md ; sources/derived/extended/explore.json ; sources/amendements/002-20261127.md
- Method: Exploratory analysis of amendment 002, written after some results had been seen: unweighted mean of the 28 category scores, the same with equal weight per sub-capability, with investigation categories counted twice, and under 10,000 random weightings.
- Limits: Exploratory, and it changes no verdict. It compares this repository with the projects that were read and says nothing about the 385 that were not. A mean of ordinal tiers is a summary, not a measurement. A project that covers few of the 28 categories scores low on a mean over all of them, whatever the quality of what it covers.
- Links: none

## F-005 | CONFIRMED | The reviewers refused the ledger benchmark as a validation against an independent source: of the 67 rows scored again at the latest commit they lowered 11, among them every position and P&L row that had been given the top tier
- Sources: results/results.md ; results/self/scores/head_reviewed.json ; results/self/review/head-refute-1/result.json ; results/self/review/head-refute-2/result.json
- Method: Amendment 003: the rows that cite a file added or changed since the previous scored commit are scored again by a scorer that did not write the code, then given to two reviewers who may only lower them.
- Limits: The reason given is that the truth of the benchmark was built by the same author and that its raw chain logs are not in the repository. The benchmark itself stands as an acceptance check on its cohort; see its own investigation.
- Links: ledger-benchmark-20261128:F-001

## F-006 | CONFIRMED | Two scorers gave different tiers to 13 sub-capabilities whose evidence is byte-identical in the two commits they scored, and a blind adjudication raised 5 of them (and lowered none)
- Sources: results/results.md ; results/self/review/paired/paired_report.json ; results/self/review/paired/applied.json ; sources/amendements/003-20261129.md
- Method: Git blob identifiers of every cited file compared between the two commits. An adjudicator who saw no tier, no scorer note and no commit name read the union of the pointers and gave one tier. A row changed only where the two commits still differed after the adversarial review, and never above a tier that a scorer had given and the reviewer had left standing.
- Limits: The adjudication rule was written before any adjudication was run, and after the two scorings had been seen. On 8 of the 13 the two rows were already equal after the review and nothing changed, although the adjudicator gave a higher tier on 6 of them.
- Links: none

## F-007 | SUPPORTED | Between the commit that preceded this study and the latest scored commit, the categories in which another project is ahead went from 11 to 3 and the ties from 6 to 12; the count of robust first places remains 5, but the set changed
- Sources: results/results.md ; sources/derived/extended/verdict.json
- Method: The same frozen rule applied to three commits of this repository against the same extended population.
- Limits: The three commits were not scored by the same scorers, and one tier on one row moves a category by 0.20 to 0.33. The improvements were made knowing the rubric. FIRST at `f1bdbbc` is {C01, C03, C04, C05, C22}; at `ecbc685` it is {C03, C04, C05, C11, C22}. Without the five rows that the paired adjudication raised at `dc96e27`, the FIRST count at that middle commit would have been 3, not 5; the latest-commit count does not depend on those raises. The count of robust first places cannot rise without validations against an independent source that the reviewers accept.
- Links: none

## F-008 | CONFIRMED | Reading the 19 projects of the first group of the supplementary set, the projects with at least 20 stars and 6 claimed categories that the plan's cap had left out, changed the verdict of two categories at the latest scored commit and no overall verdict: one lead became a tie and one tie became a category behind
- Sources: results/results.md ; sources/amendements/001-20261127.md ; results/collection/review_plan.json ; sources/derived/extended/verdict.json ; sources/derived/frozen/verdict.json
- Method: The supplementary set and its order were fixed by amendment 001 from screen-level fields, before any of its projects was read. Each project is read and reviewed like the 30 of the plan, and counts as read only once its review is done.
- Limits: 19 projects of the supplementary set are not read yet and count as unread claims. The two categories are ease of installation and security and maintainability; two others, historical coverage and dataset quality, keep their verdict with a higher best other score.
- Links: none

## Missing to conclude

- The 19 projects of the supplementary set that are not read yet, and the projects left at screen level.
- An evaluator who does not work for the owner of this repository, and a second reading of the other projects' rows: no step of the plan lowers a row of another project.
- The sources the plan lists and the search did not reach: Dune, SSRN and the publications of the commercial vendors.
- A run of the other projects: none was executed.
- A scoring of the commits made after the latest scored commit.
