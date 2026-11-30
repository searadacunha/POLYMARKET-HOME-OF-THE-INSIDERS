# Rapport · Polymarket-Home-of-the-Insiders (12/11/2026)

Version lue : `origin/main` `ed249d8` (clone `~/Projects/Polymarket-Home-of-the-Insiders`, lecture par `git show`, aucun fichier modifié ; le clone local est sur une autre branche avec 54 modifications non commitées, laissées intactes). Carte complète de l'existant : `entrees/carte_depots.json` (49 constats publiés, 26 pistes ouvertes, 23 hypothèses réfutées, 44 jeux de données).

## Pistes choisies et pourquoi

Parmi les pistes ouvertes à fort potentiel, trois ne butaient que sur l'accès aux données, levé le 12/11 :
- **L11, Nobel 2025 (C7)** : « le distributeur d'environ 250 000 $ n'a pas d'adresse », test des historiques d'entrées jamais exécuté → Blockscout Polygon répond pour octobre 2025.
- **L02, Ballon d'Or 2026** : « BSC et Base non lus, anti-bot sur base.blockscout.com » → l'API Base répond ; Arbitrum et Optimism lus en même temps.
- **L13, Iran** : non traitée (temps).

## Résultats

| Fiche | Constat | Statut |
|---|---|---|
| D1 | Le « distributeur » du dossier Nobel est la clé propriétaire du compte 6741 : elle finance 8 comptes (les 6 pseudonymes de la liste publique, dont aenews0 enfin relié à son proxy, plus striketheboats et pinkuniforms) avec 372 521,54 USDC entre 22:40 et 03:30 UTC, et reçoit ensuite les 16 retraits de ces comptes | CONFIRMÉ (financement, propriété de 6741, retraits) ; SOUTENU (aenews0, création en série) ; NON RÉSOLU (une seule personne) ; NON DÉMONTRÉ (information privilégiée) |
| D2a | Ballon d'Or : aucun transfert direct ni contrepartie commune entre les 11 dossiers sur Base, Arbitrum, Optimism | RÉFUTÉ (l'hypothèse d'un lien sur ces chaînes) |
| D2b | Le versement ChangeNOW de `0xeba88149` à `0x3eaef6d5` (17/12/2024), classé « financement », est le propre ETH de `0x3eaef6d5` passé de Base à Ethereum par ChangeNOW | SOUTENU |
| D2c | Avance de frais par le « service 1 % » sur la clé de WenZhuanBuPei | NON RÉSOLU |

## Ce qui n'est pas nouveau (vérifié par l'agent « nouveauté »)

Les adresses du financeur (F), de sa source (S) et de sa trésorerie (T), et le fait que F possède le Safe de 6741, figurent déjà, comme données brutes générées automatiquement, sur la branche publique `research/global-insider-forensics-20261102` (commit `34ff284`, 03/11/2026 : `results/FUNDERS_AND_EXITS.md`, `results/graphs/nodes.json`, `results/discovery/queue.json`). Les notes de `main` datées des 07 et 08/11 disent pourtant le distributeur introuvable : le dépôt se contredit. D1 relie ces données au dossier C7, les vérifie et les complète.

## Problèmes trouvés dans le dépôt (non corrigés : décision de Benjamin)

1. **Contradiction branche / `main`** sur le distributeur Nobel (voir ci-dessus).
2. **data-api v1 retirée** (HTTP 410 le 12/11/2026, migration `https://data-api.polymarket.com/v2/`) : les collecteurs qui l'appellent échoueront.
3. **Arête `0xeba88149 → 0x3eaef6d5` de `walk_edges.csv`** (l. 49) : un aller-retour ChangeNOW de la même adresse, pas un financement par un tiers (D2b).

## Limites

- BSC reste sans source gratuite ; les liens du Ballon d'Or sur BSC restent non testés.
- La création « en série » des comptes Nobel repose sur l'horodatage Gamma (base de données), pas sur le déploiement on-chain des Safe.
- L'échantillon des autres acheteurs de Machado est incomplet (3 500 transactions) : pas de taux de base calibré.
- Ni identité ni information privilégiée ne sont établies ; les noms des comptes sont choisis par leurs utilisateurs.

## Suite proposée (décisions de Benjamin)

1. Intégrer D1 au dépôt par une note de recherche (anglais) qui corrige les deux notes C7 de `main`, en citant la branche `34ff284`.
2. Enquêter sur la cause du mouvement de prix de 22:30-23:00 UTC le 09/10/2025, dont 6741 fait partie.
3. Généraliser `scripts/pm_ballon_l2.py` aux cohortes Iran (38 comptes) et KPMG (22 comptes) sur Base, Arbitrum, Optimism.
4. Migrer les collecteurs du dépôt vers la data-api v2.
