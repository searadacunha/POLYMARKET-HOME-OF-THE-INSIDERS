# OpenPlanter-Investigations

Espace d'enquête indépendant (créé le 12/11/2026). Il lit les trois dépôts publiés sans jamais les modifier
(`git show origin/main:…`, copies en lecture seule dans `entrees/` avec leur empreinte) et ne publie rien.

- **Rapport général** : `RAPPORT_GENERAL.md`
- **Rapports par dépôt** : `rapports/polymarket.md`, `rapports/dark-maga.md`, `rapports/solana-wsmo.md`
- **Nouvelles découvertes seulement** : `decouvertes/` (une fiche par découverte, statut CONFIRMÉ / SOUTENU / NON RÉSOLU / RÉFUTÉ)
- **Graphe des relations vérifiées** : `graphe/graph.graphml` (Gephi, yEd, Cytoscape), `graphe/graph.json` (éléments Cytoscape), `graphe/{nodes,edges}.csv`
- **Preuves** : `sources/<dossier>/*.json.gz` (réponses brutes des API, une empreinte sha256 et une date par réponse dans `INDEX.jsonl`)
- **Résultats intermédiaires** : `resultats/`
- **Échecs et erreurs** : `journal/ECHECS.md` ; incident disque : `journal/INCIDENTS.md` ; exécutions d'OpenPlanter : `journal/run_log.jsonl`
- **Reprise après interruption** : `checkpoints/*.jsonl` (pages déjà lues, relues sans nouvel appel) ; sessions OpenPlanter dans `agent/.openplanter/sessions/` (`openplanter --resume`)

## Commandes

```zsh
# OpenPlanter (IA locale, bac à sable, chien de garde) : interface terminal avec graphe
openplanter
openplanter --task "objectif"          # une tâche sans interface
openplanter --resume                   # reprendre la dernière session
openplanter --web                      # autoriser HTTP/HTTPS publics (sinon aucun réseau)
openplanter test                       # rejouer les 20 tests du bac à sable

# Enquêtes (Python de l'outil ; chaque script reprend là où il s'est arrêté)
cd ~/Projects/OpenPlanter-Investigations
PY=~/.local/lib/openplanter/venv/bin/python
$PY scripts/sonde_acces.py             # quelles sources gratuites répondent aujourd'hui
$PY scripts/pm_nobel_c7.py && $PY scripts/pm_nobel_financeur.py && $PY scripts/pm_nobel_comptes.py && $PY scripts/pm_nobel_amont_aval.py
$PY scripts/pm_ballon_l2.py            # Ballon d'Or : Base, Arbitrum, Optimism
$PY scripts/dm_debridge_ol07.py        # Dark-MAGA : livraisons deBridge sur BSC
$PY scripts/ws_by4_classement.py       # WSMO/ANSEM : classement de BY4StcU9 (pool Helius)
$PY scripts/e2e_openplanter.py         # test de bout en bout OpenPlanter (refusé si mémoire ou disque trop justes)
$PY scripts/construire_graphe.py       # graphe des relations vérifiées
$PY scripts/verifier_fiches.py         # chaque adresse et hash cités existent dans les données

# Réinstaller OpenPlanter (commit épinglé 81d75620, relu le 12/11/2026)
outils/install_openplanter.sh
```

## Architecture

- **Claude Code** orchestre, écrit les scripts et contrôle (vérification contradictoire des découvertes, `verifier_fiches.py`).
- **OpenPlanter** (`~/.local/lib/openplanter`, réglages `~/.config/openplanter`, état `~/.local/state/openplanter`) explore et recoupe dans `agent/` seulement : bac à sable macOS (`outils/openplanter.sb`), environnement vidé (aucune clé héritée), réseau limité à l'Ollama privé (option `--web` pour HTTP/HTTPS publics), modèle local `deepseek-heretic` (9B) servi par un Ollama privé sur 127.0.0.1:11435, cache borné à 1 Go, arrêté à la sortie.
- **Les scripts Python** (`scripts/`, bibliothèque standard) collectent et vérifient : chaque réponse est archivée, aucune clé n'est affichée, liste blanche des jetons officiels contre l'empoisonnement d'adresses, arrêt si le disque passe sous 12,4 Go.

## Règles de cet espace

- Une adresse ou un hash est toujours relu dans les données, jamais retapé ; `verifier_fiches.py` le contrôle.
- Un service partagé (plateforme, pont, solveur, relais) ne relie jamais deux portefeuilles.
- Rien n'est poussé ni fusionné ; les dépôts d'origine ne sont pas touchés.
