import os

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")

def authenticate():
    return GITHUB_TOKEN
