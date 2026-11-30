# D1 · Nobel de la paix 2025 (dossier C7) : le « distributeur » est la clé propriétaire de 6741 ; 8 comptes financés par elle, et tous leurs retraits lui reviennent

Dépôt concerné : `searadacunha/Polymarket-Home-of-the-Insiders` (`origin/main` `ed249d8`).
Date : 12/11/2026. Agent : Claude Code (Opus 5.5). Vérification contradictoire : 3 agents indépendants (voir § Vérification).

## Statuts

| Affirmation | Statut |
|---|---|
| `0xe206961002feebd9edb152eed9b630a351874043` (F) a versé 372 521,54 USDC aux 8 comptes en 14 virements, entre le 09/10/2025 22:40:19 et le 10/10/2025 03:30:43 UTC | **CONFIRMÉ** |
| F est l'unique propriétaire du Safe du compte 6741 (seuil 1, Safe 1.3.0), y compris au bloc 77 472 527 du premier virement (22:40:19 UTC, avant l'annonce) | **CONFIRMÉ** (déjà présent dans les tables de la branche `research/global-insider-forensics-20261102`) |
| Les 16 retraits Relay des 8 comptes vont tous à F (15) ou à un autre compte du groupe (1) ; les entrées USDC de F sur Polygon égalent ses sorties au centime | **CONFIRMÉ** |
| Le compte nommé « aenews0 » est le proxy `0x4bac00c61a02275d681f3857cdc5ae315f1f7075` | **SOUTENU** (nom du profil public Gamma, choisi par l'utilisateur ; pas de seconde source) |
| Chaque profil a été créé de 45 s à 6 min avant son financement (6741 : 74 min) | **SOUTENU** (horodatage de base de données Gamma, pas le déploiement on-chain) |
| Une seule personne contrôle les 8 comptes | **NON RÉSOLU** : 7 des 8 Safe ont des clés propriétaires distinctes, jamais actives on-chain ; un groupe avec un trésorier commun n'est pas réfuté |
| Les comptes avaient une information privilégiée | **NON DÉMONTRÉ** : 7 des 8 ont acheté après la réévaluation publique du marché (≈ 22:55-23:00 UTC le 09/10) ; seul 6741 a acheté avant (voir § Chronologie) |

## Ce qui est nouveau, et ce qui ne l'est pas

- **Sur `main`**, les notes `research_notes/c5-c7-recovery-overlaps-2026-11-07/REPORT.md` et `c1-c7-primary-anchors-2026-11-07/REPORT.md` disent que le distributeur d'environ 250 000 $ « lacks the wallet address and transfers » et que « aenews0 » n'a pas de proxy.
- **Déjà dans le dépôt, hors `main`** : la branche publique `origin/research/global-insider-forensics-20261102` (commit `34ff284`, 03/11/2026) contient, dans des tables générées automatiquement, F comme clé propriétaire de 6741, ses virements directs vers des proxies listés (file `results/discovery/queue.json`), la source S et la trésorerie T (`results/FUNDERS_AND_EXITS.md`). Ces données n'avaient pas été reliées au dossier C7 : le dépôt se contredit entre cette branche et `main`.
- **Nouveau ici** : (1) la résolution du dossier C7 avec les 14 virements vérifiés ; (2) le nom des comptes pour trois proxies (aenews0, striketheboats, pinkuniforms ; `p8_wallets.csv` sur `main` n'a que leurs adresses) ; (3) la création en série des profils ; (4) la boucle complète des 16 retraits ; (5) la chronologie face au prix ; (6) l'origine du capital (vente de WBTC et de stETH par S, portefeuille actif depuis 2021).

## Les 8 comptes

| Compte | Proxy Polygon | Clé propriétaire (Safe) | Profil créé (UTC) | 1er financement (UTC) | Financé (USDC) | Coût Nobel avant 09:00 | Encaissé |
|---|---|---|---|---|---|---|---|
| 6741 (liste publique C7) | `0xa430506774f9efaf39903ee7e0db1351f66891ca` | **le financeur** | 2025-10-09 21:26:43 | 2025-10-09 22:40:19 | 90,000.00 | 38,787.06 | 80,439.75 |
| fmaduro (liste publique C7) | `0x1973177faa69b94b4afab818e612a7c05b3c01a9` | `0xb08e902e7b7cc28b6b0bb54fbae9b9db49b56c3a` | 2025-10-10 00:42:47 | 2025-10-10 00:43:33 | 44,000.00 | 2,410.37 | 27,021.49 |
| trumpdeservesit (liste publique C7) | `0x03f8aae7ae1687ef7e2d55e4429e72e9a95d8541` | `0x9693dc7dc0f11a98774f5e8478eacecadad66a80` | 2025-10-10 01:02:58 | 2025-10-10 01:04:15 | 30,000.00 | 10,286.32 | 21,189.74 |
| striketheboats | `0xa9c57a20cb8433a269976bb35eb872bd11380bd9` | `0x4a574d7287421221168bdf21847170b52b73e9d2` | 2025-10-10 01:09:45 | 2025-10-10 01:10:37 | 25,000.00 | 17,046.95 | 29,483.45 |
| aenews0 (liste publique C7) | `0x4bac00c61a02275d681f3857cdc5ae315f1f7075` | `0x1c19c01f86bc8a3c9661c4ad14a236f24d93717a` | 2025-10-10 01:30:21 | 2025-10-10 01:32:27 | 30,000.00 | 8,618.80 | 19,921.38 |
| madurowilllose (liste publique C7) | `0x8507124d416dd181ea552e01a0dfed19ab0b1086` | `0x6b0c628bbb36467517932a54036e657024dd7557` | 2025-10-10 01:45:08 | 2025-10-10 01:46:17 | 60,000.00 | 30,449.19 | 72,040.10 |
| pinkuniforms | `0x2612496ab8f1d774f116f28b50769971936c92de` | `0xd1faa93b03b17734249782ddfba8338bc7d1bc34` | 2025-10-10 03:06:07 | 2025-10-10 03:11:55 | 25,000.00 | 19,216.72 | 31,122.77 |
| dirtycup (liste publique C7) | `0x234cc49e43dff8b3207bbd3a8a2579f339cb9867` | `0xe388642738e84f52f28b12a65b905b3d214c2848` | 2025-10-10 03:25:58 | 2025-10-10 03:26:43 | 68,521.54 | 25,496.43 | 99,007.52 |

## Les 14 virements de F (USDC natif de Polygon, contrat `0x3c499c542cef5e3811e1192ce70d8cc03d5c3359`)

| UTC | Vers (compte) | USDC | Transaction Polygon |
|---|---|---|---|
| 2025-10-09 22:40:19 | 6741 | 40,000.00 | `0xe4dd2102d6dd649611557415aa28457e792c5abaac963e5a6fbb7a3b6f3e2516` |
| 2025-10-09 23:21:39 | 6741 | 30,000.00 | `0x6463dc7bd0b380ee6974582c5565b7e7e6a21d7d96443353dd08bdc3cbafcc71` |
| 2025-10-10 00:29:43 | 6741 | 20,000.00 | `0x120f592d2472e7151abb8090b274fbaae832bc3074b12ec6eb8d581a7de52637` |
| 2025-10-10 00:43:33 | fmaduro | 30,000.00 | `0xfd981aca74f1b9ae6e9cdb9a726c82d7d3d3a65876ca34b8ae4290562209b838` |
| 2025-10-10 01:02:07 | fmaduro | 10,000.00 | `0x1d72dd86fdbe2ea18151c75bb6639110d5febd8d638f2fb5a0143c380d8eb267` |
| 2025-10-10 01:02:17 | fmaduro | 4,000.00 | `0x09938359fc5ec14c01f07cd6dba4fad76dbdb45a2bb46c516d87f6b1283ff483` |
| 2025-10-10 01:04:15 | trumpdeservesit | 30,000.00 | `0x8ccc80d84f4cb1002fd9af6a96da6403fbc718602ee8703e78ddd379068efe36` |
| 2025-10-10 01:10:37 | striketheboats | 25,000.00 | `0xc463fe747ae655f8af92bedfcc1d00c3beb2e44ec68c0b14dbe4af4a9171c962` |
| 2025-10-10 01:32:27 | aenews0 | 30,000.00 | `0xf3366b67b279de1cfea9927defe085b6a8a2706e164361a2c2af529163b12251` |
| 2025-10-10 01:46:17 | madurowilllose | 30,000.00 | `0x36a7fc28b0ade3f6a56b48e716ddaf6a574ff671836919e1df6452875760b1d6` |
| 2025-10-10 01:59:35 | madurowilllose | 30,000.00 | `0x0c26ce2d91e2fb79833b9af97020ed15322c35e21e35d2f45de23971eccf1077` |
| 2025-10-10 03:11:55 | pinkuniforms | 25,000.00 | `0x78b680338af0a0a3a1f30ee7df88bf863dd4f1fa49505a4a83dbf95d021baff1` |
| 2025-10-10 03:26:43 | dirtycup | 20,000.00 | `0x1b6836d22eb515b8eba1f8a5cb9c7c0909ded9519d4b47f63a63d1a6dce12d9e` |
| 2025-10-10 03:30:43 | dirtycup | 48,521.54 | `0x837bb79029d2749c2d3085da352c668ab6fca5f9a454a0d6a6dd0e5ad8c6d9fb` |

## Les 16 retraits (ordres Relay, tous réussis)

| Créé (UTC) | Compte | Destinataire | USDC | Ordre Relay | Transaction d'entrée |
|---|---|---|---|---|---|
| 2025-10-10 00:28:03 | 6741 | financeur | 29,624.18 | `0x633419596e18a7e409eb469dda9e747a84f2bb08a719bff073467ca052d43eaf` | `0x9bed484b7108cd6a1453d8d776e8ad1f29f2b40565da8074fc77c527dffc6375` |
| 2025-10-10 01:30:11 | striketheboats | financeur | 7,109.46 | `0xda9589a4aab720c32f8534366dd9bb75aa8f9ee160647d0f8feeb8549bbf1840` | `0xbad886caa770283f91417ecc12ab6f9fcdcdcadd51edc04d5d51eff75a0143b2` |
| 2025-10-10 01:44:53 | fmaduro | financeur | 32,587.42 | `0x7cfd4729ebf7be8c9c0f7ddfe0d50ba0011b400a46fa84cc6720f3591ffc2fb9` | `0x443c2cceecef85d725bb31ea095e6ff886a6f28f6fda90ce1c317dbf2dfa3713` |
| 2025-10-10 02:37:49 | madurowilllose | financeur | 5,540.69 | `0x4f8ad0013a65c108dba4e32a0980b28ced69daacb5380f7f82076b4c0e6591af` | `0x488dd842c8149531d999cb4fb13f990a1d54f08e82c8e8518f939ebfc1c762c4` |
| 2025-10-10 03:09:07 | aenews0 | financeur | 16,614.74 | `0xd8af33de172dc28b9bc9a30827fe0e7053b27d199f6785433bf1b55ba6ae6b18` | `0xb5243bb26936a24ab10c1cabb799fc487aaa4fd98bec9b216c095ad2fefe5c77` |
| 2025-10-10 03:13:33 | 6741 | financeur | 26,720.11 | `0x68d1d300cf77715ace9aec1c5fa813227280a80fdd7b83703099628569b1477b` | `0xe5265b4b8ca2d88ab091d88c6ee368f9467fe92416396f6441bd51fc166ca6d8` |
| 2025-10-10 03:25:48 | pinkuniforms | financeur | 4,672.53 | `0xa127f3f1f53006d7fda149c361450817abaa79d6a39693a82df49a9dcae12c7d` | `0xcf47bbbf5c29c0523d2d9fb329e33c9c9b4dd3460244d064c5554bbe8cef9edf` |
| 2025-10-10 12:47:58 | fmaduro | financeur | 27,010.64 | `0xf2f479f0a3d2d3e3066c9fd079c00ae7df1172c3f5239df9283a0d567c5b7e10` | `0x170cc94b75eb514a3986a99585fd6157d001a4b19c4b2c7e0afd1085de6acbb1` |
| 2025-10-10 12:48:48 | 6741 | financeur | 80,731.95 | `0xcfd9c615915f06384919edf8dee00a2d4d170c5cf4c05a609f97db78892fb9fc` | `0x8f27e12c19ed6ec444821ed6020a8bea327ea9236bc3fd99440c2f0bc65b873e` |
| 2025-10-10 12:49:52 | dirtycup | financeur | 99,094.15 | `0xb6061f82cf53a93a53582415222141b0762c3f3ff585ce4d85cafe55fc244215` | `0xdee0408acc49b3523803b16dc7316424670e2f124991d59f08bc3229323d450c` |
| 2025-10-10 12:51:36 | pinkuniforms | 6741 (compte du groupe) | 31,109.32 | `0xad7a7a7ba65b543eb31c08b0fc6a100e9f75f0d5865bcb79d5438e749269c0e7` | `0x1c2241855946d0656f8198dd6f4fe03e8473a465815e3b6c7e82bc555fbd25fa` |
| 2025-10-10 12:53:04 | madurowilllose | financeur | 72,006.99 | `0x96a45e2fbd98f3fbfea8f0e71e909970b171a006d49b9015395906bf22c35a9e` | `0xf034d1b693306431ddef8fac2c1fc37d64600c2cd534edb7d7af88988099360d` |
| 2025-10-10 12:54:31 | aenews0 | financeur | 19,909.96 | `0xea82606691106964d89cc26b171ee4afb9161018352a0d869f420359dc473bee` | `0xa18a1f7d3f928cbdfc163c93a2709f31ba1048c7b533296d0933f612f37d578c` |
| 2025-10-10 12:54:36 | 6741 | financeur | 31,091.78 | `0x7adabf0d056ed43a741dbbc8763f686888142778eb9b924fd561e0897ca51880` | `0xba530e97889b3ca1865b4f1bca4b9d7716da6b2c29fef95647da859f7fa46ab3` |
| 2025-10-10 12:57:28 | striketheboats | financeur | 29,468.39 | `0xe670504133682a3842f39ce6811b1f370f29088049df371f6d10d1a706a1f167` | `0x139be5a86718361f77da486ce4b1445ee09b619c0d7fe5832e5bc011044c865c` |
| 2025-10-10 13:00:22 | trumpdeservesit | financeur | 40,877.20 | `0xbf82e8c1b83963e609b25e0e6c24402590ae3169209a3ec43a47ee24af1f3a41` | `0xe20167604e04a36d0376d37cd949f3038c3bf4f2ffbdd5ee04bbeecf747b45d4` |

Le destinataire d'un retrait est fixé dans l'appel `execTransaction` signé par le propriétaire du Safe ; le relais ne fait que le soumettre (vérifié sur un ordre par l'agent de réfutation, la limite d'un appel par minute empêchant de tous les relire).

## Origine du capital et sorties (CONFIRMÉ, transactions dans `resultats/pm_nobel_financeur/flux.csv`, `resultats/pm_nobel_amont_aval/resume.json`, `sources/pm_nobel_c7/`)

- 09/10/2025 22:11-22:12 UTC, Ethereum : S = `0x3e2c6d068fc6958684e836998285e3a836dbd96f` (actif depuis le 05/02/2021, premiers ETH venus d'un portefeuille Binance le 10/02/2021) vend 6,2178 stETH (Uniswap V2, sa propre transaction) et cède 1,8368 WBTC à un solveur UniswapX ; la vente du WBTC contre de l'ETH est déduite de la hausse de son solde (6,32 → 57,33 ETH), pas décodée.
- 22:13:47 et 22:18:23 : S envoie 0,022929 puis 57,333146 ETH à F (transaction `0x2b2dc98b5322e96a486a325c7c14c2623287709f2b711008b146ca9a67d8c27a`).
- 22:20:59 : F échange 57,3 ETH contre 249 677,38 USDC (0x) ; 22:23:35 : dépôt Across n° 3253263 (`0xde3c36d433640f1b2e693f7e4619ded6abbaa3f7ac228321b621f7b0b523d53b`), livré sur Polygon par `0x609bb6181c0f916bd27e934b24c72bedddbc3e1c5f7c3013028b827a4b139ba7` (249 652,41 USDC, payés par le relais Across `0x07ae8551…`).
- 22:26:39, Polygon : premiers 183,95 POL de F, venus de `0x71d4249079684479f2651745fa2fcd79c9b45f53` (étiquette Blockscout « FixedFloat 3 », source unique).
- Après l'annonce : F envoie 330 191,06 USDC (Polygon) puis 39 983,21 USDC et 6,950374 ETH (Ethereum) à T = `0xb282b48ae713fa2201282e298f3393130c4f851d` ; 70 000 USDC passent par Across de Polygon vers la même adresse F sur Ethereum (dont 30 000 revendus contre 6,909 ETH par UniswapX). T envoie 165 093,03 et 164 927,94 USDC au dépôt Relay le 15/04/2026.

## Chronologie face au prix (VÉRIFIÉ 12/11 : `resultats/pm_nobel_comptes/prix_machado.json`, CLOB prices-history du jeton « Yes », pas de 5 min ; achats dans `resultats/pm_nobel_comptes/paris.csv`)

- « Machado Yes » : 0,035-0,037 jusqu'à 22:30 UTC le 09/10 ; 0,075 à 22:45 ; 0,390 à 23:00 ; 0,652 à 23:30 ; 0,728 à 00:00 ; entre 0,36 et 0,73 pendant la nuit (l'agent de réfutation lit 0,9995 à 09:30, après l'annonce).
- 6741 (financé à 22:40:19 par sa propre clé F) achète pour la première fois à 22:42:57 à 0,048, puis à des prix croissants : ses achats font partie du mouvement de prix.
- Les 7 autres comptes achètent pour la première fois entre 00:44:43 (fmaduro, 0,34) et 03:29:19 (dirtycup, 0,677), après la réévaluation publique, à côté d'autres gros acheteurs sans lien avec F (relevé de l'agent de réfutation sur 3 500 transactions seulement : borne basse).
- Les prix d'achat les plus hauts de `paris.csv` (jusqu'à 0,9) peuvent venir d'autres marchés « Nobel » que celui de Machado, présents dans le même fichier ; non interprétés ici.

## Hypothèses alternatives

- **F est un service** (OTC, teneur de marché, séquestre) : improbable. Portefeuille neuf (premier mouvement le 09/10/2025), contreparties limitées au relais Relay, au pont Across, aux 8 comptes et à T, aucune étiquette.
- **Groupe de personnes avec un trésorier** : plausible, non réfuté. Contre l'indépendance : création en série dans les secondes ou minutes précédant chaque financement, pseudonymes sur le même thème (Venezuela, Maduro, Nobel), tous les retraits vers F.
- **Le relais a choisi le destinataire** : réfuté sur l'ordre relu (destinataire dans les données signées par le propriétaire).
- **Information privilégiée** : non démontrée ; seul 6741 a acheté avant le mouvement public, et ses achats ont pu le déclencher.

## Vérification contradictoire (12/11/2026, 3 agents Sonnet indépendants, workflow `wf_55d026ba-701`)

- **Rejeu par la chaîne** (RPC publics, sans Blockscout) : les 14 virements relus en reçus, total 372 521,537078 USDC ; propriétaire unique F au bloc courant et au bloc 77 472 527 (le Safe n'existait pas encore au bloc 77 469 527) ; les 16 livraisons Relay relues en reçus (15 vers F pour 523 060,184024 USDC, 1 vers 6741) ; le solde actuel de F (0,00001 USDC) égale exactement l'écart entre entrées et sorties ; dépôt Across n° 3253263 et livraison confirmés ; sorties vers T confirmées (dont 330 020,96 USDC vers le dépôt Relay le 15/04/2026). Non vérifiable par RPC : les étiquettes « FixedFloat 3 » et « Relay Depository » (Blockscout, source unique).
- **Réfutation de l'interprétation** : flux et boucle confirmés ; « un seul opérateur contrôle les 8 comptes » et « information privilégiée » ne tiennent pas en l'état (formulation corrigée dans le tableau des statuts) ; le destinataire d'un retrait est fixé par la signature du propriétaire du Safe (vérifié sur un ordre).
- **Nouveauté** : F, S et T absents de `main`, présents dans les tables de la branche `34ff284` ; les adresses de striketheboats, pinkuniforms et aenews0 apparaissent sans nom dans des CSV du dépôt (`investigations/edge-polymarket/sources/funding/derived/p8_wallets.csv`, phases 8 et 13 de maduro-iran) : le nouveau est le lien nom ↔ adresse et le lien avec F, pas la présence des adresses.

## Reproduction

```zsh
cd ~/Projects/OpenPlanter-Investigations; PY=~/.local/lib/openplanter/venv/bin/python
$PY scripts/pm_nobel_c7.py && $PY scripts/pm_nobel_financeur.py && $PY scripts/pm_nobel_comptes.py && $PY scripts/pm_nobel_amont_aval.py
$PY scripts/verifier_fiches.py
```

## Cross-Reference Potential

- **Blockscout** : voir la fiche liée dans l'index.
- **Relay** : voir la fiche liée dans l'index.
- **Polymarket data-api v2 et Gamma** : voir la fiche liée dans l'index.
- **Across** : voir la fiche liée dans l'index.
