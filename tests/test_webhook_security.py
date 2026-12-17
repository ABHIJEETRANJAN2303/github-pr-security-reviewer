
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



def test_installation_created_is_recorded(monkeypatch):
    secret = "test-webhook-secret"
    recorded = {}

    def fake_record_installation(**kwargs):
        recorded.update(kwargs)
        return True

    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", secret)

    monkeypatch.setattr(
        "app.main.record_installation",
        fake_record_installation,
    )

    payload = {
        "action": "created",
        "installation": {
            "id": 12345,
            "account": {
                "login": "test-user",
                "type": "User",
            },
        },
        "repositories": [
            {
                "id": 100,
                "name": "repo",
                "full_name": "test-user/repo",
                "private": False,
            }
        ],
        "sender": {
            "id": 67890,
        },
    }

    body = json.dumps(payload).encode()

    response = client.post(
        "/webhooks/github",
        content=body,
        headers={
            "X-Hub-Signature-256": create_signature(body, secret),
            "X-GitHub-Event": "installation",
            "X-GitHub-Delivery": "installation-test-001",
        },
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Installation recorded"

    assert recorded["installation_id"] == 12345
    assert recorded["installed_by_github_id"] == 67890

    assert recorded["repositories"] == [
        {
            "id": 100,
            "full_name": "test-user/repo",
            "private": False,
        }
    ]



def test_duplicate_installation_delivery_is_ignored(monkeypatch):
    secret = "test-webhook-secret"

    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", secret)
    monkeypatch.setattr(
        "app.main.record_installation",
        lambda **kwargs: False,
    )

    payload = {
        "action": "created",
        "installation": {
            "id": 12345,
            "account": {
                "login": "test-user",
                "type": "User",
            },
        },
        "sender": {
            "id": 67890,
        },
    }

    body = json.dumps(payload).encode()

    response = client.post(
        "/webhooks/github",
        content=body,
        headers={
            "X-Hub-Signature-256": create_signature(body, secret),
            "X-GitHub-Event": "installation",
            "X-GitHub-Delivery": "installation-test-002",
        },
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Duplicate delivery ignored"


def test_invalid_installation_sender_is_rejected(monkeypatch):
    secret = "test-webhook-secret"

    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", secret)

    payload = {
        "action": "created",
        "installation": {
            "id": 12345,
            "account": {
                "login": "test-user",
                "type": "User",
            },
        },
        "sender": {
            "id": 0,
        },
    }

    body = json.dumps(payload).encode()

    response = client.post(
        "/webhooks/github",
        content=body,
        headers={
            "X-Hub-Signature-256": create_signature(body, secret),
            "X-GitHub-Event": "installation",
            "X-GitHub-Delivery": "installation-test-003",
        },
    )

    assert response.status_code == 400

def test_installation_deleted_is_processed(monkeypatch):
    secret = "test-webhook-secret"
    recorded = {}

    def fake_deactivate_installation(**kwargs):
        recorded.update(kwargs)
        return True

    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", secret)

    monkeypatch.setattr(
        "app.main.deactivate_installation",
        fake_deactivate_installation,
    )

    payload = {
        "action": "deleted",
        "installation": {
            "id": 12345,
        },
    }

    body = json.dumps(payload).encode()

    response = client.post(
        "/webhooks/github",
        content=body,
        headers={
            "X-Hub-Signature-256": create_signature(body, secret),
            "X-GitHub-Event": "installation",
            "X-GitHub-Delivery": "installation-delete-001",
        },
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Installation deactivated"
    assert recorded["installation_id"] == 12345
    assert recorded["delivery_id"] == "installation-delete-001"

def test_duplicate_installation_deleted_is_ignored(monkeypatch):
    secret = "test-webhook-secret"

    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", secret)
    monkeypatch.setattr(
        "app.main.deactivate_installation",
        lambda **kwargs: False,
    )

    payload = {
        "action": "deleted",
        "installation": {
            "id": 12345,
        },
    }

    body = json.dumps(payload).encode()

    response = client.post(
        "/webhooks/github",
        content=body,
        headers={
            "X-Hub-Signature-256": create_signature(body, secret),
            "X-GitHub-Event": "installation",
            "X-GitHub-Delivery": "installation-delete-002",
        },
    )

    assert response.status_code == 200
    assert response.json()["message"] == (
        "Duplicate delivery or installation not found"
    )