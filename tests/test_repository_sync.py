
from contextlib import contextmanager

from sqlalchemy.exc import IntegrityError

from app import webhook_service
from app.models import Installation, Repository, WebhookDelivery, User


class FakeDB:
    def __init__(self, query_results=None, fail_on_flush=False):
        self.query_results = list(query_results or [])
        self.added_objects = []
        self.fail_on_flush = fail_on_flush
        self.executed_statements = []
    def execute(self, statement):
        self.executed_statements.append(statement)
    def scalar(self, query):
        if self.query_results:
            return self.query_results.pop(0)
        return None

    def add(self, obj):
        self.added_objects.append(obj)

        # Simulate database-generated primary keys.
        if isinstance(obj, Installation) and obj.id is None:
            obj.id = 99

    def flush(self):
        if self.fail_on_flush:
            raise IntegrityError(
                "duplicate delivery",
                {},
                Exception("duplicate"),
            )


def setup_fake_db(monkeypatch, fake_db):
    @contextmanager
    def fake_begin():
        yield fake_db

    class FakeSessionLocal:
        begin = staticmethod(fake_begin)

    monkeypatch.setattr(
        webhook_service,
        "SessionLocal",
        FakeSessionLocal,
    )



def test_add_new_repository(monkeypatch):
    # record_installation() queries in this order:
    # 1. User
    # 2. Installation
    # 3. Existing repository

    fake_db = FakeDB(query_results=[None, None, None])
    setup_fake_db(monkeypatch, fake_db)

    result = webhook_service.record_installation(
        delivery_id="installation-repository-001",
        event_type="installation",
        installation_id=67890,
        account_login="test-user",
        account_type="User",
        installed_by_github_id=12345,
        repositories=[
            {
                "id": 100,
                "full_name": "test-user/repo",
                "private": False,
            }
        ],
    )

    assert result is True

    installation = next(
        obj for obj in fake_db.added_objects
        if isinstance(obj, Installation)
    )

    repository = next(
        obj for obj in fake_db.added_objects
        if isinstance(obj, Repository)
    )

    assert installation.github_installation_id == 67890
    assert repository.installation_id == installation.id
    assert repository.github_repo_id == 100
    assert repository.full_name == "test-user/repo"
    assert repository.is_private is False
    assert repository.is_active is True



def test_reactivate_existing_repository(monkeypatch):
    installation = Installation(
        id=1,
        github_installation_id=12345,
        account_login="test-user",
        account_type="User",
    )

    existing_repo = Repository(
        id=10,
        installation_id=1,
        github_repo_id=100,
        full_name="test-user/old-name",
        is_private=True,
        is_active=False,
    )

    fake_db = FakeDB(query_results=[installation, existing_repo])
    setup_fake_db(monkeypatch, fake_db)

    result = webhook_service.sync_installation_repositories(
        delivery_id="delivery-add-002",
        installation_id=12345,
        added_repositories=[
            {
                "id": 100,
                "full_name": "test-user/repo",
                "private": False,
            }
        ],
        removed_repositories=[],
        account_login="test-user",
        account_type="User",
        sender_id=12345,
        sender_login="test-user",
    )

    assert result is True
    assert existing_repo.is_active is True
    assert existing_repo.full_name == "test-user/repo"
    assert existing_repo.is_private is False


def test_remove_repository_without_deleting_it(monkeypatch):
    installation = Installation(
        id=1,
        github_installation_id=12345,
        account_login="test-user",
        account_type="User",
    )

    existing_repo = Repository(
        id=10,
        installation_id=1,
        github_repo_id=100,
        full_name="test-user/repo",
        is_private=False,
        is_active=True,
    )

    fake_db = FakeDB(query_results=[installation, existing_repo])
    setup_fake_db(monkeypatch, fake_db)

    result = webhook_service.sync_installation_repositories(
        delivery_id="delivery-remove-001",
        installation_id=12345,
        added_repositories=[],
        removed_repositories=[
            {
                "id": 100,
                "full_name": "test-user/repo",
                "private": False,
            }
        ],
        account_login="test-user",
        account_type="User",
        sender_id=12345,
        sender_login="test-user",
    )

    assert result is True
    assert existing_repo.is_active is False
    assert existing_repo.id == 10


def test_bootstrap_missing_personal_installation(monkeypatch):
    user = User(
        id=1,
        github_id=12345,
        github_login="test-user",
        name="Test User",
    )

    fake_db = FakeDB(query_results=[None, user, None])
    setup_fake_db(monkeypatch, fake_db)

    result = webhook_service.sync_installation_repositories(
        delivery_id="delivery-bootstrap-001",
        installation_id=99999,
        added_repositories=[
            {
                "id": 200,
                "full_name": "test-user/new-repo",
                "private": False,
            }
        ],
        removed_repositories=[],
        account_login="test-user",
        account_type="User",
        sender_id=12345,
        sender_login="test-user",
    )

    assert result is True

    installation = next(
        obj for obj in fake_db.added_objects
        if isinstance(obj, Installation)
    )

    repository = next(
        obj for obj in fake_db.added_objects
        if isinstance(obj, Repository)
    )

    assert installation.github_installation_id == 99999
    assert installation.installed_by_github_id == 12345
    assert installation.user_id == user.id

    assert repository.installation_id == installation.id
    assert repository.github_repo_id == 200
    assert repository.full_name == "test-user/new-repo"


def test_bootstrap_organization_without_assigning_sender_as_owner(monkeypatch):
    fake_db = FakeDB(query_results=[None])
    setup_fake_db(monkeypatch, fake_db)

    result = webhook_service.sync_installation_repositories(
        delivery_id="delivery-org-001",
        installation_id=88888,
        added_repositories=[],
        removed_repositories=[],
        account_login="test-org",
        account_type="Organization",
        sender_id=12345,
        sender_login="org-admin",
    )

    assert result is True

    installation = next(
        obj for obj in fake_db.added_objects
        if isinstance(obj, Installation)
    )

    assert installation.account_login == "test-org"
    assert installation.account_type == "Organization"
    assert installation.installed_by_github_id is None
    assert installation.user_id is None


def test_duplicate_delivery_is_rejected(monkeypatch):
    installation = Installation(
        id=1,
        github_installation_id=12345,
        account_login="test-user",
        account_type="User",
    )

    fake_db = FakeDB(
        query_results=[installation],
        fail_on_flush=True,
    )
    setup_fake_db(monkeypatch, fake_db)

    result = webhook_service.sync_installation_repositories(
        delivery_id="delivery-duplicate-001",
        installation_id=12345,
        added_repositories=[],
        removed_repositories=[],
        account_login="test-user",
        account_type="User",
        sender_id=12345,
        sender_login="test-user",
    )

    assert result is False


def test_installation_links_existing_user(monkeypatch):
    user = User(
        id=1,
        github_id=12345,
        github_login="test-user",
        name="Test User",
    )

    fake_db = FakeDB(query_results=[user, None])
    setup_fake_db(monkeypatch, fake_db)

    result = webhook_service.record_installation(
        delivery_id="installation-user-link-001",
        event_type="installation",
        installation_id=67890,
        account_login="test-user",
        account_type="User",
        installed_by_github_id=12345,
        repositories=[],
    )

    assert result is True

    installation = next(
        obj for obj in fake_db.added_objects
        if isinstance(obj, Installation)
    )

    assert installation.github_installation_id == 67890
    assert installation.installed_by_github_id == 12345
    assert installation.user_id == user.id
def test_existing_installation_owner_is_not_overwritten(monkeypatch):
    existing_installation = Installation(
        id=1,
        github_installation_id=67890,
        account_login="test-user",
        account_type="User",
        installed_by_github_id=11111,
        user_id=10,
    )

    different_user = User(
        id=20,
        github_id=22222,
        github_login="another-user",
        name="Another User",
    )

    fake_db = FakeDB(
        query_results=[different_user, existing_installation]
    )
    setup_fake_db(monkeypatch, fake_db)

    result = webhook_service.record_installation(
        delivery_id="installation-owner-protection-001",
        event_type="installation",
        installation_id=67890,
        account_login="test-user",
        account_type="User",
        installed_by_github_id=22222,
        repositories=[],
    )

    assert result is True
    assert existing_installation.user_id == 10


def test_deactivate_installation(monkeypatch):
    installation = Installation(
        id=1,
        github_installation_id=67890,
        account_login="test-user",
        account_type="User",
        user_id=10,
    )

    fake_db = FakeDB(query_results=[installation])
    setup_fake_db(monkeypatch, fake_db)

    result = webhook_service.deactivate_installation(
        delivery_id="installation-delete-001",
        installation_id=67890,
    )

    assert result is True

    delivery = next(
        obj for obj in fake_db.added_objects
        if isinstance(obj, WebhookDelivery)
    )

    assert delivery.event_type == "installation"
    assert delivery.status == "processed"

    assert len(fake_db.executed_statements) == 1

    statement = fake_db.executed_statements[0]
    compiled = statement.compile()

    assert "repositories" in str(statement)
    assert "installation_id" in str(statement)
    assert 1 in compiled.params.values()