import os
import json
import hmac
import hashlib
import requests

from dotenv import load_dotenv

load_dotenv()

webhook_secret = os.getenv("GITHUB_WEBHOOK_SECRET")

if not webhook_secret:
    raise ValueError("Webhook secret is missing from .env")


payload = {
    "action": "opened",
    "number": 12,
    "pull_request": {
        "number": 12,
        "title": "Add authentication"
    },
    "repository": {
        "full_name": "developer/example-repo"
    },
    "installation": {
        "id": 123456
    }
}

payload_body = json.dumps(payload).encode("utf-8")

signature = "sha256=" + hmac.new(
    webhook_secret.encode("utf-8"),
    payload_body,
    hashlib.sha256
).hexdigest()


headers = {
    "Content-Type": "application/json",
    "X-Hub-Signature-256": signature,
    "X-GitHub-Event": "pull_request",
    "X-GitHub-Delivery": "test-delivery-002"
}

response = requests.post(
    "http://127.0.0.1:8000/webhooks/github",
    data=payload_body,
    headers=headers,
    timeout=10
)

print("Status code:", response.status_code)
print("Response:", response.json())