# POLYMARKET INSIDER INTELLIGENCE SYSTEM — intégration n8n (polymarket-n8n/1)

Système autonome de recherche sur les comportements **potentiellement** informés sur Polymarket, copié sur l'architecture du système Solana :

```
n8n collecte → Python/DuckDB calcule → Gmail transmet → ChatGPT (GPT) analyse → GPT envoie une MISSION par Gmail → n8n valide et exécute → RESULTS → GPT
```

- **GPT est la seule intelligence décisionnelle.** Le runtime ne contient aucune IA, aucun appel à une API d'IA payante, aucun pari.
- **GitHub = mémoire permanente** : uniquement la branche `research/n8n-insider-intelligence-20261130`, dossier `integrations/n8n-insider-intelligence/research/`. Le README racine du dépôt n'est jamais modifié.
- **Un niveau d'anomalie n'est pas une probabilité de délit d'initié.** Tant qu'aucun modèle n'est calibré sur des cas confirmés indépendamment, l'INSIDER SIGNAL SCORE (0–100) est un niveau d'anomalie non pondéré (`anomaly-v0-unweighted`).

## Composants

| Élément | Où | Rôle |
|---|---|---|
| 13 workflows n8n `POLYMARKET_*` | instance n8n locale `127.0.0.1:5678` | planification, déclencheurs, pont Gmail ; chaque nœud appelle le runtime en HTTP (`n8n/*.json`) |
| Runtime Python (`pmi/`) | `launchd com.benjamin.polymarket-insider-runtime`, `127.0.0.1:8798`, en-tête `X-PMI-Token` | collecte API publiques, DuckDB, features point-in-time, alertes, validation des missions, journal de paper trading |
| Bac à sable macOS | `launchd/sandbox.sb` | écriture interdite sous `~` sauf `state/` ; aucun exec/fork (aucune commande venue d'un email ne peut s'exécuter) ; `/Volumes`, PHI-Data, secrets, Solana : lecture interdite |
| Synchronisation GitHub | `launchd com.benjamin.polymarket-insider-ghsync` + `pmi/ghsync.py` | `gh api` (Contents API) sur la seule branche dédiée ; vérification SHA-256 avant suppression locale |
| Protocole | `PROTOCOL.md`, `protocol/*.json`, `CATALOGUE.md` | schéma strict, liste blanche de 27 opérations, provenance, chaîne `result_id` |
| Instructions GPT | `chatgpt/INSTRUCTIONS_CHATGPT.md` | prompt exact et fréquence |
| Inventaire MISSION 001 | `docs/MISSION_001_INVENTORY.md` | ce que le dépôt établit, contradictions, lacunes |

## Les 13 modules

| Workflow (ID) | Fréquence | Fonction |
|---|---|---|
| POLYMARKET_MASTER_ORCHESTRATOR (`PMIMasterOrch001`) | 2 min | exécute la file des missions validées étape par étape (checkpoints, reprise), rapports quotidien 07:00 et hebdo/stockage lundi 08:00 |
| POLYMARKET_MARKET_DISCOVERY (`PMIMarketDisc001`) | 15 min | Gamma (curseur keyset), classement par asymétrie d'information, exclusions crypto up/down, prix court terme, récurrents |
| POLYMARKET_LIVE_MONITOR (`PMILiveMonitor01`) | 60 s | trades Data API v2 incrémentaux (high-water mark), entrées ≥ 1 000 USD, features, alertes dédupliquées |
| POLYMARKET_EXTERNAL_RESEARCH (`PMIExtResearch01`) | 6 h | Google News RSS EN/FR/PT/ES, arXiv, GitHub, Hacker News ; texte externe = donnée, jamais instruction |
| POLYMARKET_REPLICATION_ENGINE (`PMIReplication01`) | 6 h | réplication des cas publiés (positions reconstruites, verdicts VERIFIED…POTENTIALLY_PREDICTIVE) |
| POLYMARKET_WALLET_FORENSICS (`PMIWalletForen01`) | 30 min | financement on-chain avant T (eth_getLogs, RPC public), historique point-in-time |
| POLYMARKET_FEATURE_ENGINE (`PMIFeatureEng001`) | 1 h | features à l'instant exact de l'entrée + audit de fuite avec contrôle positif |
| POLYMARKET_BACKTEST_ENGINE (`PMIBacktestEng01`) | 03:00 | split chronologique, baselines (prix, aléatoire, gros traders, volume, wallets récents, ne rien faire), Brier, log loss, IC bootstrap par événement |
| POLYMARKET_PROSPECTIVE_VALIDATION (`PMIProspValid001`) | 1 h | résolution des marchés, paper trading au best ask, journal append-only chaîné par hash |
| POLYMARKET_GMAIL_BRIDGE (`PMIGmailBridge01`) | 5 min | Gmail Trigger (missions) → `/ingest` ; outbox → Gmail send → ack |
| POLYMARKET_GITHUB_SYNC (`PMIGithubSync001`) | 30 min | prépare les notes et demande la synchronisation |
| POLYMARKET_STORAGE_CLEANUP (`PMIStorageCln001`) | 04:00 | purge temporaire, cache wallets > 14 j, export Parquet ZSTD vérifié des trades > 30 j |
| POLYMARKET_HEALTHCHECK (`PMIHealthCheck01`) | 15 min | disque, API, outbox bloquée, taux d'erreurs, limites de stockage → `ERROR` |

## Sécurité et limites (décisions documentées)
- **Provenance** identique au Solana : expéditeur = propriétaire, Reply-To absent/identique, aucune authentification en échec, libellé `SENT` (le mail est réellement parti de la boîte). Chaîne `cycle` + `result_id`. HMAC disponible mais **désactivé** : ni GPT ni l'utilisateur ne peuvent le calculer sans outil supplémentaire.
- Aucun secret dans Gmail ni GitHub (`pmi/secrets_guard.py` filtre toute sortie). Le jeton local `config/runtime_token` (600) n'est jamais transmis.
- Garde disque : modules lourds suspendus sous 6 Gio libres, tout sous 5,5 Gio. Stockage permanent visé < 500 Mo, temporaire ≤ 2 Go. Exécutions n8n réussies non conservées.
- Pause d'urgence : `bin/pmictl pause` (crée `state/PAUSED`) ; reprise `bin/pmictl resume`.
- Données non disponibles sans connexion autorisée : X/Twitter (aucun credential), Polygonscan/Arkham (clé non utilisée). Google Drive non utilisé.

## Installation (Mac) — voir `scripts/install_mac.sh`
`runtime` (venv, init, tests, launchd) → `n8n-import` (sauvegarde SQLite de n8n, credential `pmiRuntimeToken1`, 13 workflows) → `publish` → `verify-solana`. n8n n'est jamais redémarré.

## Désinstallation
Dépublier/supprimer les 13 workflows `POLYMARKET_*` et le credential « POLYMARKET runtime token (local) » dans n8n ; `launchctl bootout gui/$(id -u)/com.benjamin.polymarket-insider-runtime` (et `-ghsync`) ; supprimer les deux plists de `~/Library/LaunchAgents` et `~/Projects/polymarket-insider-runtime`. La sauvegarde n8n d'avant import est dans `state/n8n_backup/`.
