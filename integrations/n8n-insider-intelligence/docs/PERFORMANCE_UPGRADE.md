# Runtime Polymarket 1.1.0

## Fonctionnement

Les missions `polymarket-n8n/1` existantes restent séquentielles. Une mission comportant `batch` contient jusqu'à 60 opérations allowlistées, des dépendances explicites et des budgets HTTP, CPU et temps écoulé. Les workers partagent le limiteur HTTP et répondent aux en-têtes `Retry-After` sur les 429. Les quotas HTTP sont débités dans DuckDB avant chaque tentative et restent débités après interruption.

Les opérations de lecture en lot utilisent des curseurs DuckDB propres à leur thread. Le thread du runner applique les écritures métier préparées par les workers, avec un checkpoint dans la même transaction. Les consultations dépendantes commencent après le commit. Les périodes d'interruption sont comptées dans le budget de temps écoulé. Les étapes terminées sont reprises depuis DuckDB. Une opération avec une source incomplète peut bloquer ses descendantes et laisse les autres branches avancer.

Le service ajuste le nombre de workers avant chaque vague. Valeurs locales par défaut, surchargeables dans la section `batch` de `config/runtime.json`.

| Limite | Valeur |
|---|---:|
| Concurrence maximale du runtime | 4 |
| Seuil de pic RSS du processus | 768 Mio |
| Réserve mémoire par worker | 96 Mio |
| Seuil de croissance DuckDB, WAL inclus | 450 Mio |
| Threads DuckDB | 2 |
| Limite mémoire DuckDB | 256 Mio |

Les seuils d'espace disque et de stockage du runtime restent applicables. Les seuils RSS et disque servent à l'admission et aux points de contrôle. Le calcul Python et les appels réseau sont coopératifs. Une requête native ou un socket déjà en cours peut prendre du temps avant de rendre la main. Le pic RSS est celui du processus depuis son démarrage. Les calculs CPU en Python restent soumis au GIL. Les mesures d'accélération dépendent du mélange des opérations, de la latence et du limiteur réseau.

Les lots acceptés produisent un résultat consolidé et des artefacts complets empreintés. Quand GitHub refuse la taille du fichier, l'export complet reste disponible localement et le résultat Gmail indique l'erreur de staging. Les alertes et les reprises de livraison comptent dans le plafond de 40 remises au bridge par jour civil à Lisbonne. Au-delà, les messages restent en file. Le workflow Gmail actif applique le libellé et l'archivage.

## Vérification du déploiement Mac

Le code et les tests locaux ne modifient pas un service Mac déjà en cours d'exécution. Pour activer cette version, synchroniser les sources `pmi/`, les documents `CATALOGUE.md`, `PROTOCOL.md`, `chatgpt/` et `protocol/` dans le dossier du runtime Polymarket après avoir sauvegardé la version précédente. Conserver la configuration effective, le jeton et le dossier `state/`. Les nouvelles limites ont des valeurs par défaut dans le code. Attendre la fin des missions en cours avant de relancer uniquement le service Python Polymarket.

```bash
launchctl kickstart -k "gui/$(id -u)/com.benjamin.polymarket-insider-runtime"
"$HOME/Projects/polymarket-insider-runtime/bin/pmictl" status
```

Le statut authentifié doit afficher `runtime_version: 1.1.0` et `batch_supported: true`. Exécuter alors l'exemple déterministe une fois par le pont Gmail et vérifier un seul `RESULTS COMPLETED`, trois étapes dans l'ordre demandé et le libellé `POLYMARKET-N8N`. En cas de retour arrière, restaurer les sources et les documents sauvegardés, puis relancer le même service. Les lots déjà acceptés nécessitent le runner 1.1.0 pour leur reprise.

## Reproduction des tests

```bash
python tests/test_pmi.py
python tests/test_batch.py
python scripts/gen_protocol_docs.py --check
python tests/benchmark_batch.py --baseline-runtime /chemin/vers/le/runtime/original
```

La référence avant modification est le commit `c168d16e0498f41209575b377f88f50714b1aa99`. Les fonctions métier et DuckDB sont exécutés dans les deux versions. Les réponses HTTP fixes sont servies en mémoire avec une latence de 420 ms. Le limiteur configuré à 250 ms, la validation Gmail, les checkpoints, les transactions et la consolidation sont inclus dans le chronométrage. La latence n'a pas été mesurée sur le réseau Polymarket ou sur le Mac.

## Mesures

Linux x86_64, Python 3.12.14, DuckDB 2.0.1. Trois processus neufs par charge et par mode. La durée est la médiane des trois mesures, le RSS est le maximum observé. Les charges combinent `market.fetch`, `position.reconstruct` et `stats.binomial`. Les valeurs scientifiques sont comparées par SHA-256 du JSON canonique de chaque liste de résultats ordonnée.

| Opérations | Durée avant | Durée lot 1 worker | Durée lot 4 workers | Accélération vs avant | Pic RSS avant / 1 / 4 | Erreurs avant / 1 / 4 |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 2.707 s | 2.725 s | 1.805 s | 1.500× | 91.41 / 94.09 / 100.30 Mio | 0 / 0 / 0 |
| 10 | 5.276 s | 5.331 s | 3.887 s | 1.357× | 95.34 / 95.10 / 105.97 Mio | 0 / 0 / 0 |
| 20 | 10.465 s | 10.545 s | 7.488 s | 1.398× | 97.80 / 101.06 / 111.23 Mio | 0 / 0 / 0 |

Les 27 exécutions ont produit des résultats scientifiques identiques entre modes pour chaque charge. Les charges de 5, 10 et 20 opérations ont effectué respectivement 6, 12 et 24 appels HTTP par exécution.

| Opérations | SHA-256 scientifique commun |
|---:|---|
| 5 | `592f82562ba616fa498055c105345bd7adde8ad8675820e7a71718852219eb70` |
| 10 | `b9cf25233d07a4af4fd51b69c5be21b7a5e6b82cd24b2e1b0b09667f96d165fa` |
| 20 | `cfae66719d43cc93f27402b62412f08778b7660dcd5ee28cf15ea9e7887d7584` |

Les 20 tests de compatibilité et les 13 tests de lot passent. Les scénarios couvrent le graphe invalide, les dépendances, les 429 et les quotas persistants, la reprise après pause, un arrêt simulé avant commit, les collisions DuckDB et de watermark, la concurrence sur l’outbox et la consolidation des gros résultats. Le pont HTTP authentifié a aussi été testé de bout en bout avec le runtime isolé.
