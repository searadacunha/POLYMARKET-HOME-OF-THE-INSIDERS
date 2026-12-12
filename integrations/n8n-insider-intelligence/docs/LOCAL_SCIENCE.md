# Expériences scientifiques locales

Le workflow n8n `POLYMARKET_MASTER_ORCHESTRATOR` déclenche une expérience par passage après les missions authentiques. Chaque expérience a sa propre clé DuckDB composée de la révision, du jour UTC et du nom. Les résultats, erreurs, budgets mesurés et empreintes sont enregistrés dans la table `local_experiments`. Après redémarrage, une expérience interrompue repart du dernier résultat validé de sa dépendance. Chaque calcul est en lecture seule et peut être relancé sans doubler une observation. Les dépendances en échec terminal bloquent leurs calculs descendants. Les tâches d'un jour antérieur expirent. Le contrôle synthétique est réutilisé après son premier succès.

| Expérience | Mesure |
|---|---|
| Couverture | Marchés observés, marchés résolus dans le périmètre, transactions et snapshots locaux, dates cohérentes, candidats à un inventaire de contrôles |
| Temporalité | Horodatages critiques manquants ou incompatibles avec la prédiction enregistrée |
| Portefeuilles | Positions observées, entrées invalides et ventes excédant les achats observés |
| Contrôles | Deux références binomiales exactes et fréquence de rejet sous la distribution nulle synthétique |

Les données sont limitées aux marchés historiques classés dans des catégories informationnelles, résolus dans le runtime, avec exclusions de marchés mécaniques et de conflits par règles. On vérifie l'ingestion antérieure à la coupure de la journée pour les transactions et entrées. Les bornes basées sur `end_date` décrivent le calendrier de marché. L'heure de publication d'une information demande une provenance indépendante. Le rapport du cycle 8 illustre une différence importante entre les deux. Les snapshots archivés dans d'autres jeux de données et les événements de portefeuille absents ne contribuent pas aux résultats. La complétude, le taux de faux positifs empirique et la réconciliation intégrale restent indéterminés.

La file utilise la limite mémoire DuckDB et les garde-fous sur le stockage existants. Chaque opération a un budget nul en HTTP et RPC. Les bornes CPU et temps mural sont coopératives. Une requête DuckDB en cours rend le contrôle à sa fin. Le rapport quotidien Gmail existant inclut les expériences, un relevé CPU et mémoire du processus, les limites, et les décisions scientifiques à examiner. La durée séparant deux missions inclut les calculs locaux et le transport Gmail.

## Activation sur le Mac

Depuis un clone propre de la branche Polymarket dédiée, exécuter `bash integrations/n8n-insider-intelligence/scripts/upgrade_mac.sh` dans le terminal du compte Mac qui fait tourner Polymarket. Le clone doit contenir l'historique de la branche. Le script lance les tests isolés et le benchmark, sauvegarde les sources et une copie de la base arrêtée, recharge le LaunchAgent Python Polymarket et vérifie les empreintes des documents servis par GitHub. Il conserve les identifiants, les workflows et toutes les données d'origine en place. Il conserve un plafond explicite de workers s'il est inférieur à la recommandation du benchmark.

Le benchmark rejoue des réponses fixes sous le limiteur existant. Il demande 1, 2, 4 et 8 workers pour 5, 10, 20, 40 et 60 étapes. Les charges de plus de 20 étapes dépassent le schéma historique. Les résultats à 1 worker offrent alors la référence séquentielle. Les mesures distinguent workers demandés et admis, temps CPU et mural, pic RSS, requêtes simulées et empreintes scientifiques. La configuration choisit la plus faible concurrence dont le temps agrégé se situe à 5 % du meilleur temps parmi les configurations réellement admises. La charge et les limites effectives peuvent réduire le nombre de workers au moment de l'exécution.

Le script attend ensuite les résultats du workflow n8n planifié. Le fichier `local-science-verification.json` indique si d'autres missions GPT ont été reçues pendant l'observation. Une preuve d'indépendance exige une progression scientifique avec le même dernier horodatage de réception de mission.
