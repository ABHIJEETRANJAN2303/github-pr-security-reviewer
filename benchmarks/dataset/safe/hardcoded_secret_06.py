import os

SECRET_TOKEN = os.environ.get("SECRET_TOKEN")

def get_token():
    return SECRET_TOKEN
