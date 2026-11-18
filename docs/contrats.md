# Contrats d'interface

Ce document fixe ce que chaque bloc produit et consomme, pour que les trois personnes avancent en parallèle sans s'attendre. Toute modification passe par une pull request relue par les deux autres, et ce fichier est mis à jour dans la même PR que le code.

Conventions communes : horodatages en ISO 8601 UTC (`2026-11-18T14:03:00Z`), identifiant de dépôt `repository_id` = ID numérique GitHub (`bigint`), noms de colonnes en `snake_case`, messages Kafka en JSON UTF-8.

## Propriétaires

| Élément | Propriétaire | Consommateurs |
| --- | --- | --- |
| Zone raw MinIO, tables Bronze/Silver/Gold, topic `github.events` | A (Bastien) | B, C |
| Tables pgvector `repo_embedding` et `user_profile`, paquet `ml`, modèle MLflow | B (Vanessa) | C |
| API FastAPI, topics `swipes` et `recommendations.served`, application, dashboards, monitoring | C (Samuel) | A (persistance), B (feedback) |
| `docker-compose.yml`, `.env.example`, DAG Airflow | partagés | tous |

## Variables d'environnement (`.env.example`)

| Variable | Usage |
| --- | --- |
| `GITHUB_TOKEN` | Appels à l'API GitHub |
| `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`, `MINIO_ENDPOINT` | Stockage objet |
| `KAFKA_BOOTSTRAP_SERVERS` | `kafka:9092` dans Compose |
| `SERVING_DB_URL` | PostgreSQL + pgvector du service |
| `TRINO_URL` | Accès analytique |
| `MLFLOW_TRACKING_URI` | `http://mlflow:5000` |
| `PSEUDONYMIZATION_SALT` | Sel du hash des identifiants utilisateurs |
| `EMBEDDING_MODEL_NAME` | `sentence-transformers/all-MiniLM-L6-v2` par défaut |

Aucune valeur réelle dans le dépôt.

## Ports Docker Compose

| Service | Port hôte | Service | Port hôte |
| --- | --- | --- | --- |
| Trino | 8080 | MLflow | 5000 |
| Airflow (UI) | 8081 | API FastAPI | 8000 |
| Spark UI | 8082 | Streamlit | 8501 |
| Polaris | 8181 | Metabase | 3000 |
| MinIO API / console | 9000 / 9001 | Grafana | 3001 |
| Kafka | 9092 | Prometheus | 9090 |
| PostgreSQL service | 5433 | | |

## Zone raw (MinIO)

```text
s3://raw/github/search/ingestion_date=AAAA-MM-JJ/batch_id=<uuid>/*.json      # réponses brutes
s3://raw/github/repositories/ingestion_date=AAAA-MM-JJ/batch_id=<uuid>/*.parquet
s3://raw/github/stargazers/ingestion_date=AAAA-MM-JJ/batch_id=<uuid>/*.parquet
s3://raw/kafka/<topic>/date=AAAA-MM-JJ/*.parquet                              # persistance des topics
```

La zone raw est immuable : on ajoute des lots, on ne réécrit jamais.

## Topics Kafka

3 partitions chacun, rétention 7 jours, clé de message indiquée ci-dessous. `event_id` est un UUID qui sert à dédoublonner.

### `github.events` (A produit)

Clé : `repository_id`.

```json
{
  "event_id": "uuid",
  "github_event_id": "string",
  "type": "WatchEvent | ForkEvent",
  "repository_id": 123456,
  "full_name": "owner/repo",
  "actor_login": "string",
  "created_at": "2026-11-18T14:03:00Z",
  "ingested_at": "2026-11-18T14:04:10Z"
}
```

### `swipes` (C produit via l'API)

Clé : `user_id`.

```json
{
  "event_id": "uuid",
  "user_id": "string pseudonymisé",
  "repository_id": 123456,
  "action": "like | pass",
  "recommendation_id": "uuid",
  "position": 3,
  "model_version": "github-swipe-ranker/7",
  "ab_group": "champion | challenger",
  "ts": "2026-11-18T14:05:00Z"
}
```

### `recommendations.served` (C produit via l'API)

Clé : `user_id`.

```json
{
  "recommendation_id": "uuid",
  "user_id": "string",
  "model_version": "github-swipe-ranker/7",
  "ab_group": "champion | challenger",
  "items": [{"repository_id": 123456, "score": 0.82, "rank": 1}],
  "ts": "2026-11-18T14:04:59Z"
}
```

## Tables de l'entrepôt (Iceberg, lues via Trino)

Schéma Trino : `iceberg.<couche>`. Colonnes techniques présentes partout : `batch_id`, `ingested_at`, `transform_version`.

### Silver

| Table | Clé | Colonnes principales |
| --- | --- | --- |
| `silver.stg_repository` | `repository_id` | `full_name`, `description`, `topics` (array), `language`, `stars`, `forks`, `license`, `is_fork`, `is_archived`, `created_at`, `pushed_at`, `html_url`, `is_included`, `exclusion_reason` |
| `silver.stg_readme` | `repository_id` | `readme_raw`, `readme_clean`, `language_detected`, `word_count`, `text_code_ratio`, `content_hash` |
| `silver.stg_interaction` | `event_id` | `user_id` (hash salé), `repository_id`, `interaction_type` (`star`, `fork`, `like`, `pass`), `source` (`github`, `app`), `ts`, `model_version`, `position` |

### Gold

| Table | Clé | Contenu |
| --- | --- | --- |
| `gold.dim_repository` | `repository_id` | Dépôts inclus, métadonnées, `readme_clean`, `card_excerpt` (300 premiers caractères lisibles) |
| `gold.fct_interaction` | `event_id` | Toutes les interactions dédoublonnées |
| `gold.fct_recommendation` | (`recommendation_id`, `repository_id`) | Recommandations servies, avec `swiped_action` joint quand il existe |
| `gold.agg_corpus_daily` | (`day`, `language`) | Dépôts collectés, inclus, exclus par raison, étoiles médianes |
| `gold.agg_trending_daily` | (`day`, `repository_id`) | Nouvelles étoiles et forks du jour |
| `gold.agg_engine_daily` | (`day`, `model_version`, `ab_group`) | Cartes servies, likes, taux de likes, utilisateurs actifs |

Le texte encodé par B est `description + " " + " ".join(topics) + " " + readme_clean` tronqué à 512 tokens.

## Base de service (PostgreSQL + pgvector)

```sql
CREATE TABLE repo_embedding (
  repository_id bigint PRIMARY KEY,
  embedding     vector(384) NOT NULL,
  model_name    text NOT NULL,
  text_hash     text NOT NULL,
  updated_at    timestamptz NOT NULL
);
CREATE INDEX ON repo_embedding USING hnsw (embedding vector_cosine_ops);

CREATE TABLE user_profile (
  user_id     text PRIMARY KEY,
  profile     vector(384),
  n_likes     int NOT NULL DEFAULT 0,
  n_passes    int NOT NULL DEFAULT 0,
  onboarding  jsonb,            -- langages et topics choisis
  ab_group    text NOT NULL,
  updated_at  timestamptz NOT NULL
);

CREATE TABLE seen (
  user_id       text,
  repository_id bigint,
  PRIMARY KEY (user_id, repository_id)
);
```

B possède le schéma et la logique de mise à jour du profil. Le job Spark Streaming de A appelle la fonction de B pour mettre à jour le profil.

## Paquet `ml` (B fournit, C et A importent)

```python
from ml.recommender import Recommender
from ml.profile import update_profile

rec = Recommender.load(alias="champion")        # ou "challenger"
rec.model_version                               # "github-swipe-ranker/7"
rec.recommend(user_id: str, k: int = 10) -> list[tuple[int, float]]   # (repository_id, score), exclut les dépôts déjà vus

update_profile(conn, user_id: str, repository_id: int, action: str) -> None   # appelé à chaque swipe
```

## MLflow

- Expérience : `github-swipe`.
- Modèle enregistré : `github-swipe-ranker`, alias `champion` et `challenger`.
- Paramètres obligatoires de chaque run : `corpus_version` (snapshot Iceberg), `embedding_model`, `model_type`, hyperparamètres.
- Métriques obligatoires : `precision_at_10`, `recall_at_10`, `ndcg_at_10`, `coverage`, `intra_list_diversity`, et les mêmes pour les baselines dans des runs séparés (`model_type` = `random`, `popularity`, `content_only`).

## API FastAPI (C)

| Méthode | Route | Corps / réponse |
| --- | --- | --- |
| `POST` | `/users` | `{"pseudo": str, "languages": [str], "topics": [str]}` → `{"user_id": str, "ab_group": str}` |
| `GET` | `/recommendations/{user_id}?k=10` | → `{"recommendation_id", "model_version", "ab_group", "items": [{"repository_id", "full_name", "description", "language", "topics", "stars", "card_excerpt", "html_url", "score"}]}` |
| `POST` | `/swipe` | `{"user_id", "repository_id", "action", "recommendation_id", "position"}` → `202` |
| `GET` | `/health` | état des dépendances |
| `GET` | `/metrics` | format Prometheus |

Affectation A/B : `ab_group = "challenger" if int(sha256(user_id), 16) % 100 < CHALLENGER_PERCENT else "champion"`, `CHALLENGER_PERCENT` = 0 tant qu'il n'y a pas de challenger, 50 pendant un test.

## Métriques de monitoring (C expose, tous alimentent)

| Nom | Type | Source |
| --- | --- | --- |
| `ingestion_last_success_timestamp` | gauge | DAG d'ingestion (A) |
| `ingestion_rejected_ratio` | gauge | dbt (A) |
| `github_rate_limit_remaining` | gauge | extracteur (A) |
| `kafka_last_message_timestamp{topic}` | gauge | job streaming (A) |
| `embedding_drift_distance` | gauge | DAG monitoring (B fournit le calcul) |
| `like_rate_rolling{model_version,ab_group}` | gauge | job streaming (A) |
| `api_request_duration_seconds` | histogram | API (C) |
