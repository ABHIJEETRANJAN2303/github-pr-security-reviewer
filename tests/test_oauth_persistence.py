
from contextlib import contextmanager
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app import main
from app.models import User
from contextlib import asynccontextmanager

class FakeScalarResult:
    def __init__(self, results):
        self.results = results

    def all(self):
        return self.results
class FakeDB:
    def __init__(self, existing_user=None, installations=None):
        self.existing_user = existing_user
        self.installations = installations or []
        self.added_users = []

    def scalar(self, query):
        return self.existing_user

    def scalars(self, query):
        return FakeScalarResult(self.installations)

    def add(self, user):
        self.added_users.append(user)

    def flush(self):
        for user in self.added_users:
            if user.id is None:
                user.id = 1



def setup_oauth(monkeypatch, fake_db):
    @contextmanager
    def fake_begin():
        yield fake_db

    @asynccontextmanager
    async def no_lifespan(app):
        yield

    monkeypatch.setattr(
        main.app.router,
        "lifespan_context",
        no_lifespan,
    )

    class FakeSessionLocal:
        begin = staticmethod(fake_begin)

    monkeypatch.setattr(main, "SessionLocal", FakeSessionLocal)
    monkeypatch.setattr(
        main, "load_oauth_config",
        lambda: ("fake-client-id", "fake-client-secret")
    )
    monkeypatch.setattr(
        main, "exchange_oauth_code",
        lambda code, client_id, client_secret: "fake-access-token"
    )
    monkeypatch.setattr(
        main, "get_github_user",
        lambda token: {
            "id": 12345,
            "login": "test-user",
            "name": "Test User",
            "avatar_url": "https://example.com/avatar.png",
            "email": "test@example.com",
        }
    )


def authenticate(client):
    login_response = client.get("/auth/login", follow_redirects=False)

    state = parse_qs(
        urlparse(login_response.headers["location"]).query
    )["state"][0]

    return client.get(
        "/auth/callback",
        params={"code": "fake-code", "state": state},
    )


def test_first_login_creates_user(monkeypatch):
    fake_db = FakeDB()
    setup_oauth(monkeypatch, fake_db)

    with TestClient(main.app) as client:
        response = authenticate(client)

    assert response.status_code == 200
    assert len(fake_db.added_users) == 1

    created_user = fake_db.added_users[0]

    assert isinstance(created_user, User)
    assert created_user.github_id == 12345
    assert created_user.github_login == "test-user"
    assert created_user.email == "test@example.com"


def test_returning_user_updates_profile(monkeypatch):
    existing_user = User(
        github_id=12345,
        github_login="old-login",
        name="Old Name",
        avatar_url=None,
        email=None,
    )

    fake_db = FakeDB(existing_user=existing_user)
    setup_oauth(monkeypatch, fake_db)

    with TestClient(main.app) as client:
        response = authenticate(client)

    assert response.status_code == 200
    assert fake_db.added_users == []

    assert existing_user.github_login == "test-user"
    assert existing_user.name == "Test User"
    assert existing_user.avatar_url == "https://example.com/avatar.png"
    assert existing_user.email == "test@example.com"



def test_login_links_existing_installation(monkeypatch):
    from app.models import Installation

    installation = Installation(
        id=10,
        github_installation_id=12345,
        installed_by_github_id=12345,
        user_id=None,
        account_login="test-user",
        account_type="User",
    )

    fake_db = FakeDB(installations=[installation])
    setup_oauth(monkeypatch, fake_db)

    with TestClient(main.app) as client:
        response = authenticate(client)

    assert response.status_code == 200
    assert len(fake_db.added_users) == 1
    assert installation.user_id == 1
