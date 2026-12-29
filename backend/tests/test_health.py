from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_version_matches_the_application_metadata():
    response = client.get("/version")

    assert response.status_code == 200
    assert response.json() == {"version": app.version}
