# Tentatives infructueuses et erreurs (12/11/2026)

Chaque ligne : ce qui a été tenté, ce qui s'est passé, ce que ça change. On ajoute, on ne réécrit pas.

## Outil et machine

1. **Test de bout en bout avec le modèle local : interrompu.** Le 2e chargement de `deepseek-heretic` (21:40 UTC) a fait créer à macOS un fichier de swap de 1 Go : disque 13,66 → 12,57 Go, sous le plancher commun de 13,5 Go. Le chien de garde a coupé l'agent et l'Ollama privé en 6 s (code 143), trop tard pour éviter le fichier. Détail : `journal/INCIDENTS.md`. Correction : le lanceur refuse sous 1,5 Go de swap libre. Le test reste à rejouer sur une machine moins chargée (`python3 scripts/e2e_openplanter.py`).
2. **Premier test de fumée : réussi** (21:20 UTC, 148 s, réponse juste après un appel d'outil), mais pression mémoire au niveau 2 et swap 1,38 → 2,62 Go pendant le chargement. Sur ce Mac (16 Go, 4 sessions Claude, Brave, PolySentinel), le modèle de 9B est à la limite.
3. **Interface graphique (app de bureau Tauri) non installée.** Raisons : l'agent de l'app (réécrit en Rust, outil shell `sh -c`) tournerait hors de tout bac à sable ; construire depuis la source demande Rust et Node (plusieurs Go de disque, indisponibles) ; le binaire précompilé (`OpenPlanter_0.1.0_aarch64.dmg`, 5,6 Mo) n'a pas été vérifié pour la notarisation ; l'ouvrir s'il ne l'est pas demanderait de contourner Gatekeeper (refusé). À la place : l'interface terminal Textual, qui a un panneau de graphe.
4. **Bug du lanceur** : `--task "test"` était pris pour la sous-commande `test`. Corrigé (seul un premier argument `test` lance les tests).
5. **Chien de garde** : la cause de l'arrêt n'était pas journalisée (le lanceur tuait le chien de garde pendant son arrêt). Corrigé : journalisation avant l'arrêt.
6. **Script d'installation** : `"$src[textual]"` lu par zsh comme un indice de tableau. Corrigé en `"${src}[textual]"`. setuptools écrit dans le dossier construit : installation depuis le clone, copie propre figée à part.
7. **Tests d'OpenPlanter** : 627 réussis, 4 échecs, qui sont les tests appelant de vraies API américaines (SEC, EPA), bloquées par le mode local du bac à sable ; 63 ignorés. Il manquait `numpy` (panneau graphe) et `pytest-asyncio` (tests Textual), ajoutés.
8. **Dossiers temporaires des tests** : 61,5 Mo laissés par pytest dans l'état de l'outil, supprimés (artefacts de la session).

## Accès aux données

9. **data-api Polymarket v1 retirée** (HTTP 410, « Data API v1 has been retired », migration `https://data-api.polymarket.com/v2/`). Les collecteurs du dépôt Polymarket qui appellent la v1 vont échouer. Les points `/v2/trades` et `/v2/activity` répondent.
10. **RPC Polygon publics** : `eth_getLogs` filtré refusé (publicnode : erreur ; drpc : HTTP 400 dès 10 000 blocs) ; `polygon-rpc.com` : clé désactivée (HTTP 401). Contournement : Blockscout Polygon (index présent pour 2025, absent pour les anciens blocs, ex. bloc 30 M).
11. **API Relay** : bridée à environ 1 appel/min (HTTP 429). Contournement : cache des réponses et pause de 65 s.
12. **Pool Helius** : 2 clés sur 5 disponibles (les 3 autres sont sur le disque externe débranché) ; les deux ont renvoyé HTTP 429 en fin de session. Repli : RPC Solana public.
13. **Across** : `deposit/status` ne donne pas toujours le destinataire ; lu dans la transaction de livraison.
14. **BSC** : toujours sans historique gratuit par adresse ; les reçus de transactions précises restent lisibles par RPC public (utilisé pour D3).
15. **Disque** : à partir de 12,4 Go libres, les scripts n'archivent plus (plafond propre à cet espace) ; la mesure de D4 n'a donc pas d'archive brute.

## Mes erreurs, corrigées avant publication

16. **Adresses complétées de mémoire** (piste L02) : en vérifiant `0x4450ff76…` et `0x1b1d2149…`, j'ai tapé des adresses complètes inventées ; Blockscout a répondu 0 transaction. Refait avec les adresses lues dans `edges.csv`. Les réponses de la mauvaise requête restent dans `sources/pm_ballon_l2` (adresse `0x4450ff76f8c35ea3…`), aucune n'est citée.
17. **Sens d'un filtre** : en cherchant la source des 57,33 ETH, j'ai pris le premier versement de plus de 10 ETH sans regarder le sens (c'était la sortie vers 0x). Refait avec `to == financeur`.
18. **Hypothèse retirée** : j'ai d'abord pris `0xeba88149` pour un pont ; c'est un portefeuille ChangeNOW (déjà répertorié dans le dépôt).
19. **Faux jetons** : le premier résumé du financeur Nobel comptait des « UЅDС » et « EТH » à homoglyphes (empoisonnement) comme de vraies sorties ; la liste blanche des contrats officiels les écarte.

## Pistes non tentées faute de temps ou d'accès

20. Polymarket L13 (`0x1caa6a7a…`, cohorte Iran), L14/L16 (jambes Solana d'Iran et d'Inca), L01 au-delà de SwftSwap : non faites.
21. Dark-MAGA OL06 (35 arrivées deBridge non vérifiées) : la même méthode que D3 s'applique (`scripts/dm_debridge_ol07.py` à généraliser à `TABLE_DEBRIDGE_ORDERS.csv`).
22. Continuité Solana `H3QsBr → 8YSi5yNR` (OL07, côté Solana) : non relue.

## 13/11 : erreurs de D4 trouvées à la relecture des transactions archivées, avant publication

23. **« 45 contreparties distinctes »** (`ws_by4_profil.py`) : comptées par variation de solde SOL de plus de 0,0001 ; ce sont les comptes de jetons créés pour les destinataires (ils reçoivent le loyer), pas les destinataires. Recompté avec le décodeur du dépôt WSMO (`forensics_v2/decode.py`, propriétaire du compte de jetons).
24. **« 2 entrées »** : ce sont deux envois de 1 lamport, chacun vers une vingtaine d'adresses à la fois (spam), pas des financements. Les 57 sorties s'ouvrent toutes par un `advanceNonce` (nonce durable), fait absent de la fiche.
25. **« Sorties de SOL limitées aux frais »** : 0,00011 SOL de frais, plus 0,00148844 SOL de loyer quand le compte de jetons du destinataire est créé (le maximum de 0,001598 vient de là).
26. **Seuils de D4** (500 transactions par jour, 100 destinataires) : fixés par l'agent, ce ne sont pas ceux du plan ANSEM (au moins 500 contreparties distinctes sur un échantillon de 1 000 transactions). Remplacés par le test du plan, sur deux échantillons de 1 000 transactions (`investigations/ansem_network/code/ana_70_by4_service.py` du dépôt WSMO).
27. **Accès du 13/11** : les 2 clés Helius du pool répondent « max usage reached » ; le RPC public sert environ 11 `getTransaction` par 10 s, puis 429 avec `Retry-After: 10` ; des relances exponentielles divisent le débit par deux. 2 000 transactions demandent environ 45 min au rythme d'un appel par seconde.
