# GitHub Swipe

Projet Big Data / MLOps (M2 IA, AAG communes Big Data et ML Ops) : un recommandeur de dépôts GitHub open source présenté comme une application de swipe. L'utilisateur voit une carte par dépôt (description, langage, topics, étoiles, extrait du README), swipe à droite s'il est intéressé, à gauche sinon, et le moteur apprend ses préférences au fil des swipes.

## Démarrage du socle local

Avec Docker en mode conteneurs Linux et Compose 2.30 ou supérieur, copie `.env.example` en `.env` (`Copy-Item .env.example .env` sous PowerShell). Renseigne `POSTGRES_PASSWORD` et reporte le même mot de passe, encodé pour une URL si nécessaire, dans `SERVING_DB_URL` selon le modèle indiqué. Les variables de MinIO, Trino et GitHub sont réservées aux étapes d'intégration correspondantes.

```sh
docker compose config
docker compose up -d --wait --wait-timeout 180
docker compose ps
docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --list
curl -fsS http://127.0.0.1:5000/health
```

Sous PowerShell, utilise `curl.exe` pour la dernière commande. Les trois services doivent être `healthy`, le contrôle Kafka doit sortir avec le code 0 et MLflow doit répondre `OK`. Depuis l'hôte, utilise `localhost:9092` pour Kafka, `localhost:5433` pour PostgreSQL et `http://localhost:5000` pour MLflow. Les conteneurs utilisent les adresses internes de `.env.example`.

`docker compose down` arrête le socle en conservant les volumes PostgreSQL, Kafka et MLflow.

Le sujet correspond à l'exemple « recommandation de dépôts » des consignes, et mobilise directement les cours du module : algorithmes de recommandation et recherche sémantique (N. Dugué), Kafka et Spark (G. Gottis), Azure (A. Yartseva). L'architecture en trois couches (extraction, entrepôt, orchestration) est reprise d'ADWH et adaptée au sujet ; aucun extracteur métier, secret ni donnée d'ADWH n'est réutilisé.

## Correspondance avec les attentes des enseignants

| Attente des consignes | Réponse du projet |
| --- | --- |
| **Step 1.** Ingestion et visualisation temps réel des données de l'API GitHub, pipeline de bout en bout collecte → traitement → stockage | Deux flux. Un flux batch incrémental (Search API, README, stargazers) orchestré par Airflow. Un flux continu publié dans Kafka : les événements publics GitHub (`WatchEvent`, `ForkEvent`, interrogés toutes les 60 s avec ETag) et surtout les swipes des utilisateurs, qui sont de vrais événements temps réel. Spark Structured Streaming consomme Kafka. |
| Stockage adapté | MinIO (données brutes immuables), Iceberg (Bronze/Silver/Gold analytique), PostgreSQL + pgvector (service temps quasi réel : embeddings, profils, recommandations). |
| Dashboard de visualisation | Metabase sur Trino : corpus (langages, topics, popularité, fraîcheur) et moteur (taux de likes, Precision@K, couverture, par version de modèle). |
| Containerisation | Chaque composant est une image Docker, assemblée par Docker Compose, versions figées. |
| **Step 2.** Valoriser les données par l'IA pour des particuliers ou organisations, déployer un modèle ML alimenté par les données | Recommandation personnalisée de dépôts pour un développeur (découverte, veille, repérer l'existant et les concurrents de son propre projet). Modèle servi par une API FastAPI. |
| Évaluer le modèle | Évaluation hors ligne sur l'historique d'étoiles GitHub (Precision@K, Recall@K, NDCG@K, couverture, diversité) contre trois baselines ; évaluation en ligne sur les swipes (taux de likes, A/B). |
| **Step 3.** Évaluation continue, réentraînement déclenché par l'évaluation, monitoring des données, modèle « streaming » | Profil utilisateur mis à jour en ligne à chaque swipe (apprentissage streaming) ; métriques en ligne calculées en continu ; réentraînement du ranker déclenché par seuils (baisse du taux de likes, drift des embeddings, volume de nouveaux swipes) ; promotion champion/challenger après A/B. |
| Intégrer la pipeline, containerisation | DAG Airflow de bout en bout, déploiement Docker Compose en local puis sur Azure (crédits étudiants). |
| Livrables de février | Rapport technique court, dépôt GitHub avec README d'utilisation, soutenance démontrant chaque étape de la pipeline (voir la fin du document). |

## Architecture cible

```mermaid
flowchart LR
    subgraph Sources
      GHS[GitHub Search / Repos / README / Stargazers]
      GHE[GitHub Events API]
      APP[App de swipe Streamlit]
    end

    GHS --> EX[Extracteur Python batch]
    GHE --> PE[Producteur événements]
    APP -->|swipes| K
    PE --> K[(Kafka)]
    EX -->|JSON brut + Parquet| RAW[(MinIO raw)]
    K --> SS[Spark Structured Streaming]
    SS --> RAW
    SS -->|mise à jour des profils| PG[(PostgreSQL + pgvector)]

    RAW --> DBT[Spark + dbt]
    DBT -->|Bronze / Silver / Gold| ICE[(Iceberg via Polaris)]
    ICE --> TR[Trino] --> MB[Metabase]

    ICE --> EMB[Embeddings Sentence-BERT] --> PG
    ICE --> TRAIN[Entraînement + évaluation]
    TRAIN --> MF[MLflow : runs, registre]
    MF --> API[API de recommandation FastAPI]
    PG --> API
    API --> APP

    AIR[Airflow] -. orchestre .-> EX
    AIR -. orchestre .-> DBT
    AIR -. orchestre .-> EMB
    AIR -. orchestre .-> TRAIN
    MON[Monitoring : métriques, drift, alertes] --- AIR
```

| Couche | Stack | Responsabilité |
| --- | --- | --- |
| Extraction batch | Python 3.11+, `uv`, `httpx`, Polars/PyArrow | Recherche incrémentale des dépôts, README, topics, stargazers avec date d'étoile ; écriture brute dans MinIO |
| Ingestion continue | Kafka (mode KRaft), producteur Python, Spark Structured Streaming | Topics `github.events`, `swipes`, `recommendations.served` ; persistance en raw et mise à jour des profils |
| Entrepôt | MinIO, Spark, dbt, Iceberg, Polaris | Bronze, Silver, Gold ; historisation et rejeu |
| Accès analytique | Trino, Metabase | Dashboard corpus et dashboard moteur |
| Service temps quasi réel | PostgreSQL + pgvector | Embeddings des dépôts, index kNN, profils utilisateurs, file de cartes à présenter |
| ML | Sentence-Transformers, scikit-learn / LightGBM | Embeddings, génération de candidats, ranker, baselines |
| MLOps | MLflow (tracking + Model Registry), Airflow | Versionnement des runs, champion/challenger, réentraînement déclenché |
| Service | FastAPI | `GET /recommendations/{user}`, `POST /swipe` (publie dans Kafka), lecture du modèle champion |
| Application | Streamlit | Cartes de dépôts, boutons Like / Pass, page « mes likes », bascule A/B transparente |
| Supervision | Prometheus, Grafana, Alertmanager (ou alertes Airflow pour le MVP) | Santé des services, latence, fraîcheur, quotas API, drift |
| Déploiement | Docker Compose, Azure (VM ou Container Apps) | Local d'abord, puis distant |

Le stockage est séparé en trois usages, comme demandé dans l'exemple des enseignants : brut (MinIO), analytique (Iceberg/Trino), exploitation temps quasi réel (pgvector). Les tokens et mots de passe passent par variables d'environnement (`.env`, jamais commité).

## Données

### Sources GitHub

| Endpoint | Usage | Rythme |
| --- | --- | --- |
| `GET /search/repositories` | Catalogue de dépôts candidats (requêtes par langage et topic, `stars:>50`, `pushed:>` une date) | Batch quotidien, 30 requêtes/min |
| `GET /repos/{owner}/{repo}` et `/readme` | Métadonnées complètes et README | Batch, incrémental sur `pushed_at` |
| `GET /repos/{owner}/{repo}/stargazers` (en-tête `application/vnd.github.star+json`) | Liste des utilisateurs ayant mis une étoile, avec `starred_at` | Batch hebdomadaire sur un sous-ensemble |
| `GET /events` | Flux public d'événements (`WatchEvent` = nouvelle étoile, `ForkEvent`) | Polling 60 s avec ETag, publication Kafka |

Les étoiles GitHub servent de feedback implicite : elles fournissent des milliers de « likes » réels pour entraîner et évaluer le modèle hors ligne, ce qui résout le démarrage à froid du projet. Les swipes de l'application fournissent le feedback explicite (likes et dislikes).

### Contrat de données

- **Dépôt :** `repository_id` (clé, stable), `full_name` (affichage, peut changer), description, topics, langage principal, étoiles, forks, `created_at`, `pushed_at`, URL, indicateurs fork/archivé, licence.
- **Texte :** README source, langue détectée, nombre de mots, ratio texte/code, texte nettoyé (sans Markdown, badges, blocs de code), empreinte de contenu.
- **Embedding :** vecteur, nom et version du modèle d'embedding, empreinte du texte encodé.
- **Interaction :** `user_id` pseudonymisé, `repository_id`, type (`star`, `like`, `pass`), source (`github` ou `app`), horodatage, `model_version` et position de la carte quand l'interaction vient de l'application.
- **Recommandation servie :** `user_id`, liste ordonnée, scores, `model_version`, groupe A/B, horodatage.
- **Traçabilité :** date de collecte, endpoint, `batch_id`, version du prétraitement, statut d'extraction.

Le traitement est idempotent : une nouvelle collecte met à jour un dépôt sans créer de doublon, et un swipe rejoué n'est compté qu'une fois (clé `event_id`).

### Critères d'inclusion

README en anglais de plus de 100 mots, dépôt non fork et non archivé, au moins 50 étoiles pour le catalogue servi. Les dépôts exclus sont conservés en Silver avec la raison d'exclusion, pour audit.

## Modèle de recommandation

La recommandation suit le schéma classique en deux temps vu en cours : génération de candidats, puis classement.

1. **Représentation des dépôts.** Embedding Sentence-BERT (par exemple `all-MiniLM-L6-v2`, à comparer avec un modèle plus grand si les ressources le permettent) du texte `description + topics + README nettoyé tronqué`. Stocké dans pgvector.
2. **Profil utilisateur, mis à jour en streaming.** Vecteur de profil de type Rocchio : moyenne pondérée des dépôts likés moins une fraction de la moyenne des dépôts passés, avec décroissance temporelle. Il est recalculé à chaque swipe reçu dans Kafka ; c'est la partie « apprentissage streaming » demandée au Step 3.
3. **Génération de candidats.** kNN cosinus entre le profil et les embeddings (pgvector), plus un quota de dépôts populaires ou en tendance (flux `WatchEvent`) et d'exploration aléatoire (epsilon-greedy) pour éviter la bulle de filtre et continuer à apprendre.
4. **Classement.** Classifieur global like/pass (régression logistique en baseline, LightGBM ensuite) sur des variables : similarité cosinus profil/dépôt, log des étoiles, tendance récente, correspondance de langage, chevauchement de topics, ancienneté, position de la carte. Entraîné sur les étoiles GitHub (positifs) avec échantillonnage de négatifs, puis affiné avec les swipes.
5. **Démarrage à froid.** Un nouvel utilisateur choisit 3 à 5 langages ou topics, ou donne son pseudo GitHub pour importer ses étoiles publiques (avec son accord).

### Baselines

Aléatoire, popularité (étoiles), et contenu seul (kNN cosinus sans ranker). Le modèle n'a de valeur que s'il bat clairement les trois.

### Évaluation

- **Hors ligne :** sur les étoiles GitHub, découpage temporel par utilisateur (les étoiles les plus récentes en test). Métriques Precision@K, Recall@K, NDCG@K (K = 10), couverture du catalogue, diversité intra-liste, nouveauté. Chaque run est enregistré dans MLflow avec la version du corpus.
- **En ligne :** taux de likes global et par position, taux de likes sur les 20 premiers swipes d'un nouvel utilisateur (démarrage à froid), latence de l'API. Calculés en continu par Spark Streaming et affichés dans le dashboard.
- **A/B :** les utilisateurs sont affectés de façon déterministe (hash de `user_id`) au champion ou au challenger ; comparaison du taux de likes avec intervalle de confiance avant toute promotion.

Le volume de swipes réels restera faible (équipe, camarades, jury). C'est pourquoi la sélection repose d'abord sur l'évaluation hors ligne, le A/B servant de validation et de démonstration ; cette limite est à écrire dans le rapport.

## Structure du dépôt

```text
github-swipe/
  README.md
  .env.example
  docker-compose.yml
  extractor/            # API GitHub -> JSON/Parquet -> MinIO ; producteur d'événements -> Kafka
  streaming/            # jobs Spark Structured Streaming (swipes, événements, métriques en ligne)
  warehouse/            # dbt : models/raw (Bronze), models/staging (Silver), models/marts (Gold)
  orchestrator/dags/    # DAG Airflow
  ml/                   # embeddings, candidats, ranker, baselines, évaluation, enregistrement MLflow
  api/                  # service FastAPI de recommandation
  app/                  # application de swipe Streamlit
  monitoring/           # Prometheus, Grafana, règles d'alerte, rapports de drift
  deployment/           # configuration Azure
  tests/                # tests unitaires, contrats de données, tests d'intégration
  docs/                 # contrats d'interface, kit d'équipe, décisions, rapport technique
    contrats.md         # schémas, topics, tables, API, ports, variables : référence commune
    equipe/             # une fiche et un prompt par personne
```

## Étapes de réalisation

### 1. Extraction batch

- Token GitHub via variable d'environnement ; pagination ; respect de `X-RateLimit-Remaining` et `Retry-After` ; gestion des `403`/`429`, des erreurs transitoires et des dépôts sans README.
- Collecte incrémentale sur `pushed_at`, checkpoint enregistré seulement après écriture réussie dans MinIO.
- Réponses brutes conservées avec date et source ; Parquet typé par lot (`batch_id`).

**Validation :** tests avec réponses mockées (pagination, doublons, quota, README absent) ; une exécution réelle limitée produit des fichiers relisibles et rejouables sans rappeler l'API.

### 2. Ingestion continue avec Kafka

- Producteur qui interroge `GET /events` toutes les 60 s (respect de `X-Poll-Interval` et de l'ETag) et publie les `WatchEvent`/`ForkEvent` des dépôts du catalogue dans `github.events`.
- L'API FastAPI publie chaque swipe dans `swipes` et chaque liste servie dans `recommendations.served`.
- Jobs Spark Structured Streaming : persistance en raw (MinIO), mise à jour des profils dans PostgreSQL, calcul des métriques en ligne par fenêtre (taux de likes par version de modèle, tendance des étoiles).

**Validation :** un swipe dans l'application apparaît dans Kafka, modifie le profil et la carte suivante en quelques secondes ; un redémarrage du job ne double pas les comptes (checkpoints Spark, clé `event_id`).

### 3. Entrepôt : Bronze, Silver, Gold

- **Bronze :** lecture des Parquet et des événements bruts, métadonnées de chargement.
- **Silver :** dédoublonnage sur `repository_id`, normalisation, filtres d'inclusion avec raison d'exclusion, nettoyage du README (Markdown, badges, liens, blocs de code retirés et ratio texte/code conservé), détection de langue, pseudonymisation des `user_id`.
- **Gold :** `dim_repository`, `fct_interaction` (étoiles et swipes), `fct_recommendation`, tables agrégées pour le dashboard (langages, topics, tendances, métriques moteur).

**Validation :** tests dbt d'unicité, de non-nullité, de valeurs autorisées et de cohérence des volumes entre couches.

### 4. Dashboard (avant le ML)

Metabase sur Trino, avec deux tableaux de bord.

- **Corpus :** nombre de dépôts collectés et retenus, raisons d'exclusion, répartition des langages et topics, distribution des étoiles, dépôts en tendance (flux d'événements), fraîcheur des données.
- **Moteur :** taux de likes dans le temps et par version de modèle, Precision@K et NDCG@K des derniers runs, couverture du catalogue, latence API, groupes A/B.

**Validation :** les chiffres du dashboard correspondent à des requêtes Trino vérifiées à la main.

### 5. Modèle, évaluation et registre

- Calcul des embeddings orchestré par Airflow, uniquement pour les dépôts nouveaux ou modifiés (empreinte du texte).
- Baselines, puis contenu seul, puis ranker ; un run MLflow par configuration (version du corpus, paramètres, métriques, artefacts).
- Enregistrement dans le Model Registry ; alias `champion` et `challenger`.

**Validation :** un run est reproductible depuis une version du corpus ; le ranker bat les baselines sur NDCG@10 hors ligne, sinon la limite est documentée.

### 6. Service et application

- FastAPI charge le champion depuis MLflow, lit profils et embeddings dans pgvector, renvoie une liste de cartes et publie les swipes.
- Streamlit affiche une carte à la fois (nom, description, langage, topics, étoiles, extrait du README, lien), boutons Like / Pass, onboarding, page des likes.

**Validation :** temps de réponse de l'API mesuré ; parcours complet nouvel utilisateur → 20 swipes → recommandations visiblement adaptées.

### 7. Orchestration Airflow

- `dag_ingestion` (quotidien) : recherche, détails, README, écriture raw, checkpoint.
- `dag_transform` : dbt Bronze → Silver → Gold, contrôles qualité et volume.
- `dag_embeddings` : nouveaux dépôts → embeddings → pgvector.
- `dag_train_evaluate` : déclenché par calendrier ou par seuil ; entraînement du challenger, évaluation hors ligne, enregistrement MLflow.
- `dag_monitoring` (horaire) : calcul du drift, vérification des seuils, alertes.

Les jobs Kafka/Spark Streaming tournent en continu hors Airflow ; Airflow vérifie leur santé (dernier message reçu).

**Validation :** exécution réussie, échec simulé, reprise, pas de double comptage après relance.

### 8. Monitoring, drift et réentraînement

| Signal | Mesure | Action |
| --- | --- | --- |
| Fraîcheur | Âge du dernier lot et du dernier événement Kafka | Alerte |
| Qualité des données | Taux de README rejetés, champs manquants | Alerte, blocage du DAG aval |
| Drift des données | Distribution des langages/topics des nouveaux dépôts, distance moyenne des nouveaux embeddings au centroïde du corpus d'entraînement | Déclenche un réentraînement |
| Performance en ligne | Taux de likes glissant du champion sous un seuil fixé à partir de la baseline observée | Déclenche un réentraînement |
| Volume de feedback | N nouveaux swipes depuis le dernier entraînement | Déclenche un réentraînement |
| Service | Latence, erreurs API, quotas GitHub restants | Alerte |

Un réentraînement produit un **challenger**, jamais un remplacement direct. Promotion seulement si le challenger bat le champion hors ligne puis en A/B ; retour arrière possible vers le champion précédent.

**Validation :** une dérive simulée (injection de dépôts d'un langage absent du corpus) déclenche un challenger sans remplacer le champion.

### 9. Déploiement et livraison

- Docker Compose local, versions d'images figées, volumes et secrets externalisés.
- Déploiement Azure via les crédits étudiants (VM unique avec Compose pour commencer).
- README d'utilisation : prérequis, ressources minimales, démarrage, initialisation, lancement manuel des DAG, tests, ports, dépannage.

## Répartition du travail à trois

Chaque personne porte un bloc de bout en bout et en est le référent, mais tout le monde doit pouvoir expliquer l'ensemble de la pipeline à la soutenance (elle sert à « valider la compréhension des différentes étapes »). Les commits doivent montrer la participation de chacun au fil de l'eau ; on travaille par branches et pull requests relues par une autre personne.

| | A : Bastien, données | B : Vanessa, modèle | C : Samuel, MLOps et produit |
| --- | --- | --- | --- |
| Step | 1 (ingestion, stockage) | 2 (valorisation IA) | 3 (évaluation continue, déploiement) |
| Blocs | Extracteur batch, producteur d'événements, Kafka, Spark Streaming, MinIO, dbt Bronze/Silver/Gold, tests de qualité | Embeddings, profil streaming, candidats, ranker, baselines, évaluation hors ligne, MLflow et registre | API FastAPI, application Streamlit, dashboards Metabase, monitoring et drift, DAG de réentraînement, A/B, Docker Compose, Azure |
| Interfaces à livrer tôt | Tables Silver/Gold et schéma des topics Kafka (contrat de données) | Format du modèle enregistré et signature de prédiction | Schéma des événements `swipes` et `recommendations.served` |
| Rapport | Architecture et données | Modèle et évaluation | Monitoring, déploiement, limites |

Le DAG Airflow et `docker-compose.yml` sont partagés : chacun y ajoute ses services et tâches. Les interfaces entre les trois blocs sont fixées dans [`docs/contrats.md`](docs/contrats.md), et chaque personne a sa fiche avec jalons et prompt dans [`docs/equipe/`](docs/equipe/README.md).

## Calendrier

Le calendrier part de mi-novembre. La date exacte de soutenance de février est à confirmer ; l'épreuve théorique de décembre réduit la disponibilité ce mois-là.

| Période | Objectif | Démonstrable en fin de période |
| --- | --- | --- |
| Jusqu'au 30 novembre | Cadrage, contrats de données, `docker-compose.yml` de base, extracteur limité, baselines sur un petit jeu | Lot réel dans MinIO, Precision@10 de la baseline popularité |
| Décembre (allégé, examen) | Bronze/Silver/Gold, embeddings, dashboard corpus, API minimale | Dashboard corpus ; API qui renvoie des recommandations contenu seul |
| Janvier, 1re quinzaine | Kafka + Spark Streaming, application de swipe, ranker, MLflow | Swipe → Kafka → profil mis à jour → nouvelle carte |
| Janvier, 2e quinzaine | DAG complets, dashboard moteur, monitoring, drift, champion/challenger | Dérive simulée qui déclenche un challenger |
| Février, avant la soutenance | Déploiement Azure, rapport, README final, répétition | Démonstration complète sur l'instance distante |

## Ordre MVP

1. Collecte limitée → MinIO → Silver.
2. Dashboard corpus.
3. Embeddings + recommandation contenu seul + baselines, évaluées hors ligne.
4. API + application de swipe.
5. Kafka : swipes en streaming et profil mis à jour en ligne.
6. Ranker suivi dans MLflow, DAG complets.
7. Monitoring, drift, réentraînement champion/challenger, A/B.
8. Ensuite seulement : flux `github.events` pour la tendance, déploiement Azure, LightGBM, Grafana.

À chaque étape la chaîne reste démontrable, conformément au conseil des enseignants : construire une pipeline simple qui fonctionne, puis l'étoffer.

## Sécurité, données personnelles et limites

- Aucun token GitHub, secret MinIO, mot de passe ni clé ne doit être commité ; `.env.example` sans valeurs.
- Les stargazers sont des données personnelles (pseudonymes GitHub publics). Ils sont pseudonymisés dès Silver (hash salé), utilisés uniquement pour l'entraînement et l'évaluation, et jamais affichés. L'import des étoiles d'un utilisateur de l'application se fait avec son accord.
- Respect des quotas et conditions d'utilisation GitHub ; collecte limitée au minimum utile ; le contenu des README n'est pas réutilisé hors du service.
- La Search API ne garantit pas l'exhaustivité ; requêtes, dates et limites observées sont consignées.
- `GET /events` est un flux quasi temps réel (latence de quelques secondes à plusieurs minutes, 300 événements maximum) ; c'est une limite à mentionner.
- Le faible nombre d'utilisateurs réels limite la portée statistique de l'évaluation en ligne et de l'A/B.

## Livrables

- **Décembre :** épreuve théorique (50 % du module), indépendante du projet.
- **Février, projet (50 %) :**
  - court rapport technique : architecture, choix, modèles, fonctionnement, résultats, limites, contributions ;
  - dépôt GitHub avec README explicatif pour utiliser le projet ;
  - soutenance : démonstration de chaque étape de la pipeline (collecte, streaming, stockage, dashboard, recommandation, évaluation, réentraînement), justification des choix techniques et architecturaux.

Scénario de démonstration conseillé : un membre du jury crée un profil, swipe une vingtaine de cartes et voit les recommandations s'adapter ; on montre en parallèle le message dans Kafka, le run dans MLflow, le dashboard moteur, puis une dérive simulée qui déclenche un challenger.
