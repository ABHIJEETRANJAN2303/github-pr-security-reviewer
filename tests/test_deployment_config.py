import os
from unittest.mock import patch, mock_open

from app.github_auth import load_private_key
from app.github_auth import exchange_oauth_code
from app.main import github_login
from unittest.mock import MagicMock
from urllib.parse import urlparse, parse_qs

def test_private_key_loads_from_environment_variable():
    expected = (
        "-----BEGIN PRIVATE KEY-----\n"
        "TEST\n"
        "-----END PRIVATE KEY-----"
    )

    with patch.dict(os.environ, {
        "GITHUB_APP_PRIVATE_KEY": expected.replace("\n", "\\n"),
    }):
        assert load_private_key() == expected


def test_private_key_loads_from_file():
    expected = "test-private-key"

    with patch.dict(os.environ, {
        "GITHUB_APP_PRIVATE_KEY_PATH": "/tmp/test-private-key.pem",
    }):
        with patch(
            "builtins.open",
            mock_open(read_data=expected)
        ):
            assert load_private_key() == expected

def test_environment_private_key_takes_precedence():
    expected = "environment-private-key"

    with patch.dict(os.environ, {
        "GITHUB_APP_PRIVATE_KEY": expected,
        "GITHUB_APP_PRIVATE_KEY_PATH": "/nonexistent/key.pem",
    }):
        assert load_private_key() == expected


def test_missing_private_key_configuration():
    with patch.dict(os.environ, {}, clear=True):
        try:
            load_private_key()
            assert False, "Expected ValueError"
        except ValueError as exc:
            assert "not configured" in str(exc)



def test_github_login_uses_production_redirect_uri():
    request = MagicMock()
    request.session = {}

    production_url = "https://example.onrender.com/auth/callback"

    with patch.dict(os.environ, {
        "GITHUB_OAUTH_REDIRECT_URI": production_url,
        "GITHUB_OAUTH_CLIENT_ID": "test-client-id",
        "GITHUB_OAUTH_CLIENT_SECRET": "test-secret",
    }):
        response = github_login(request)

    query = parse_qs(urlparse(response.headers["location"]).query)

    assert query["redirect_uri"] == [production_url]


def test_exchange_oauth_code_uses_production_redirect_uri():
    production_url = "https://example.onrender.com/auth/callback"
    mock_response = MagicMock()
    mock_response.json.return_value = {"access_token": "test-token"}

    with (
        patch.dict(os.environ, {
            "GITHUB_OAUTH_REDIRECT_URI": production_url,
        }),
        patch("app.github_auth.requests.post", return_value=mock_response) as mock_post,
    ):
        exchange_oauth_code("test-code", "client-id", "client-secret")

    assert mock_post.call_args.kwargs["data"]["redirect_uri"] == production_url