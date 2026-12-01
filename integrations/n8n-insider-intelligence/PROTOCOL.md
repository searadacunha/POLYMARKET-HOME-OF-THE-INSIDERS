# Protocole Gmail `polymarket-n8n/1` (GPT ⇄ Gmail ⇄ n8n)

Reproduit le mécanisme du runtime Solana (`solana-audit/1`) avec un préfixe et une requête Gmail distincts : aucun recouvrement possible.

## Enveloppe
- **Objet** : `[POLYMARKET-N8N] <TYPE> clé=valeur …` — TYPE ∈ `BOOTSTRAP MISSION RESULTS ALERT VALIDATION ERROR DAILY_REPORT WEEKLY_REPORT STORAGE_REPORT`.
  Exemple : `[POLYMARKET-N8N] MISSION mission=PM-20261201-AUDIT1 cycle=1`. `Re:`/`Fwd:`/`TR:` tolérés.
- **Corps** : texte libre facultatif puis **un seul** bloc
  `-----BEGIN POLYMARKET_N8N_JSON-----` … JSON … `-----END POLYMARKET_N8N_JSON-----` (≤ 64 Ko).
- **Expéditeur et destinataire** : `searadacunha@gmail.com` dans les deux sens (comme Solana).

## MISSION (GPT → n8n) — schéma strict `protocol/polymarket_n8n_mission.schema.json`
Champs obligatoires : `protocol` (`polymarket-n8n/1`), `type` (`MISSION`), `mission_id` (`^PM-[0-9]{8}-[A-Z0-9]{3,16}$`, identifiant unique),
`cycle_id` (1, puis exactement dernier+1), `status` (NEW|CANCEL), `previous_mission_id` (référence à la mission précédente ou `null`),
`created_utc` (horodatage), `objective` (objectif scientifique), `dataset` {id, description}, `method`, `parameters` (scalaires/listes),
`success_criteria` [1..10], `steps` [0..20] {step_id `S1`…, operation (catalogue), params (typés), purpose?, hypothesis_id?},
`github_ref` (référence GitHub ou `null`), `results` (`null` à l'envoi). Facultatifs : `in_reply_to`, `hypotheses` [{id `H-…`, action OPEN|UPDATE|CLOSE, statement, control_group, invalidation_criteria, verdict, note}].
**Dès le cycle 2** : `in_reply_to = {mission_id, cycle_id (dernier), result_id (copié du dernier RESULTS)}`.

## Validation (dans l'ordre ; rien n'est exécuté si une règle échoue)
1. Objet de type MISSION, sinon ignoré (les RESULTS/ALERT envoyés par n8n ne bouclent jamais).
2. **Provenance** : From = propriétaire ; Reply-To absent ou identique ; aucun `Authentication-Results` en échec ; **libellé `SENT` renvoyé par l'API Gmail** (preuve que le mail est parti de ce compte). Autre expéditeur → rejet silencieux. DKIM/SPF seul ne suffit pas.
3. Bloc JSON unique et valide.
4. **Contenu interdit** (code, shell, `import`, `eval(`, `$(`, backticks, `curl`, `/Volumes`, clés privées, `sendTransaction`…) → `FORBIDDEN_CONTENT`.
5. **Schéma strict** ; opération hors catalogue → `UNKNOWN_OPERATION` ; paramètre inconnu → `SCHEMA_INVALID`.
6. **Anti-doublon** : même message Gmail → ignoré ; même (mission, cycle) même contenu → doublon silencieux ; contenu différent → `DUPLICATE_MISSION`.
7. **Chaîne** : mission inconnue → cycle 1 ; sinon exactement dernier+1 (`STALE_CYCLE`/`CYCLE_GAP`) ; RESULTS précédent requis (`RESULT_PENDING`) ; `in_reply_to.result_id` exact (`MISSING_RESULT_REF`/`RESULT_REF_MISMATCH`) ; mission annulée → `MISSION_CANCELLED`.
8. Option `require_hmac` (désactivée par défaut, voir README) : `auth.hmac_sha256` sur le JSON canonique avec une clé locale jamais envoyée par mail.
Acceptation → email `VALIDATION status=ACCEPTED` ; rejet (propriétaire seulement) → `VALIDATION status=REJECTED code=…`.

## RESULTS (n8n → GPT)
`mission_id, cycle_id, next_cycle_id, status (COMPLETED|PARTIAL|FAILED|CANCELLED), result_id (R- + 24 hex), previous_mission_id, generated_utc, task_sha256,
objective, dataset, method, parameters, success_criteria, summary, steps[] {step_id, operation, status OK|ERROR|SKIPPED_DISK_LOW, result (tronqué à ~6 Ko), result_truncated, elapsed_s, resumed?},
hypotheses_received, github_ref, github_staged, full_result_file {path, sha256, bytes}, allowed_verdicts, case_verdicts, resources, runtime_version, model_version`.
Les verdicts scientifiques sont choisis par GPT : `NO_EDGE_VALIDATED, INSUFFICIENT_EVIDENCE, DATA_LEAKAGE_DETECTED, NON_REPRODUCIBLE, FALSE_POSITIVE_PATTERN, PROMISING_UNVALIDATED, OUT_OF_SAMPLE_VALIDATED, PROSPECTIVELY_VALIDATED` ; pour les cas externes `VERIFIED, PARTIALLY_VERIFIED, REFUTED, INSUFFICIENT_DATA, NON_PREDICTIVE, POTENTIALLY_PREDICTIVE`.

## Autres messages (n8n → GPT)
- `ALERT alert=A-… level=NN` : marché, URL, wallets, position, montant, prix d'entrée et ask actuel, heure UTC, liquidité/profondeur, caractéristiques inhabituelles, niveau d'anomalie (0–100, **pas une probabilité**), confiance statistique (aucune tant que non calibré), explications alternatives, données manquantes, sources, version du modèle. Dédupliquée par (marché, issue, jour) ; 8/jour max.
- `DAILY_REPORT` (07:00 Lisbonne), `WEEKLY_REPORT` + `STORAGE_REPORT` (lundi 08:00), `ERROR` (DISK_LOW, API_DOWN, OUTBOX_STUCK, ERROR_RATE, STORAGE_LIMIT ; 1/jour/code), `BOOTSTRAP`.
- Plafond : 40 mails/jour (au-delà : HOLD_DAILY_CAP, rien n'est perdu). Aucune pièce jointe volumineuse ; aucun secret (filtre `secrets_guard`).

## Disponibilité des documents et secours (depuis le 2026-12-01)
URL brutes stables (branche `research/n8n-insider-intelligence-20261130`, jamais `main` tant que la PR n'est pas fusionnée) :
`https://raw.githubusercontent.com/searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS/refs/heads/research/n8n-insider-intelligence-20261130/integrations/n8n-insider-intelligence/chatgpt/INSTRUCTIONS_CHATGPT.md`, `https://raw.githubusercontent.com/searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS/refs/heads/research/n8n-insider-intelligence-20261130/integrations/n8n-insider-intelligence/CATALOGUE.md`, `https://raw.githubusercontent.com/searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS/refs/heads/research/n8n-insider-intelligence-20261130/integrations/n8n-insider-intelligence/protocol/polymarket_n8n_mission.schema.json`, `https://raw.githubusercontent.com/searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS/refs/heads/research/n8n-insider-intelligence-20261130/integrations/n8n-insider-intelligence/PROTOCOL.md`.
POLYMARKET_GITHUB_SYNC (30 min) compare le SHA-256 de chaque fichier GitHub avec la copie locale du runtime. Deux échecs consécutifs (404, réseau, contenu différent)
→ ERROR `GITHUB_DOCS_UNAVAILABLE` + BOOTSTRAP `kind=PROTOCOL_PACK` (2 parties, contenu intégral entre `===== BEGIN <fichier> sha256=… =====` et `===== END <fichier> =====`), une fois par jour.
Opérations : `protocol.docs_check`, `protocol.send_pack`, `report.diagnostic`. Les missions sont toujours validées contre le schéma local : GitHub indisponible ne permet jamais d'exécuter une mission non conforme.
Gmail : la requête de réception est `in:sent` (jamais `in:inbox`) ; les MISSION authentiques et tous les mails envoyés par n8n sont libellés `POLYMARKET-N8N` et archivés (jamais spam, jamais supprimés).

## Lots avec dépendances dans le runtime 1.1.0

Envoie les lots après confirmation de `batch_supported: true` dans le statut du service local. Les missions existantes utilisent toujours le format `polymarket-n8n/1` et leurs étapes s'exécutent dans l'ordre de la liste. Une mission contenant `batch` peut comporter jusqu'à 60 étapes. Chaque `step_id` est unique. Une étape peut déclarer `depends_on` avec des identifiants de la mission. Les étapes prêtes sont candidates à une exécution simultanée. Une dépendance doit être enregistrée avec le statut `OK` pour débloquer ses descendantes. Les paramètres sont explicites et restent fixes pendant le lot.

| Champ de `batch` | Limite |
|---|---|
| `max_concurrency` | 1 à 8 demandés. Le plafond local par défaut est 4 et baisse selon la capacité CPU et la marge mémoire. |
| `max_requests` | 0 à 2 048. La somme des quotas `max_requests` des étapes réseau doit tenir dans ce total. Chaque étape réseau exige un quota de 1 à 512. Les tentatives échouées, les retries et les tentatives avant redémarrage comptent. |
| `max_wall_s` | 1 à 3 300 secondes à partir du démarrage du lot, temps d'interruption inclus. Les travaux déjà lancés disposent d'un délai réseau réduit et s'arrêtent aux points de vérification. |
| `max_step_cpu_s` | 1 à 120 secondes de CPU Python par tentative d'étape, vérifiées aux points de contrôle. Les requêtes DuckDB ont leurs propres limites de threads et de mémoire. |

Les étapes d'une même vague lisent l'état disponible au moment de leur requête. Pour exploiter une écriture du lot, déclare une dépendance. Pour répliquer une comparaison scientifique, conserve les mêmes données d'entrée, paramètres et dates. Les appels live et les résolutions périodiques peuvent faire varier ces données entre deux exécutions. `depends_on` ordonne les étapes. Il ne substitue aucune donnée à leurs paramètres.

Un lot accepté produit un seul message `RESULTS`, après consolidation. Pour les gros résultats, le message liste les étapes avec leurs statuts, durées, erreurs, quantités de données manquantes et empreintes SHA-256. Le fichier référencé sous `full_result_file` contient les résultats complets. Sa taille et son SHA-256 sont fournis, ainsi qu'une référence de publication si le fichier tient dans la limite de staging GitHub. Les exports sont conservés dans le runtime local. `PARTIAL_DATA` signale une couverture incomplète. Les absences structurelles des sources documentaires apparaissent dans `data_missing` sans empêcher une étape réussie de satisfaire ses dépendances.

Les étapes terminées sont reprises depuis DuckDB. Les écritures préparées dans un worker sont validées avec leur checkpoint dans la même transaction, dans l'ordre de la liste au sein d'une vague. Le quota Gmail s'applique à toutes les tentatives de remise au bridge, avec un maximum de 40 par jour civil à Lisbonne. Ce qui dépasse attend le prochain jour. Les missions anciennes gardent leur accusé d'acceptation. Les rejets restent explicites.

Un exemple intégral est fourni dans [mission_parallel.json](protocol/examples/mission_parallel.json).
