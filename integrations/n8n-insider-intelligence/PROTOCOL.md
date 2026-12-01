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
