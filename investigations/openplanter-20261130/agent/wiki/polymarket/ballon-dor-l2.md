# D2 · Ballon d'Or 2026 : Base, Arbitrum et Optimism lus pour les 11 dossiers ; aller-retour ChangeNOW du financeur de brace227

Dépôt concerné : `searadacunha/Polymarket-Home-of-the-Insiders` (version lue : `origin/main` `ed249d8`).
Date : 12/11/2026. Agent : Claude Code (Opus 5.5).

## D2a · Aucun transfert direct ni contrepartie commune entre les 11 dossiers sur Base, Arbitrum et Optimism

- **Statut : RÉFUTÉ** pour l'hypothèse « un lien direct entre dossiers existe sur ces trois chaînes » (dans la couverture de Blockscout, sans troncature).
- **Entités** : les 40 adresses EVM des 11 dossiers, prises telles quelles dans `pairs.json["nodes"]` du dépôt.
- **Ce qui est nouveau** : `investigations/ballon-dor-flow-trace/STATUS.md` déclare « BSC and Base: no free history. `base.blockscout.com` answers with an anti-bot check ». Le 12/11/2026 l'API Blockscout de Base répondait ; les trois chaînes ont été lues pour les 40 adresses.
- **Résultat** : 24 arêtes retenues (ETH natif et jetons officiels USDC, USDbC, USDC.e, USDT, WETH, DAI, wstETH) ; 0 transfert direct entre dossiers ; 0 contrepartie commune à deux dossiers ; 0 adresse tronquée (pagination complète). Les transferts écartés sont des NFT de pourriel, des jetons d'airdrop et des faux USDC à homoglyphes (`ꓴ឵ՏᎠ឵Ꮳ`, `ÚSDС`), audit dans le journal d'exécution.
- **Sources primaires** : réponses brutes `sources/pm_ballon_l2/*.json.gz` (index `sources/pm_ballon_l2/INDEX.jsonl`, sha256 par réponse) ; résultats `resultats/pm_ballon_l2/{edges,direct,shared,coverage}.csv`.
- **Reproduction** : `python3 scripts/pm_ballon_l2.py` (relit l'archive, sinon interroge Blockscout).
- **Limites** : BSC toujours sans source gratuite (non lu) ; Blockscout est une source unique d'indexation ; « aucune interaction » veut dire aucune interaction indexée.
- **Hypothèses alternatives** : des liens peuvent exister sur BSC, sur Solana au-delà de ce que le dépôt a lu, ou hors chaîne.
- **Confiance** : élevée pour l'absence de lien direct sur ces trois chaînes (lecture exhaustive) ; nulle pour BSC.

## D2b · Le versement ChangeNOW reçu sur Ethereum par `0x3eaef6d5` le 17/12/2024 est son propre ETH passé de Base à Ethereum par ChangeNOW

- **Statut : SOUTENU** (chaque transaction est CONFIRMÉE on-chain ; l'appariement des deux jambes d'un ordre ChangeNOW repose sur la séquence et les montants, l'ordre n'étant pas public).
- **Contexte publié** : `changenow-proof:F-013` (MASTER_REPORT.md l. 203) : la clé de brace227 reçoit 291,317423 USDT de `0x3eaef6d5e91ecf7b7623eb19978e145ebd417013`, que ChangeNOW (`0xdd3d72c5…`) a payé ; `walk_edges.csv` l. 49 classe `0xeba88149…` → `0x3eaef6d5` (0,0076965 ETH, 17/12/2024 02:14:47) comme un financement.
- **Ce qui est nouveau (Base, jamais lu)** :

| UTC 17/12/2024 | Chaîne | De | Vers | Montant | Transaction |
|---|---|---|---|---|---|
| 01:45:43 | Base | `0x1b1d2149d656f8ca33fb633e6f642b5a2426b53d` (ChangeNOW, étiquette Blockscout ; 672 798 tx) | `0x3eaef6d5…` | 0,0027463 ETH | `0xc52d83c13c7c39cfbadb014f76d0d1b9fae3776b852438041b9ae99488e8650b` |
| 01:54:17 | Base | idem | `0x3eaef6d5…` | 0,00274595 ETH | `0xb4197dab4efc3472fcf4014518660b8d3a92500bbdfba95687f30cf604b1356c` |
| 01:59:45 | Base | idem | `0x3eaef6d5…` | 0,00274903 ETH | `0x0b3e4d32b4ff930cc949b30d9f39045d492bf52798081adc968f30bbc844cc46` |
| 02:10:49 | Base | `0x3eaef6d5…` | `0x4450ff76f8bea943aca0e61208be7328da6f1d8f` (2 transactions en tout) | 0,008 ETH | `0x92d8fce2c7835a2eb13f936419520874a1b2bfed6ddd93360ba9e7ca01bed9af` |
| 02:14:11 | Base | `0x4450ff76…` | `0x1b1d2149…` (ChangeNOW) | 0,00798298 ETH | `0xee338bdbba66bad7c6e36b75a5841e1294b418396c400b11bb4395bfda95b28b` |
| 02:14:47 | Ethereum | `0xeba88149…` (ChangeNOW 16 / Hot Wallet 4, déjà dans le dépôt) | `0x3eaef6d5…` | 0,0076965 ETH | `0x33b619fee777c198b71afda8822c149a3f0f5d5550be1466a2252119f690ca47` (walk_edges.csv l. 49) |

- **Lecture** : `0x4450ff76` se comporte comme une adresse de dépôt ChangeNOW à usage unique (reçoit, puis reverse 36 s avant le paiement Ethereum). L'arête « financement » `0xeba88149 → 0x3eaef6d5` est donc la sortie d'un ordre payé par `0x3eaef6d5` lui-même : pas un financement par un tiers.
- **Ce que cela change** : rien sur la clé de brace227 (le lien avec ChangeNOW reste indirect, F-013) ; cela montre que son financeur `0x3eaef6d5` utilise ChangeNOW comme passerelle entre chaînes pour ses propres fonds, en plus des paiements déjà connus.
- **Hypothèses alternatives** : deux ordres sans rapport qui se suivent à 4 min (peu probable : montants 0,008 → 0,0076965, soit 3,8 % de frais, et adresse de dépôt à usage unique) ; étiquette ChangeNOW de `0x1b1d2149` à source unique (Blockscout).
- **Reproduction** : `python3 scripts/pm_ballon_l2.py` puis lecture de `resultats/pm_ballon_l2/edges.csv` ; la jambe `0x4450ff76 → 0x1b1d2149` est dans les réponses archivées de `sources/pm_ballon_l2` (adresse /transactions).

## D2c · Observation non résolue : avance de frais par le « service 1 % » sur la clé de WenZhuanBuPei (Arbitrum)

- **Statut : NON RÉSOLU.** Le 27/10/2026, `0x3ab2206b98b01ba256dbdd4c50208bf17ab27d50` envoie 0,00001 ETH à `0xe820ecb3c6f48a420a5538046cab73d2f40987cd` à 22:58:08, deux secondes avant que cette adresse lui transfère 27 724,00 USDC (22:58:10, transaction connue `0xa06fecae…`), et reçoit 0,000008 ETH en retour dans la même seconde ; 0,79 USDC restent sur `0xe820ecb3`.
- **Deux lectures** : adresse de dépôt gérée par le service (avance de frais puis balayage) ; ou portefeuille d'utilisateur piloté par une application qui demande au service d'avancer les frais. Le montant rond (27 724,00 et non le solde) penche vers un choix humain. Non tranché, aucune conclusion.
- **Pièges vus au même endroit** : micro-transferts de 0,000027 USDC officiels depuis des adresses sosies `0x3ab2edbf…` et `0x3ab2f1e0…` (empoisonnement), écartés.

## Cross-Reference Potential

- **Blockscout** : voir la fiche liée dans l'index.
