from fastapi.testclient import TestClient

from app.main import app


def test_health_is_public_and_does_not_require_model_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["provider_configured"] is False


def test_document_endpoints_require_configured_service_key(monkeypatch):
    monkeypatch.setenv("APP_API_KEY", "test-only-secret")
    client = TestClient(app)

    response = client.get("/documents")

    assert response.status_code == 401


def test_document_endpoints_fail_closed_when_service_key_is_missing(monkeypatch):
    monkeypatch.delenv("APP_API_KEY", raising=False)
    client = TestClient(app)

    response = client.get("/documents")

    assert response.status_code == 503
    assert response.json()["detail"] == "Application API key is not configured"


def test_upload_rejects_unsupported_file_types(monkeypatch):
    monkeypatch.setenv("APP_API_KEY", "test-only-secret")
    client = TestClient(app)

    response = client.post(
        "/documents",
        headers={"X-App-Key": "test-only-secret"},
        files={"file": ("malware.exe", b"not an allowed document")},
    )

    assert response.status_code == 415

