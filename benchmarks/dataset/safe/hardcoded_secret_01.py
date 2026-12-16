import os

API_KEY = os.environ.get("API_KEY")

def get_client():
    return API_KEY
