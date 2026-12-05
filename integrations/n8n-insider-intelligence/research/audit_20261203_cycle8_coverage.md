# Cycle 8 · couverture et horodatages du marché Nobel 2025

Le runtime Mac 1.0.0 a terminé 8 opérations sur 8 le 3 décembre 2026 à 09:12 UTC, résultat `R-e84b37c6630075722b566ab7`. Les quatre documents de protocole ont répondu HTTP 200. Leurs empreintes locales étaient celles de la version 1.0.0. Celles vérifiées sur GitHub au commit `4c382b4c29dbe158a82d7a4bcf314caae9f2ceaf` étaient celles de la version 1.1.0. Les contrôles binomiaux exacts ont donné 0,623046875 et 0,0009765625. Le contrôle injecté a déclenché quatre règles temporelles et la passe sur 270 entrées n'a signalé aucune violation des invariants vérifiés. La disponibilité historique des sources demeure à établir.

## Recalcul reproductible

Le marché Nobel 2025 vérifié au cycle 8 indique `endDate=2025-10-10T00:00:00Z`. Le rapport de replay historique utilise le 10 octobre 2025 à 09:00 UTC pour l'annonce. Dans la bande publiée, 6 888 des 7 595 lignes de transactions (90,69 %) tombent entre ces deux bornes, borne supérieure exclue. Utiliser mécaniquement la fin planifiée aurait donc écarté cette fraction de l'échantillon pré-annonce. Sept lignes répètent l'ensemble des colonnes. La source n'inclut pas d'index de log. La seule répétition d'une ligne ne permet pas de trancher entre un doublon de collecte et deux événements distincts. Les lignes sont conservées.

Le calcul lit le CSV publié et compte les lignes dont `t` appartient à l'intervalle `[1760054400, 1760086800)`. L'empreinte SHA-256 du fichier est `fc60e3ee4bf0cda2e555b373cd73d2302d8c5da44f63b7610e1c72b4cc77c2c6`. Le cas a contribué à la découverte dans les travaux précédents. Il ne valide aucun modèle hors échantillon et le verdict global reste `NO_EDGE_VALIDATED`.

- [Bande et replay historique](../../../research_notes/nobel-strict-replay-2026-11-20/REPORT.md)
- [Communiqué officiel du Comité Nobel](https://www.nobelprize.org/uploads/2025/10/press-peaceprize2025.pdf)
