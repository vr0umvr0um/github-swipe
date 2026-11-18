# Personne B : Vanessa, modèle (Step 2)

## Ta mission

Tu construis le moteur de recommandation et son évaluation : embeddings Sentence-BERT des dépôts, profil utilisateur mis à jour à chaque swipe, génération de candidats par kNN, ranker like/pass, baselines, évaluation hors ligne et suivi dans MLflow. Tu fournis aux autres un paquet Python `ml` qu'ils importent.

## Ce que tu possèdes

- `ml/` : embeddings, `profile.py` (`update_profile`), `candidates.py`, `features.py`, `ranker.py`, `recommender.py` (`Recommender`), `evaluation.py`, `drift.py`.
- Le schéma de la base de service (`repo_embedding`, `user_profile`, `seen`) et le service PostgreSQL + pgvector et MLflow dans Compose.
- `orchestrator/dags/dag_embeddings.py` et `dag_train_evaluate.py`.

## Ce que tu dois livrer tôt aux autres

1. Avant le 30 novembre : `Recommender.recommend` qui renvoie un résultat, même aléatoire ou par popularité, avec la signature de `docs/contrats.md`. C peut ainsi brancher l'API sans attendre le vrai modèle.
2. Début décembre : `update_profile` stable. A l'appelle depuis le job Spark Streaming.
3. Janvier : la fonction de calcul du drift des embeddings, que C appelle dans `dag_monitoring`.

## Jalons

| Période | Livrable | Preuve en démonstration |
| --- | --- | --- |
| Jusqu'au 30/11 | Baselines aléatoire et popularité, squelette du paquet `ml`, MLflow dans Compose | Run MLflow avec `precision_at_10` de la popularité |
| Décembre | Embeddings dans pgvector, recommandation contenu seul, protocole d'évaluation hors ligne sur les stargazers | Tableau des trois baselines dans MLflow |
| Janvier, 1re quinzaine | Profil Rocchio mis à jour en ligne, ranker (régression logistique), registre `champion` | 20 swipes changent visiblement les recommandations |
| Janvier, 2e quinzaine | LightGBM en challenger, exploration epsilon-greedy, calcul du drift | Challenger enregistré et comparé |
| Février | Partie « Modèle et évaluation » du rapport | |

## Points d'attention

- Découpage temporel par utilisateur pour l'évaluation hors ligne : jamais d'étoile future dans l'entraînement.
- Les négatifs sont échantillonnés (dépôts non étoilés) : documenter la méthode, elle influence fortement les scores.
- Le ranker doit battre les trois baselines ; sinon, le dire dans le rapport plutôt que de le cacher.
- Mesurer aussi couverture et diversité : un modèle qui ne recommande que les dépôts les plus étoilés est mauvais même avec une bonne Precision@K.

## Prompt à donner à ton assistant IA

Colle ce texte au début d'une session (Cursor, Copilot Chat ou un autre assistant IA), depuis la racine du dépôt.

```text
Tu m'aides sur un projet de M2 IA (module Big Data / MLOps) réalisé à trois : « GitHub Swipe », un recommandeur de dépôts GitHub présenté comme une application de swipe. Je suis Vanessa, personne B, responsable du modèle (Step 2 des consignes : valoriser les données par l'IA, déployer et évaluer un modèle ML).

Avant toute chose, lis README.md puis docs/contrats.md. Le contrat d'interface est la référence : la signature de Recommender, update_profile, les tables repo_embedding/user_profile/seen et les noms MLflow sont utilisés par les deux autres personnes. Tu ne les modifies jamais sans me le signaler explicitement.

Mon périmètre : ml/, la base PostgreSQL + pgvector de service, MLflow, orchestrator/dags/dag_embeddings.py et dag_train_evaluate.py. Je lis les données dans les tables Silver et Gold via Trino ; je n'écris jamais dans l'entrepôt. Tu ne touches pas à extractor/, streaming/, warehouse/, api/ ni app/.

Approche retenue :
- Embeddings Sentence-Transformers (all-MiniLM-L6-v2, dimension 384) du texte description + topics + README nettoyé, stockés dans pgvector avec index HNSW cosinus ; recalcul uniquement si l'empreinte du texte change.
- Profil utilisateur de type Rocchio (moyenne pondérée des likes moins une fraction des passes, décroissance temporelle), mis à jour à chaque swipe : c'est l'apprentissage « streaming » demandé au Step 3.
- Candidats : kNN cosinus sur le profil + quota de dépôts en tendance + exploration epsilon-greedy ; exclusion des dépôts déjà vus.
- Ranker like/pass : régression logistique d'abord, LightGBM ensuite, sur des variables (similarité cosinus, log des étoiles, tendance, langage, topics communs, ancienneté, position). Entraîné sur les étoiles GitHub (positifs) avec négatifs échantillonnés, puis affiné avec les swipes.
- Baselines obligatoires : aléatoire, popularité, contenu seul.
- Évaluation hors ligne : découpage temporel par utilisateur, Precision@10, Recall@10, NDCG@10, couverture, diversité intra-liste.
- MLflow : un run par configuration avec corpus_version, embedding_model, model_type et hyperparamètres ; modèle enregistré github-swipe-ranker avec alias champion et challenger.

Règles :
- Avance par petites étapes. Pour chaque étape, propose d'abord un plan court, puis écris le code, les tests et la commande pour vérifier. Attends mon accord avant de passer à l'étape suivante.
- Tout est reproductible : graines fixées, version du corpus enregistrée, aucune fuite temporelle entre entraînement et test.
- Le code est testé sur de petites données synthétiques, sans dépendre du réseau ni de la base réelle.
- Aucun secret dans le code ; variables d'environnement de docs/contrats.md.
- Explique tes choix (méthode, métrique, hyperparamètre) en une ou deux phrases : je dois pouvoir les défendre à l'oral devant le jury et dans le rapport.

Première tâche : vérifie ce qui existe déjà dans le dépôt, puis propose le plan pour avoir le squelette du paquet ml avec Recommender.recommend fonctionnel en baseline popularité, MLflow démarré dans Docker Compose, et un premier run qui enregistre precision_at_10 de la popularité sur un petit jeu.
```
