from fastapi.testclient import TestClient

from api.main import ab_group_for, build_app


class FakeRecommender:
    model_version = "test/1"

    def recommend(self, user_id: str, k: int = 10):
        assert user_id == "user-123"
        return [(42, 0.91), (7, 0.4)][:k]


class FakePublisher:
    def __init__(self):
        self.messages = []

    def publish(self, topic, key, value):
        self.messages.append((topic, key, value))


def test_health_and_recommendations_publish_contract_event():
    publisher = FakePublisher()
    client = TestClient(build_app(FakeRecommender(), publisher))

    assert client.get("/health").json() == {"status": "ok", "model_version": "test/1"}
    response = client.get("/recommendations/user-123?k=2")

    assert response.status_code == 200
    payload = response.json()
    assert payload["model_version"] == "test/1"
    assert payload["items"] == [{"repository_id": 42, "score": 0.91}, {"repository_id": 7, "score": 0.4}]
    assert publisher.messages[0][0:2] == ("recommendations.served", "user-123")
    assert publisher.messages[0][2]["recommendation_id"] == payload["recommendation_id"]


def test_ab_assignment_matches_contract():
    assert ab_group_for("user-123", challenger_percent=0) == "champion"
    assert ab_group_for("user-123", challenger_percent=100) == "challenger"
