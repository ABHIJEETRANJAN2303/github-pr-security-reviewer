import os

SERVICE_API_KEY = os.environ.get("SERVICE_API_KEY")

def call_service():
    return SERVICE_API_KEY
