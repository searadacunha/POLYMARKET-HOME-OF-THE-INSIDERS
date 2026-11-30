| File | SHA-256 | Role |
|---|---|---|
| `sources/analysis_plan.md` | ad23b48536b6a04b6ebde58ba001fed947fdc1ebedbc1c0a28b697c5e4cb58b9 | The frozen plan |
| `sources/rubric.json` | 40b7d08eb613478bc96ff96807f58bfc6dfca0c31bd4175e6e532b84e3e06675 | The frozen rubric: 28 categories, 121 sub-capabilities, five tiers |
| `sources/PROTOCOL.lock` | 7d77d5f9097e65ff3cc50fd37f9389bdb5ebd6119b89e215713f89d70155e37b | The freeze: the four frozen files with their hash |
| `sources/code/ana_10_aggregate.py` | d3c404501e98fa49511f64c09dbc764a3bf16f2ea3474568d52be2922126e9c8 | The frozen aggregation and the verdict rule |
| `sources/controles/synthetic.md` | deca46864774d0c24793807d0e9d361e3b40d1822566f9df64d32a03870371cc | Output of the controls of the aggregation |
| `sources/amendements/001-20261127.md` | 309faaa0d27c4550b3153b0f3f70963f6ee42785c24a2b03f43a678a1fa2e418 | Amendment 001: the supplementary set and the two populations |
| `sources/amendements/002-20261127.md` | 0f8319b087c60823b3e470b03c1e710144317c097909068bba75b941d3ada2b5 | Amendment 002: the exploratory overall score |
| `sources/amendements/003-20261129.md` | cab52f2e2417232b56ec292183da45fd0a0f9691bd40313cb19346cfa87eb5a0 | Amendment 003: the blind adjudication and the later commit |
| `sources/derived/extended/rows.jsonl` | 1e0812e44db9d6676ed978ac0859e9c5776d4381620f3ce6cf012baeb58384c8 | The evidence table of the extended population: one line per project and per scored sub-capability, with its pointers |
| `sources/derived/extended/verdict.json` | 9c0106a0944187610b95a774467effc3dced5775124bffe26b8d7acac3b66c0d | Verdict of every category at the three commits, extended population |
| `sources/derived/extended/variants.json` | 6b75701be25058f7bf77757273a65eda3c7b00509133a39101adbeaee538a029 | The three robustness variants of the plan, extended population |
| `sources/derived/extended/explore.json` | a5d403c3dd4d37d74484fedbe327ee224ee77f8f9a14044cef6bbd01c32f02dc | The exploratory overall score, extended population |
| `sources/derived/frozen/rows.jsonl` | 8e1f10631c3768890b49e7ffc4053ddcf56c60a21d917e90d8b346d898ac85b8 | The evidence table of the plan's population of 30 |
| `sources/derived/frozen/verdict.json` | 8fc8357a62148fbc7590066c50ee6474ac115a353eac0a8c154d5c4a10fb04f3 | Verdict of every category at the three commits, plan's population |
| `sources/derived/frozen/variants.json` | 42fa47deeab7a58d854d1d7b3e73abbfec8f0916a5d4317d67b98b7994c1ab43 | The three robustness variants of the plan, plan's population |
| `results/results.md` | fe4bb95262598eda2a08232db1d766b45661f30fe7fe96141481880c45ab23ac | Generated results |
| `results/self/scores/head_reviewed.json` | 40fd34fdc9299ccfc894a9c67de4ab2c6591fffb4c385c0172d70f7796e99c41 | The rows of this repository at the latest scored commit, after the review |
| `results/self/review/paired/applied.json` | e7488f6463a2a831a322c5a4c2cbbfc9c8073485206d16afe8b70a3a4faabbce | The blind adjudication and what it changed |
| `results/collection/review_plan.json` | 53421fc29724918dd1dfd5f9e5d589201a904104fd64afb817636eb13f73b47e | The order of review and the rule that admits each project |
| `results/collection/accounting.json` | a631f5b4c8be0bb3c4783f32e98014ad42836362d3aab49a0afcd097919ea65e | Accounting of the search, by source |
| `scripts/verify.py` | ce7ce8ff911377d3abc358e90d0563b36bc2cf647f745dcaf88f062e95f2581a | Offline re-check of the lock, the controls, the verdicts and the variants |
