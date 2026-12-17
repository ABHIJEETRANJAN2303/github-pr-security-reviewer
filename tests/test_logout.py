
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_logout_clears_session():
    client.cookies.set("session", "test-session")

    response = client.post("/auth/logout")

    assert response.status_code == 200
    assert response.json()["message"] == "Logged out successfully!"

    me_response = client.get("/auth/me")
    assert me_response.status_code == 401


def test_logged_out_page_is_available():
    response = client.get("/logged-out")

    assert response.status_code == 200
    assert "You've signed out" in response.text
    assert response.headers["cache-control"] == "no-store"
