# Rapport général · OpenPlanter et enquêtes blockchain (12/11/2026)

Agent : Claude Code (Opus 5.5). Rien n'a été poussé, fusionné ni publié ; les trois dépôts n'ont pas été modifiés.

## 1. Installation d'OpenPlanter

- **Revue avant installation** (dépôt `ShinMegamiBoson/OpenPlanter`, commit `81d75620`, 05/03/2026, licence MIT, plus mis à jour depuis mars) :
  - l'agent exécute par `shell=True` (CLI Python) ou `sh -c` (app de bureau Rust) les commandes écrites par le modèle, sans autre limite qu'un délai : un agent piégé par une page lue pourrait lire `~/.ssh`, `~/Downloads/.env` ou le Trousseau ;
  - clés en clair dans `~/.openplanter/credentials.json` et dans les `.env` de l'espace de travail ;
  - aucune télémétrie ni mise à jour automatique trouvée ; dépendances courantes (rich, prompt_toolkit, pyfiglet, textual, networkx) ;
  - le dépôt contient `.claude/settings.json` avec un hook « Stop » (ne jamais lancer Claude Code dans sa source).
- **Installé** : `~/.local/lib/openplanter/` (source figée en lecture seule + environnement Python 3.12, 57 Mo), versions verrouillées dans `~/.config/openplanter/requirements.lock`, commande `openplanter` (`~/.local/bin`), script reproductible `outils/install_openplanter.sh`.
- **Protection** : bac à sable macOS `outils/openplanter.sb` (ajoute des interdictions, n'en retire aucune) : aucune lecture de `/Users`, `/Volumes`, `/private/tmp`, `/private/var/folders` hors de l'outil et de `agent/` ; écriture seulement dans `agent/` et l'état de l'outil ; pas de Trousseau, presse-papiers, Apple Events, ouverture d'applications, `launchctl`, ni binaire copié ; réseau limité à l'Ollama privé (option `--web` pour HTTP/HTTPS publics) ; environnement vidé (aucune clé héritée). **20 tests sur 20** en mode local, 19 sur 19 en mode web (`openplanter test`).
- **Modèle** : aucun service payant, aucune clé API. IA locale déjà présente : `deepseek-heretic` (9B), servie par un Ollama privé (127.0.0.1:11435, cache borné à 1 Go, nuage coupé, arrêté à la sortie), sans toucher l'application Ollama. `gpt-oss:20b` (13,8 Go) et `gemma4` (9,5 Go) sont trop gros pour ce Mac.
- **Tests** : suite d'OpenPlanter dans le bac à sable : 627 réussis, 4 échecs (API américaines bloquées en mode local, attendu), 63 ignorés. Test de fumée réel : lecture d'un fichier par appel d'outil et bonne réponse en 148 s.
- **Test de bout en bout sur Polymarket : interrompu.** Le 2e chargement du modèle a fait créer un fichier de swap de 1 Go et fait passer le disque sous le plancher de 13,5 Go (`journal/INCIDENTS.md`). Le banc d'essai est prêt (`scripts/e2e_openplanter.py`, vérité de terrain : 1 transfert entre dossiers, le lien brace227 → kraben006 publié) ; il est à rejouer quand le Mac aura au moins 1,5 Go de swap libre et plus de 13,5 Go de disque.
- **Interface graphique** : interface terminal Textual avec panneau de graphe (par défaut). App de bureau non installée (agent hors bac à sable, Gatekeeper, disque) : voir `journal/ECHECS.md`.
- **Verdict sur l'IA locale** : utilisable pour explorer de petits fichiers, pas pour des conclusions. Avec 16 Go de RAM partagés avec PolySentinel et les autres sessions, le modèle de 9B est à la limite de la mémoire ; ses mesures du 09/11 (`~/Applications/IA-locale/LISEZMOI.md`) le donnaient déjà peu fiable comme agent. Toutes les découvertes ci-dessous viennent des scripts vérifiés, pas d'OpenPlanter.

## 2. Architecture

Claude Code orchestre et contrôle ; OpenPlanter explore dans `agent/` ; les scripts Python (`scripts/`, bibliothèque standard) collectent et vérifient, archivent chaque réponse (`sources/`, sha256 et date) et reprennent après interruption (`checkpoints/`). Sous-agents utilisés deux fois : lecture des trois dépôts (3 agents Sonnet) et vérification contradictoire de D1 (3 agents Sonnet, angles distincts). Aucun processus permanent : le serveur Ollama privé et le chien de garde s'arrêtent avec la session.

## 3. Nouvelles découvertes (détail et sources dans `decouvertes/`)

| Fiche | Dépôt | Constat | Statut |
|---|---|---|---|
| D1 | Polymarket | Nobel 2025 : la clé propriétaire du compte 6741 finance 8 comptes (les 6 de la liste publique, dont aenews0, plus 2) pour 372 521,54 USDC entre 22:40 et 03:30 UTC ; les 16 retraits de ces comptes lui reviennent ; capital issu de la vente de WBTC et stETH d'un portefeuille actif depuis 2021 | CONFIRMÉ (flux, propriété de 6741, retraits) ; une seule personne : NON RÉSOLU ; information privilégiée : NON DÉMONTRÉE (7 comptes sur 8 ont acheté après la hausse publique) |
| D2a | Polymarket | Ballon d'Or : 0 lien direct et 0 contrepartie commune entre les 11 dossiers sur Base, Arbitrum, Optimism | RÉFUTÉ (lien sur ces chaînes) |
| D2b | Polymarket | Le « financement » ChangeNOW de `0x3eaef6d5` (financeur de brace227) du 17/12/2024 est son propre ETH passé par ChangeNOW de Base à Ethereum | SOUTENU |
| D2c | Polymarket | Avance de frais du « service 1 % » sur la clé de WenZhuanBuPei | NON RÉSOLU |
| D3 | Dark-MAGA | Les deux ordres deBridge de `8YSi5yNR` (20/03/2025) ont été livrés sur BSC à `0xfb2ec4e5` | CONFIRMÉ |
| D4 | WSMO / ANSEM | Révisé le 13/11 : `BY4StcU9` est un service selon le test du plan ANSEM quand il finance le deployer (574 contreparties distinctes sur ses 1 000 transactions jusqu'au financement) ; point d'arrêt, ce financement ne relie pas le deployer. PR WSMO #12, non fusionnée | CONFIRMÉ (service selon le test) |

**Nouveauté de D1, à lire avec soin** : les adresses du financeur, de la source et de la trésorerie étaient déjà dans des tables générées automatiquement sur la branche publique `research/global-insider-forensics-20261102` (03/11). Ce qui est nouveau : la réponse à la question C7 restée ouverte sur `main`, les noms de trois comptes liés à leurs adresses, la création en série, la boucle des retraits et la chronologie face au prix.

Graphe exportable des relations vérifiées : `graphe/` (35 nœuds, 77 arêtes, chaque arête avec sa transaction ou son ordre). Contrôle : `scripts/verifier_fiches.py` (98 identifiants cités, tous retrouvés dans les données).

## 4. Limites et opérations bloquées

- **Disque** : 13,94 Go libres au départ pour un plancher de 13,5 Go ; mon chargement du modèle a coûté un fichier de swap de 1 Go ; la mise à jour automatique de Brave et les autres sessions ont fait le reste (12,06-12,12 Go en fin de session, au-dessus du plancher de scellement PolySentinel de 12 Go).
- **Disques externes débranchés** : pas de données brutes du dépôt Polymarket (19,3 Go), de Dark-MAGA ni de WSMO ; 3 des 5 clés Helius du pool.
- **Accès** : BSC sans historique gratuit ; RPC Polygon publics sans `eth_getLogs` filtré ; API Relay bridée (1 appel/min) ; pool Helius en HTTP 429 en fin de session ; data-api Polymarket v1 retirée.
- **Non tentées** : pistes Iran L13, L14, L16 ; Dark-MAGA OL06, OL03, OL13 ; WSMO L03, L08, L12.

## 5. Relancer

```zsh
openplanter                 # interface terminal (refuse de charger le modèle si disque < 13,5 Go ou swap libre < 1,5 Go)
openplanter --resume        # reprendre
openplanter test            # tests du bac à sable
cd ~/Projects/OpenPlanter-Investigations && ~/.local/lib/openplanter/venv/bin/python scripts/sonde_acces.py
```
Toutes les commandes : `README.md`.
