import time
import jwt
import requests
import os
import hashlib
import hmac
from dotenv import load_dotenv

load_dotenv()

def load_private_key() -> str:
    private_key = os.getenv("GITHUB_APP_PRIVATE_KEY")

    if private_key:
        return private_key.replace("\\n", "\n")

    private_key_path = os.getenv("GITHUB_APP_PRIVATE_KEY_PATH")

    if not private_key_path:
        raise ValueError("GitHub App private key is not configured")

    with open(private_key_path, "r") as key_file:
        return key_file.read()

def generate_jwt(app_client_id: str) -> str:

    now = int(time.time())

    payload = {
        "iat": now - 60,
        "exp": now + (10 * 60),
        "iss": app_client_id
    }

    private_key = load_private_key()

    token = jwt.encode(
        payload,
        private_key,
        algorithm="RS256"
    )

    return token


def get_installation_token(
    app_client_id: str,
    private_key_path: str,
    installation_id: int
) -> str:

    jwt_token = generate_jwt(app_client_id)

    url = (
        f"https://api.github.com/app/installations/"
        f"{installation_id}/access_tokens"
    )

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            timeout=15
        )

        response.raise_for_status()

    except requests.RequestException as exc:
        raise RuntimeError(
            "Unable to obtain GitHub installation token"
        ) from exc

    try:
        data = response.json()

    except requests.exceptions.JSONDecodeError as exc:
        raise RuntimeError(
            "GitHub returned an invalid token response"
        ) from exc

    token = data.get("token") if isinstance(data, dict) else None

    if not isinstance(token, str) or not token:
        raise RuntimeError(
            "GitHub response did not contain a valid installation token"
        )

    return token


def load_github_config():

    app_client_id = os.getenv("GITHUB_APP_CLIENT_ID")
    installation_id = os.getenv("GITHUB_APP_INSTALLATION_ID")

    if not app_client_id or not installation_id:
        raise ValueError("Missing GitHub App configuration")

    if not (
        os.getenv("GITHUB_APP_PRIVATE_KEY")
        or os.getenv("GITHUB_APP_PRIVATE_KEY_PATH")
    ):
        raise ValueError("GitHub App private key is not configured")

    return app_client_id, int(installation_id), None

def load_github_app_id() -> int:

    app_id = os.getenv("GITHUB_APP_ID")

    if not app_id:
        raise ValueError("GitHub App ID is missing from .env")

    try:
        return int(app_id)
    except ValueError as exc:
        raise ValueError("GitHub App ID must be an integer") from exc

def load_oauth_config():

    client_id = os.getenv("GITHUB_OAUTH_CLIENT_ID")
    client_secret = os.getenv("GITHUB_OAUTH_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise ValueError("Missing GitHub OAuth configuration in .env")

    return client_id, client_secret


def exchange_oauth_code(
    code: str,
    client_id: str,
    client_secret: str
) -> str:

    url = "https://github.com/login/oauth/access_token"

    headers = {
        "Accept": "application/json"
    }

    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "redirect_uri": os.getenv(
            "GITHUB_OAUTH_REDIRECT_URI",
            "http://localhost:8000/auth/callback"
        )
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            data=data,
            timeout=15
        )

        response.raise_for_status()

    except requests.RequestException as exc:
        raise RuntimeError(
            "Unable to communicate with GitHub OAuth"
        ) from exc

    try:
        result = response.json()

    except requests.exceptions.JSONDecodeError as exc:
        raise RuntimeError(
            "GitHub returned an invalid OAuth response"
        ) from exc

    if (
        not isinstance(result, dict)
        or "error" in result
        or not isinstance(result.get("access_token"), str)
        or not result["access_token"]
    ):
        raise RuntimeError(
            "GitHub OAuth token exchange failed"
        )

    return result["access_token"]


def get_github_user(access_token: str) -> dict:

    url = "https://api.github.com/user"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=15
        )

        response.raise_for_status()

    except requests.RequestException as exc:
        raise RuntimeError(
            "Unable to retrieve GitHub user profile"
        ) from exc

    try:
        user = response.json()

    except requests.exceptions.JSONDecodeError as exc:
        raise RuntimeError(
            "GitHub returned an invalid user profile response"
        ) from exc

    if (
        not isinstance(user, dict)
        or "id" not in user
        or "login" not in user
    ):
        raise RuntimeError(
            "GitHub returned an incomplete user profile"
        )

    return user


def verify_github_signature(payload_body: bytes, signature_header: str | None, webhook_secret:str) -> bool:
    if not signature_header:
        return False

    expected_signature = "sha256=" + hmac.new(
        webhook_secret.encode("utf-8"),
        payload_body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(
        expected_signature,
        signature_header
    )
