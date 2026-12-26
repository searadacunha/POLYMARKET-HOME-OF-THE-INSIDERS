# Polymarket | Une décision distribuée entre plusieurs comptes
25 décembre 2026 · Heures UTC · Étude exploratoire sur main, a3f7cbcfba82cb207c1e76de03136738e358b886

**Conclusion.** On peut reconnaître une façon collective d’exécuter des ordres et formuler une attente sur les comptes susceptibles de suivre. La qualité de l’information à l’origine du choix reste indéterminée. NO_EDGE_VALIDATED reste justifié.

## 1. Hypothèse et test

Une consigne répartie entre plusieurs comptes devrait laisser des traces même lorsque l’opération ne paraît pas spectaculaire. Il devrait être possible de retrouver le groupe à partir d’achats ordinaires, d’une sortie commune puis de la réapparition des mêmes adresses dans un ordre similaire. La répétition sur des opérations de sens différent est plus discriminante qu’un achat simultané après une annonce. Des comptes suivant le même service ou un automate partagé sont des explications concurrentes sérieuses.

Le script parcourt la bande du contrat 0x3488f31e6449f9803f99a8b5dd232c7ad883637f1c86e6953305a2ef19c77f20. Il retient les groupes d’adresses intervenant dans une minute glissante à même prix (six décimales), même issue et même côté, avec au moins deux transactions distinctes. Il classe les intersections entre deux jours UTC par nombre de comptes communs. Ni les profits, ni les noms, ni les retraits, ni les créations de comptes ne définissent le classement. Les prix de deux vagues différentes peuvent différer.

La coupure du 27 février à 01 h a été choisie après observation du cas. La relecture respecte la chronologie des entrées mais la découverte reste rétrospective. Le script se sert du classement pour repérer les 21, puis consulte les étiquettes. À 15 secondes le premier groupe est différent. À 30 secondes on retrouve 16 des 21, à 60 et 120 secondes les 21. Aucune durée ne sert de seuil d’achat. Aucune p-value sur les groupes chevauchants.

## 2. Déroulement

| UTC | Observation | Inférence admissible |
|---|---|---|
| 24 février 17:20:26–17:21:08 | 21 achètent NO à 0,86 | Première liste disponible sur la bande partielle. |
| 25 février 20:59:10 | Sept des 21 rachètent NO à 0,90 | Renforcement à un prix plus cher pour NO. |
| 27 février 00:13:44–00:13:50 | 26 vendent NO à 0,91, dont les 21 | On peut isoler les comptes récurrents. Seuls 11 soldes sont exactement réconciliables à 0,01 part près sur cette bande. |
| 27 février 20:49:57 | Trois expositions YES apparaissent dans le même règlement 0xd05eead59ae9747d6b92abc6657368a0fcfd19e8c06efc7604e60781042e48b4 | La bande affiche 79 694,58 NO achetés par 0x94a428cf… Les historiques de froshoo et unfiltered009 montrent respectivement 5 579 et 1 917,62 YES exécutés à 0,16. DimBull affiche +5 437 sur l’échéance. L’heure de soumission manque. |
| 27 février 21:09:45–21:09:57 | Les sept premiers du noyau par date de création achètent dans cet ordre, toutes les deux secondes, 42 106 YES au total à 0,16 | Le cinquième est Lettucehead718. Les rangs 8 à 21 ne suivent pas immédiatement. |
| 28 février 00–06 h | 21 sur 21 achètent uniquement YES dans la bande à deux faces, 645 452,82 parts pour 103 081,27 USDC avant frais | Prix moyen pondéré 0,15970. Avant 03:52:19, les 21 sont déjà présents pour 65 152,24 USDC. |
| 28 février 03:52:19 | 31 comptes dont 18 du noyau et 30 des 36 récents échangent dans un même règlement à 0,13 côté YES | Les deux ensembles se recoupent. Taille cumulée 307 676 YES, soit 39 997,88 USDC. Une enveloppe de 40 000 est plausible, mais la proximité d’un chiffre rond a été remarquée après coup. |
| 28 février 06:53:59–06:54:07 | Les 21 rachètent YES à 0,95 | Même méthode d’exécution après les annonces. Elle est compatible avec un outil systématique. |

**Contrôle comptable du règlement de 03:52:19.** Dans bloc035219.csv, 347 071,23545 NO achetés moins 18 968,49 NO cédés donnent 328 102,74545 parts. En face, 307 676 YES du groupe étendu plus 20 426,74545 autres YES donnent exactement le même total. La sélection des 31 utilise les noms historiques et Lettucehead718. Seuls les 18 du noyau pouvaient être retenus par la règle initiale. Le résumé horaire du dépôt limite sa liste à cinq hashes triés par compte et par heure. Il ne montre ce hash que pour 19 comptes. La bande à deux faces permet le décompte complet dans cet échange.

## 3. Ce que disent les portefeuilles

Le calcul soustrait deux paiements de scénarios adjacents dans chaque vecteur de règlement. Déplacer la frappe d’avant l’échéance du 28 à après cette échéance isole les parts nettes de ce contrat, indépendamment d’un pari sur le 27 ou le 1er mars. Cette différence est une sensibilité en parts. Elle ne représente ni l’argent déboursé ni la fortune du compte.

Les 35 historiques détaillés passent ensemble de −58 355,07 à minuit le 27 à un résidu absolu cumulé de 0,03 à 01 h. À 20 h le résidu vaut 0,02. Trente restent négatifs sur le 27 à 20 h. À minuit le 28, 25 sont positifs sur le 28, pour 209 844,67 parts nettes au total. À 05 h, les 35 sont positifs sur le 28, chacun entre 26 862 et 41 268 parts. Le total est de 1 182 004,19 contre 80 960,96 sur le 1er mars. L’exposition privilégie l’échéance proche. Un report d’échéance ou une couverture peuvent expliquer certaines jambes, beaucoup moins bien cette concentration finale. Une exposition ailleurs reste possible.

Les 36 comptes récents du G38 ont une séquence NO puis YES toutes échéances confondues. Le rapport du registre en relève 35 sur le seul contrat du 28. Son fichier détaillé contient 35 comptes et omet BananaBreadDude. La bande à une ligne par transaction n’en retrouve que 20 des 36 sur ce contrat. Les deux anciens comptes ne font pas partie de cette sélection. Les 35 profils détaillés couvrent 2 882 lignes de transactions sur plusieurs échéances et 749 fenêtres. Les transferts de parts ne sont pas intégralement vérifiés.

**Lettucehead718** figure déjà dans la phase 2 et dans la population de référence Relay. Sa participation récurrente hors G38 est le point à examiner. Il finance via deux ordres Base vers Polygon de 10 et 16 299 USDC en entrée. Deux ordres de sortie vers la même adresse Solana portent sur 10 et 63 683,883211 USDC.e en entrée le 2 mars. Ces flux ne mesurent ni sa fortune ni le gain du seul marché. La phase 2 donne 18 670,52 d’achats, 2 522,52 de ventes et 58 231,96 de règlement, soit +42 083,96 sur le contrat. La bande partielle montre 1 261 NO à 0,86 et 1 511 à 0,90, puis la vente de 2 772 à 0,91. Marge brute de cette jambe 78,16 USDC. Son activité nocturne couvre plusieurs prix de 0,13 à 0,20. L’absence d’ordre exécuté au-dessus ne révèle aucun plafond de prix. Le bénéficiaire commun du G38 ne lui est pas attribué.

## 4. Réfutations et portée

- Le plus grand groupe sans recouvrement à la coupure compte 12 adresses. Entre minuit et 06 h, neuf y sont actives, les neuf achètent NO et trois en revendent. Des groupes synchronisés défendent donc des directions opposées. Ce contrôle diffère en activité et ancienneté. Il ne fournit pas un taux de faux positifs.
- La première transaction YES chez un autre compte après la séquence de 21:09 est à 0,16 deux secondes plus tard, puis la première au-delà d’une minute à 0,17 et d’une heure à 0,22. La nuit ramène des exécutions à 0,13. Deux secondes après 03:52:19, on trouve 155 YES à 0,14. À 04:00:09, 12 parts seulement s’échangent à 0,13. Ces observations ne garantissent pas la capacité d’acheter le volume voulu. À 0,16 puis 0,13, la baisse relative atteint 18,75 %.
- Les 42 000 transactions sont distinctes par hash. Les 40 000 lignes de l’autre archive commencent le 27 à 23:30:11 et recouvrent la première. Elles ne s’additionnent pas. Aucune ligne identique dans les achats nocturnes retenus du groupe étendu. Le rapprochement par hash montre que 99 967,38 USDC du noyau sur 103 081,27 figurent sous une autre adresse dans la première bande. Le champ tape_actor mesure cette concordance, sans prouver qui a initié chaque ordre.
- Le test de répétition sur deux jours ne donne aucun groupe sur les extraits Ballon d’Or (2 632 lignes, 30 adresses) ou f2020 (212 813 exécutions, 143 adresses actives sur 153). La fenêtre Maduro de 3 584 lignes sur une journée est inéligible par construction. Ces échantillons filtrés ne sont pas des marchés complets. Un événement indépendant validant l’avantage manque.
- Les travaux antérieurs étudient aussi les comportements. Le test gelé sur les mouvements collectifs couvre 357 événements, avec un excès apparié de 2,4 points et un intervalle de −1,0 à +5,8. Il manque de puissance. Les tests de copie et de carnet répondent à la question du coût d’exécution. Aucun ne valide la réapparition ordonnée d’un même groupe comme source de rendement. Les comptes choisis après succès, les autres événements corrélés et les données de retrait postérieures ne peuvent servir à former une alerte.

## 5. Protocole prospectif

Enregistrer toutes les cohortes récurrentes avant leur prochain mouvement, y compris les perdantes. Figer les membres et leur ordre, conserver l’heure de réception locale et regrouper les règlements par hash. Vérifier les deux faces, les échéances voisines et les transferts. À la réapparition des premiers membres, prédire séparément quels autres comptes interviendront et si le prix accessible après réception surpasse celui de témoins comparables. Mesurer les absences, les ordres contraires, les carnets disponibles et la profondeur après latence. Déduire frais et impact, comparer à des groupes d’ancienneté, de participation et de liquidité semblables, séparer par événement. Abandonner l’hypothèse de coordination prédictive si l’ordre n’aide plus après contrôle du mécanisme de file. Abandonner l’hypothèse de profit si le gain disparaît au premier prix exécutable. Aucun ordre réel n’a été passé.

## Reproduction et sources

À la racine du dépôt au commit indiqué, lancer python /chemin/vers/rejouer.py avec pandas, numpy et pyarrow. Les CSV sont réécrits à côté du script. Les profils Iran, Iran_deux_faces, Maduro, Ballon et f2020 portent sur des périmètres différents. Les volumes sont bruts, les deux issues observées ne prouvent pas une couverture simultanée. Les adresses dans plusieurs fichiers peuvent être les mêmes. Les fichiers sources sont référencés dans le script. Les anciennes études se trouvent dans EDGE_VERDICT.md et investigations/collective-exposure-falsification/README.md. Les flux sont dans research_notes/cross-investigation-relay-transfers-2026-11-20/data/transfers.csv.

Les tensions étaient publiques avant les premières exécutions YES du groupe. L’heure de l’autorisation rapportée le 2 mars ne faisait pas partie des variables publiques. L’annonce israélienne ne suffisait pas à elle seule à établir la participation américaine.

- [Reuters, 27 février](https://www.reuters.com/world/middle-east/trump-says-more-iran-talks-expected-friday-2026-02-27/)
- [Times of Israel, 28 février](https://www.timesofisrael.com/liveblog_entry/israel-has-launched-a-preemptive-attack-on-iran-defense-minister-katz-says-sirens-sound-across-israel/)
- [Reuters, chronologie du 2 mars](https://www.reuters.com/business/aerospace-defense/top-us-general-outlines-initial-timeline-us-military-operation-iran-2026-03-02/)
- [Fonctionnement du carnet](https://docs.polymarket.com/concepts/prices-orderbook)
- [Instantané GitHub](https://github.com/searadacunha/POLYMARKET-HOME-OF-THE-INSIDERS/tree/a3f7cbcfba82cb207c1e76de03136738e358b886)
