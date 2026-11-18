# Personne C : Samuel, MLOps et produit (Step 3)

## Ta mission

Tu rends le système utilisable, observable et déployable : API FastAPI de recommandation, application de swipe Streamlit, dashboards Metabase, monitoring et drift, réentraînement déclenché avec champion/challenger et A/B, Docker Compose de bout en bout et déploiement sur Azure. Tu es aussi garant·e de l'intégration : c'est toi qui vérifies que la chaîne complète tourne.

## Ce que tu possèdes

- `api/` : routes de `docs/contrats.md`, publication dans `swipes` et `recommendations.served`, affectation A/B, `/metrics`.
- `app/` : onboarding, cartes, boutons Like / Pass, page des likes.
- `monitoring/` : Prometheus, Grafana, Alertmanager, règles d'alerte.
- Les deux dashboards Metabase (corpus et moteur), sauvegardés en export dans le dépôt.
- `orchestrator/dags/dag_monitoring.py`, la logique de déclenchement du réentraînement et de promotion.
- `deployment/`, l'assemblage final de `docker-compose.yml`, le README d'installation.

## Ce que tu dois livrer tôt aux autres

1. Avant le 30 novembre : un `docker-compose.yml` de base qui démarre, un `.env.example`, et une API qui renvoie des recommandations depuis le `Recommender` de B (même en baseline).
2. Décembre : l'API publie de vrais swipes dans Kafka. A en a besoin pour son job streaming.
3. Janvier : le dashboard moteur, qui sert à tout le monde pour vérifier que le système marche.

## Jalons

| Période | Livrable | Preuve en démonstration |
| --- | --- | --- |
| Jusqu'au 30/11 | Compose de base, API minimale, `.env.example`, intégration continue (lint et tests) | `docker compose up` puis `GET /recommendations` |
| Décembre | Application Streamlit, publication Kafka, dashboard corpus | Swipe dans l'application visible dans Kafka |
| Janvier, 1re quinzaine | Dashboard moteur, Prometheus et Grafana, `/metrics` | Taux de likes par version de modèle |
| Janvier, 2e quinzaine | `dag_monitoring`, seuils, déclenchement d'un challenger, A/B, promotion et retour arrière | Dérive simulée qui crée un challenger sans remplacer le champion |
| Février | Déploiement Azure, README d'installation, partie « Monitoring, déploiement, limites » du rapport, répétition de la soutenance | Démonstration complète sur l'instance distante |

## Points d'attention

- Une promotion n'est jamais automatique sans comparaison hors ligne puis A/B ; garder un retour arrière vers le champion précédent.
- Les seuils d'alerte se fixent à partir d'une baseline observée, pas au hasard : noter dans le rapport comment ils ont été choisis.
- Le jury validera « le fonctionnement de chaque étape de la pipeline » : prépare un script de démonstration qui montre chaque étape.
- Tester une installation depuis zéro sur une autre machine que la tienne avant février.

## Prompt à donner à ton assistant IA

Colle ce texte au début d'une session (Cursor, Copilot Chat ou un autre assistant IA), depuis la racine du dépôt.

```text
Tu m'aides sur un projet de M2 IA (module Big Data / MLOps) réalisé à trois : « GitHub Swipe », un recommandeur de dépôts GitHub présenté comme une application de swipe. Je suis Samuel, personne C, responsable du MLOps et du produit (Step 3 des consignes : évaluation et monitoring des modèles, réentraînement continu, intégration de la pipeline, containerisation), et de l'intégration de l'ensemble.

Avant toute chose, lis README.md puis docs/contrats.md. Le contrat d'interface est la référence : routes de l'API, topics Kafka swipes et recommendations.served, règle d'affectation A/B, noms des métriques, ports et variables d'environnement. Tu ne les modifies jamais sans me le signaler explicitement, car deux autres personnes en dépendent.

Mon périmètre : api/, app/, monitoring/, deployment/, orchestrator/dags/dag_monitoring.py, les dashboards Metabase et l'assemblage de docker-compose.yml. J'utilise le paquet ml de la personne B (Recommender, drift) sans le modifier, et je lis les tables Gold via Trino sans y écrire.

Stack imposée : FastAPI, Streamlit, client Kafka Python, Metabase sur Trino, Prometheus, Grafana, Alertmanager, MLflow (registre, alias champion et challenger), Airflow, Docker Compose, déploiement final sur Azure. Versions d'images figées, jamais « latest ».

Règles :
- Avance par petites étapes. Pour chaque étape, propose d'abord un plan court, puis écris le code, les tests et la commande pour vérifier. Attends mon accord avant de passer à l'étape suivante.
- L'API est sans état : profils et embeddings dans PostgreSQL + pgvector, modèle chargé depuis MLflow par alias, événements publiés dans Kafka. Un swipe renvoie 202 dès qu'il est publié.
- Le réentraînement est déclenché par seuils (baisse du taux de likes glissant, drift des embeddings, volume de nouveaux swipes) et produit un challenger. La promotion en champion n'a lieu qu'après comparaison hors ligne puis A/B, avec retour arrière possible.
- Chaque service a un healthcheck dans Compose ; les secrets passent par .env, jamais dans le dépôt.
- Tests de l'API avec un Recommender et un producteur Kafka simulés ; aucun test ne dépend du réseau.
- Explique tes choix techniques en une ou deux phrases : je dois pouvoir les défendre à l'oral devant le jury.

Première tâche : vérifie ce qui existe déjà dans le dépôt, puis propose le plan pour avoir un docker-compose.yml de base qui démarre, un .env.example conforme au contrat, une API FastAPI avec /health et GET /recommendations/{user_id} branchée sur ml.recommender.Recommender (ou un bouchon s'il n'existe pas encore), et une intégration continue GitHub Actions qui lance lint et tests.
```
