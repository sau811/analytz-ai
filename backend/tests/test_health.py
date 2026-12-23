"""Basic tests for the Analytz AI API."""

from fastapi.testclient import TestClient

from backend.app.main import app


def test_health_endpoint() -> None:
    """Verify that our backend responds correctly."""

    # Create an HTTP client for testing.
    client = TestClient(app)

    # Make a request to the health endpoint.
    response = client.get("/health")

    # Check that the request succeeded.
    assert response.status_code == 200

    # Verify the JSON response.
    assert response.json() == {
        "status": "ok",
        "service": "analytz-ai",
    }
