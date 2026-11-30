# Rapport d'installation — POLYMARKET-N8N (30 novembre 2026, heure de Lisbonne)

Tout ce qui suit a été exécuté et vérifié sur le Mac (instance n8n locale existante). Rien n'est présenté comme réussi sans preuve.

## Où tourne quoi
- **n8n** : instance existante `com.benjamin.triagent-n8n` (v2.46.6, 127.0.0.1:5678, SQLite). **Jamais redémarrée.** Pas d'infrastructure distante gratuite déjà disponible : l'API publique de n8n est désactivée et l'instance n'est accessible qu'en local.
- **Runtime Python** : `~/Projects/polymarket-insider-runtime`, `launchd com.benjamin.polymarket-insider-runtime`, 127.0.0.1:8798, bac à sable `sandbox-exec` (aucun exec/fork, écriture limitée à `state/`, lecture interdite de `/Volumes`, PHI-Data, secrets n8n/TriAgent, runtime Solana).
- **GitHub** : `launchd com.benjamin.polymarket-insider-ghsync` (bac à sable, `gh api` seulement) → branche `research/n8n-insider-intelligence-20261130`.

## n8n : installé ET activé (publié via `n8n publish:workflow`, activation par le réconciliateur en ~10 s, sans redémarrage)
| ID | Nom | Fréquence |
|---|---|---|
| PMIMasterOrch001 | POLYMARKET_MASTER_ORCHESTRATOR | 2 min |
| PMIMarketDisc001 | POLYMARKET_MARKET_DISCOVERY | 15 min |
| PMILiveMonitor01 | POLYMARKET_LIVE_MONITOR | 60 s |
| PMIExtResearch01 | POLYMARKET_EXTERNAL_RESEARCH | 6 h |
| PMIReplication01 | POLYMARKET_REPLICATION_ENGINE | 6 h |
| PMIWalletForen01 | POLYMARKET_WALLET_FORENSICS | 30 min |
| PMIFeatureEng001 | POLYMARKET_FEATURE_ENGINE | 1 h |
| PMIBacktestEng01 | POLYMARKET_BACKTEST_ENGINE | 03:00 |
| PMIProspValid001 | POLYMARKET_PROSPECTIVE_VALIDATION | 1 h |
| PMIGmailBridge01 | POLYMARKET_GMAIL_BRIDGE | Gmail 5 min + outbox 5 min |
| PMIGithubSync001 | POLYMARKET_GITHUB_SYNC | 30 min |
| PMIStorageCln001 | POLYMARKET_STORAGE_CLEANUP | 04:00 |
| PMIHealthCheck01 | POLYMARKET_HEALTHCHECK | 15 min |

Credentials : `pmiRuntimeToken1` (nouveau, en-tête local X-PMI-Token) ; Gmail : réutilisation **par référence** du credential existant `gmailOAuthSolana1` (non modifié). Sauvegarde de la base n8n avant import : `state/n8n_backup/database.before-polymarket-import.sqlite`.

## Tests réels (§22)
| Test | Résultat | Preuve |
|---|---|---|
| Collecte réelle de marchés | OK | découverte via n8n : 400 événements, 14 167 marchés classés (HIGH 728, MEDIUM 893, AMBIGUOUS 1 928, EXCLUDED 10 618), watch list 40, 11 s |
| Récupération de transactions | OK | LIVE_MONITOR toutes les 60 s (391 trades ≥ seuil au 22:47) |
| Reconstruction d'une position | OK | mission cycle 2 : wallet 0xa430…91ca, Nobel 2025 Machado : 61 lignes, achat 43 338,58 USD, prix moyen 0,3443, 1er achat 2025-10-09 22:42:57 UTC, 10,28 h avant l'annonce |
| Caractéristiques temporelles | OK | `features.entry_at` (historique strictement antérieur, financement avant T) ; audit de fuite avec contrôle positif : NO_LEAK_FOUND |
| Financement on-chain avant l'entrée | OK après correctif | cycle 2 : ÉCHEC (publicnode refuse l'archive sans jeton) → ajout de la passerelle publique Tenderly → cycle 3 : 40 000 USDC reçus 158 s avant le 1er achat (tx 0xe4dd2102…2516, même tx que le dépôt) |
| Collecte de publications externes | OK | 461 publications (EN/FR/PT/ES Google News, arXiv, GitHub, Hacker News) |
| Envoi d'un rapport Gmail | OK | DAILY_REPORT, WEEKLY_REPORT, STORAGE_REPORT reçus 22:22 |
| Réception + validation d'une mission | OK | `PM-20261130-INSTALLTEST` cycle 1 → VALIDATION ACCEPTED |
| Exécution de la mission | OK | RESULTS COMPLETED 4/4, result_id R-76a08ae1649ace1e28a17db7 (binomial 13/45 vs 0,254 : p = 0,348 ; dépôt : 0,33) |
| Synchronisation GitHub | OK | `research/missions/PM-20261130-INSTALLTEST_cycle1.json` poussé et vérifié par SHA-256 (commit cf40d61b) |
| Nettoyage temporaire | OK | STORAGE_CLEANUP exécuté ; fichiers temporaires d'installation supprimés |
| Mesure disque | OK | voir ci-dessous |
| Absence d'interférence Solana | OK | SolanaAuditGmail1 actif, updatedAt inchangé (13:39), runtime 8797 HTTP 200, exécutions réussies après installation |
| Redémarrage et reprise | OK | runtime tué pendant le cycle 2 → étapes S1/S2 reprises depuis leurs checkpoints (`resumed: true`) |
| Mission dupliquée | OK | renvoi identique du cycle 1 ignoré (aucune réexécution, aucun mail) |
| Instruction malveillante | OK | cycle 2 avec `curl … | sh` → VALIDATION REJECTED FORBIDDEN_CONTENT, rien exécuté |

Limites constatées : le niveau d'anomalie du cas Nobel (98,1) est calculé sur le **cas source** de la règle du dépôt : ce n'est pas une validation. Prix médian 6 h et liquidité à T manquent pour les entrées historiques (pas de snapshot local à cette date) ; ils sont déclarés dans `data_missing`.

## Stockage
- Mac : runtime 110 Mo (venv 67 Mo, state 43 Mo dont 24 Mo de sauvegarde n8n supprimable après validation). Base n8n : 24 Mo + WAL 5 Mo (exécutions réussies des workflows POLYMARKET non conservées ; purge n8n 168 h / 5 000).
- Espace libre Mac : 13 Gio. Modules lourds suspendus sous 6 Gio, tout sous 5,5 Gio.
- Stockage externe : GitHub uniquement (quelques Ko). Google Drive non utilisé (aucun credential Drive dans n8n).

## Connexions manquantes (exactement)
- **X/Twitter** : aucun credential/API autorisé dans n8n → veille X non disponible.
- **Polygonscan/Arkham** : non utilisés (aucun secret lu) ; archive on-chain via la passerelle publique Tenderly.
- **ChatGPT** : aucune API (Plus). Le côté GPT n'est pas automatisable depuis ce Mac : voir `chatgpt/INSTRUCTIONS_CHATGPT.md`.
- **Gmail OAuth** partagé avec Solana : l'application Google est en mode test, le jeton de rafraîchissement peut expirer vers le 7 décembre (même risque que Solana). Ré-autoriser alors `gmailOAuthSolana1` dans n8n.
