# Kit d'équipe GitHub Swipe

Ce dossier contient ce qu'il faut transmettre à chaque membre de l'équipe pour démarrer.

## Quoi donner à qui

| Document | Bastien (A, données) | Vanessa (B, modèle) | Samuel (C, MLOps et produit) |
| --- | --- | --- | --- |
| `README.md` à la racine : sujet, architecture, étapes, calendrier | oui | oui | oui |
| `docs/contrats.md` : schémas, topics Kafka, tables, API, ports, variables | oui | oui | oui |
| Consignes des enseignants (`AAG_v0.2_complete_topic_modeling.pptx.pdf`, à envoyer à part, hors dépôt) | oui | oui | oui |
| `docs/equipe/personne-A-donnees.md` : mission, jalons, prompt | oui | | |
| `docs/equipe/personne-B-modele.md` : mission, jalons, prompt | | oui | |
| `docs/equipe/personne-C-mlops-produit.md` : mission, jalons, prompt | | | oui |

Chacun lit aussi les fiches des deux autres, au moins les sections « Ce que tu dois livrer tôt aux autres » : ce sont ses propres dépendances.

## Règles de travail

- Une branche par tâche (`a/extracteur-search`, `b/baseline-popularite`, `c/api-health`), une pull request relue par une autre personne avant fusion dans `main` (branche protégée).
- Commits fréquents et à son nom : les enseignants demandent un dépôt « qui montre la participation de chacun·e au fur et à mesure ».
- Toute modification de `docs/contrats.md` passe par une pull request approuvée par les deux autres.
- `docker-compose.yml` et le DAG sont partagés : chacun ajoute ses services et tâches, sans modifier ceux des autres sans prévenir.
- Point d'équipe court chaque semaine : ce qui est fait, ce qui bloque, les interfaces qui changent.
- Les prompts des fiches sont un point de départ pour un assistant IA (autorisé par les consignes). Le code généré doit être compris, testé et défendable par celui ou celle qui le commite : la soutenance vérifie la compréhension de chaque étape.

## Message à envoyer à l'équipe

> Salut ! Pour le projet Big Data / MLOps, je propose « GitHub Swipe » : un recommandeur de dépôts GitHub où on swipe des cartes de projets, et le moteur apprend nos goûts. Ça couvre les trois steps des consignes (ingestion temps réel + stockage + dashboard, modèle de reco évalué, monitoring et réentraînement continu).
>
> Tout est dans le dépôt : le README pour la vue d'ensemble, `docs/contrats.md` pour les interfaces entre nos trois parties, et une fiche par personne dans `docs/equipe/` avec les jalons et un prompt prêt à coller dans votre assistant IA.
>
> Répartition : Bastien sur les données (ingestion, Kafka, Spark, dbt), moi sur le modèle (embeddings, reco, évaluation, MLflow), Samuel sur le MLOps et le produit (API, appli, dashboards, monitoring, déploiement). On cale un premier point cette semaine pour valider les contrats avant de coder. Premier objectif commun : une chaîne minimale qui tourne avant le 30 novembre.
