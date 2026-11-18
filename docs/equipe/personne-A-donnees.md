# Personne A : Bastien, données (Step 1)

## Ta mission

Tu construis la pipeline d'ingestion et de stockage : collecte batch de l'API GitHub, flux continu Kafka et Spark Structured Streaming, zone raw MinIO, entrepôt Bronze/Silver/Gold en dbt sur Spark et Iceberg, contrôles de qualité. Tout ce que B et C utilisent comme données vient de toi.

## Ce que tu possèdes

- `extractor/` : extracteur batch (Search API, détails, README, stargazers) et producteur `github.events` (API `/events`).
- `streaming/` : jobs Spark Structured Streaming qui persistent les topics en raw, appellent `ml.profile.update_profile` à chaque swipe et calculent `like_rate_rolling`.
- `warehouse/` : projet dbt, modèles Bronze, Silver, Gold et leurs tests.
- `orchestrator/dags/dag_ingestion.py` et `dag_transform.py`.
- Services Compose : MinIO, Kafka, Spark, Polaris, Trino.

## Ce que tu dois livrer tôt aux autres

1. Avant le 30 novembre : un lot réel (même 500 dépôts) dans `silver.stg_repository` et `silver.stg_readme`, lisible par Trino. B en a besoin pour ses premiers embeddings.
2. Avant le 30 novembre : les topics Kafka créés au démarrage de Compose, conformes à `docs/contrats.md`. C en a besoin pour l'API.
3. Courant décembre : `silver.stg_interaction` alimentée par les stargazers. B en a besoin pour l'évaluation hors ligne.

## Jalons

| Période | Livrable | Preuve en démonstration |
| --- | --- | --- |
| Jusqu'au 30/11 | Extracteur limité, MinIO, Bronze/Silver de base, Kafka dans Compose | Requête Trino sur `silver.stg_repository` |
| Décembre | Gold complet, stargazers, tests dbt, `dag_ingestion` et `dag_transform` | DAG vert dans Airflow, tests dbt verts |
| Janvier, 1re quinzaine | Producteur `github.events`, jobs Spark Streaming (raw, profils, like rate) | Un swipe apparaît en raw et modifie le profil |
| Janvier, 2e quinzaine | Métriques d'ingestion exposées, rejeu d'un lot, idempotence vérifiée | Relance d'un DAG sans double comptage |
| Février | Partie « Architecture et données » du rapport | |

## Points d'attention

- Rate limits : 30 requêtes/min pour la recherche, 5 000/h pour le reste avec token ; 1 000 résultats maximum par requête de recherche, donc découper par langage et par période.
- Forks, dépôts archivés, doublons, dépôts renommés (clé = `repository_id`, jamais `full_name`).
- Pseudonymiser `user_id` dès Silver avec `PSEUDONYMIZATION_SALT`.
- Le checkpoint de collecte n'avance qu'après écriture réussie dans MinIO.

## Prompt à donner à ton assistant IA

Colle ce texte au début d'une session (Cursor, Copilot Chat ou un autre assistant IA), depuis la racine du dépôt.

```text
Tu m'aides sur un projet de M2 IA (module Big Data / MLOps) réalisé à trois : « GitHub Swipe », un recommandeur de dépôts GitHub présenté comme une application de swipe. Je suis Bastien, personne A, responsable des données (Step 1 des consignes : ingestion temps réel, stockage, transformation).

Avant toute chose, lis README.md puis docs/contrats.md. Le contrat d'interface est la référence : tu ne modifies jamais un schéma, un topic, un nom de table ou une variable d'environnement qui y figure sans me le signaler explicitement, car deux autres personnes en dépendent.

Mon périmètre : extractor/, streaming/, warehouse/, orchestrator/dags/dag_ingestion.py et dag_transform.py, et les services MinIO, Kafka, Spark, Polaris et Trino dans docker-compose.yml. Tu ne touches pas à ml/, api/, app/ ni monitoring/ (sauf pour exposer mes métriques).

Stack imposée : Python 3.11+ avec uv, httpx, Polars/PyArrow ; MinIO ; Kafka en mode KRaft ; Spark (Structured Streaming pour les flux) ; dbt avec l'adaptateur Spark ; Iceberg via le catalogue Polaris ; Trino ; Airflow. Versions d'images Docker figées, jamais « latest ».

Règles :
- Avance par petites étapes. Pour chaque étape, propose d'abord un plan court, puis écris le code, les tests et la commande pour vérifier. Attends mon accord avant de passer à l'étape suivante.
- L'extracteur respecte les rate limits GitHub (X-RateLimit-Remaining, X-RateLimit-Reset, Retry-After), gère 403/429, la pagination, les dépôts sans README, et découpe les recherches pour rester sous 1 000 résultats par requête.
- Tout traitement est idempotent et rejouable : zone raw immuable partitionnée par ingestion_date et batch_id, dédoublonnage sur repository_id et event_id, checkpoint enregistré seulement après écriture réussie.
- Les identifiants d'utilisateurs GitHub sont pseudonymisés (hash salé) dès Silver.
- Chaque modèle dbt a des tests (unique, not_null, accepted_values, cohérence des volumes entre couches).
- Les appels HTTP sont testés avec des réponses mockées ; aucun test ne dépend du réseau.
- Aucun secret dans le code : tout passe par les variables listées dans docs/contrats.md, avec un .env.example sans valeurs.
- Explique tes choix techniques en une ou deux phrases : je dois pouvoir les défendre à l'oral devant le jury.

Première tâche : vérifie ce qui existe déjà dans le dépôt, puis propose le plan pour avoir un premier lot de 500 dépôts GitHub dans silver.stg_repository et silver.stg_readme, lisible par Trino, avec MinIO, Spark, Polaris, Trino et Kafka démarrés par Docker Compose.
```
