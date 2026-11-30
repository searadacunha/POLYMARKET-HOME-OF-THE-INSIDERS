# Incidents

## 2026-11-12 21:40 UTC : fichier de swap de 1 Go créé par le chargement du modèle local (Claude Code, Opus 5.5)

- Action : `scripts/e2e_openplanter.py` (test de bout en bout) a lancé `openplanter`, qui charge `deepseek-heretic` (≈ 6 Go) dans un Ollama privé.
- Effet mesuré : swap total 3 072 → 4 096 Mo, disque libre 13,66 → 12,57 Go, sous le plancher commun de 13,5 Go (bande 12-13,5 Go réservée au scellement PolySentinel, dont le plancher propre est 12 Go).
- Détection : le chien de garde a arrêté l'agent et le serveur Ollama privé 6 s après le démarrage (code 143), mais le fichier de swap était déjà créé ; la cause n'a pas été journalisée (le lanceur a tué le chien de garde pendant son arrêt).
- Cause : chargement lancé avec 876 Mo de swap libre ; le seuil de coupure du chien de garde (300 Mo) était trop bas pour devancer macOS. Le premier chargement (21:20, 1,69 Go de swap libre) était passé sans nouveau fichier.
- Corrections : le lanceur refuse de charger le modèle sous 1,5 Go de swap libre ; le chien de garde journalise la cause avant d'arrêter. Aucun nouveau chargement du modèle dans cette session.
- Non corrigé : le fichier de swap est rendu par macOS quand l'usage du swap baisse ; rien n'a été supprimé ni tué en dehors des processus de cette session.
