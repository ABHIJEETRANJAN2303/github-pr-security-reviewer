import os
from app.github_auth import load_github_config
from app.github_auth import load_oauth_config

app_client_id, installation_id, private_key_path = load_github_config()

print("GitHub configuration loaded successfully!")
print("Client ID loaded:", bool(app_client_id))
print("Installation ID loaded:", bool(installation_id))
print("Private key path loaded:", bool(private_key_path))
print("Private key file exists:", os.path.isfile(private_key_path))

import os

oauth_client_id = os.getenv("GITHUB_OAUTH_CLIENT_ID")
oauth_client_secret = os.getenv("GITHUB_OAUTH_CLIENT_SECRET")

print("OAuth Client ID loaded:", bool(oauth_client_id))
print("OAuth Client Secret loaded:", bool(oauth_client_secret))

oauth_client_id, oauth_client_secret = load_oauth_config()

print("OAuth configuration loaded successfully!")
print("Client ID loaded:", bool(oauth_client_id))
print("Client Secret loaded:", bool(oauth_client_secret))

session_secret = os.getenv("SESSION_SECRET_KEY")

print("Session secret loaded:", bool(session_secret))