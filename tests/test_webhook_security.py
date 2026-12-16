
import hashlib
import hmac
import json

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def create_signature(body: bytes, secret: str) -> str:
    digest = hmac.new(
        secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()

    return f"sha256={digest}"


def test_valid_signature_reaches_webhook_processing(monkeypatch):
    secret = "test-webhook-secret"
    body = json.dumps({"action": "ignored"}).encode()

    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", secret)

    response = client.post(
        "/webhooks/github",
        content=body,
        headers={
            "X-Hub-Signature-256": create_signature(body, secret),
            "X-GitHub-Event": "issues",
            "X-GitHub-Delivery": "test-delivery-001",
        },
    )

    assert response.status_code == 200


def test_missing_signature_is_rejected(monkeypatch):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "test-secret")

    response = client.post(
        "/webhooks/github",
        content=b'{"action":"opened"}',
        headers={"X-GitHub-Event": "pull_request"},
    )

    assert response.status_code == 401


def test_invalid_signature_is_rejected(monkeypatch):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "test-secret")

    response = client.post(
        "/webhooks/github",
        content=b'{"action":"opened"}',
        headers={
            "X-Hub-Signature-256": "sha256=invalid",
            "X-GitHub-Event": "pull_request",
        },
    )

    assert response.status_code == 401


def test_missing_webhook_secret_fails_closed(monkeypatch):
    monkeypatch.delenv("GITHUB_WEBHOOK_SECRET", raising=False)

    response = client.post(
        "/webhooks/github",
        content=b'{"action":"opened"}',
        headers={
            "X-Hub-Signature-256": "sha256=invalid",
            "X-GitHub-Event": "pull_request",
        },
    )

    assert response.status_code == 500


def test_invalid_signature_rejected_before_json_parsing(monkeypatch):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "test-secret")

    response = client.post(
        "/webhooks/github",
        content=b"this is not json",
        headers={
            "X-Hub-Signature-256": "sha256=invalid",
            "X-GitHub-Event": "pull_request",
        },
    )

    assert response.status_code == 401
