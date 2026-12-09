"""Minimal recommendation API, designed for local development and tests."""

from __future__ import annotations

import hashlib
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Protocol

from fastapi import FastAPI, Query
from pydantic import BaseModel, Field


class RecommenderProtocol(Protocol):
    model_version: str

    def recommend(self, user_id: str, k: int = 10) -> list[tuple[int, float]]: ...


class StubRecommender:
    """Deterministic fallback until the model package is available."""

    model_version = "stub/0"

    def recommend(self, user_id: str, k: int = 10) -> list[tuple[int, float]]:
        del user_id
        return [(index, round(1.0 - index / max(k, 1), 4)) for index in range(1, k + 1)]


class PublisherProtocol(Protocol):
    def publish(self, topic: str, key: str, value: dict[str, Any]) -> None: ...


class NoopPublisher:
    def publish(self, topic: str, key: str, value: dict[str, Any]) -> None:
        del topic, key, value


class RecommendationItem(BaseModel):
    repository_id: int
    score: float


class RecommendationsResponse(BaseModel):
    recommendation_id: str
    model_version: str
    ab_group: str
    items: list[RecommendationItem]


def ab_group_for(user_id: str, challenger_percent: int = 0) -> str:
    bucket = int(hashlib.sha256(user_id.encode("utf-8")).hexdigest(), 16) % 100
    return "challenger" if bucket < challenger_percent else "champion"


def load_recommender() -> RecommenderProtocol:
    try:
        from ml.recommender import Recommender

        return Recommender.load(alias="champion")
    except (ImportError, ModuleNotFoundError, AttributeError):
        return StubRecommender()


def build_app(
    recommender: RecommenderProtocol | None = None,
    publisher: PublisherProtocol | None = None,
    challenger_percent: int | None = None,
) -> FastAPI:
    app = FastAPI(title="GitHub Swipe API", version="0.1.0")
    app.state.recommender = recommender or load_recommender()
    app.state.publisher = publisher or NoopPublisher()
    app.state.challenger_percent = (
        challenger_percent
        if challenger_percent is not None
        else int(os.getenv("CHALLENGER_PERCENT", "0"))
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "model_version": app.state.recommender.model_version}

    @app.get("/recommendations/{user_id}", response_model=RecommendationsResponse)
    def recommendations(user_id: str, k: int = Query(default=10, ge=1, le=100)):
        recommendation_id = str(uuid.uuid4())
        model_version = app.state.recommender.model_version
        ab_group = ab_group_for(user_id, app.state.challenger_percent)
        items = [
            RecommendationItem(repository_id=repository_id, score=score)
            for repository_id, score in app.state.recommender.recommend(user_id, k=k)
        ]
        response = RecommendationsResponse(
            recommendation_id=recommendation_id,
            model_version=model_version,
            ab_group=ab_group,
            items=items,
        )
        app.state.publisher.publish(
            "recommendations.served",
            user_id,
            {
                **response.model_dump(),
                "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            },
        )
        return response

    return app


app = build_app()
