import requests

from app.github_auth import get_installation_token, load_github_config

app_client_id, installation_id, private_key_path = load_github_config()

token = get_installation_token(
    app_client_id,
    private_key_path,
    installation_id
)

url = "https://api.github.com/repos/ABHIJEETRANJAN2303/github-pr-security-reviewer"

headers = {
    "Authorization": f"Bearer {token}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28"
}

response = requests.get(url, headers=headers, timeout=15)
response.raise_for_status()

repo = response.json()

print("GitHub authentication successful!")
print("Repository access successful!")
print("Repository:", repo["full_name"])
print("Private:", repo["private"])
print("Default branch:", repo["default_branch"])