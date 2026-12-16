
from contextlib import asynccontextmanager

from fastapi.testclient import TestClient

from app import main
from app.database import get_db
from types import SimpleNamespace
from app.models import User


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeDB:
    def __init__(self):
        self.scalar_values = [3, 12]
        self.scalar_queries = []
        self.execute_queries = []

    def scalar(self, query):
        self.scalar_queries.append(query)
        return self.scalar_values.pop(0)

    def execute(self, query):
        self.execute_queries.append(query)
        return FakeResult([
            ("CRITICAL", 2),
            ("HIGH", 8),
            ("MEDIUM", 10),
            ("LOW", 5),
        ])


def setup_dashboard(monkeypatch, fake_db):
    @asynccontextmanager
    async def no_lifespan(app):
        yield

    monkeypatch.setattr(
        main.app.router,
        "lifespan_context",
        no_lifespan,
    )

    main.app.dependency_overrides[get_db] = lambda: fake_db

    main.app.dependency_overrides[
        main.get_authenticated_user
    ] = lambda: User(
        id=42,
        github_id=12345,
        github_login="test-user",
    )

    monkeypatch.setattr(
        main,
        "lifespan",
        no_lifespan,
    )


def teardown_dashboard():
    main.app.dependency_overrides.clear()


def test_dashboard_requires_authentication(monkeypatch):
    fake_db = FakeDB()
    setup_dashboard(monkeypatch, fake_db)

    # Remove the authenticated-user override for this test.
    main.app.dependency_overrides.pop(
        main.get_authenticated_user
    )

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/dashboard")

        assert response.status_code == 401
    finally:
        teardown_dashboard()


def test_dashboard_returns_statistics(monkeypatch):
    fake_db = FakeDB()
    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/dashboard")

        assert response.status_code == 200

        data = response.json()

        assert data["repositories"] == 3
        assert data["scans"] == 12

        assert data["findings"]["total"] == 25
        assert data["findings"]["by_severity"] == {
            "CRITICAL": 2,
            "HIGH": 8,
            "MEDIUM": 10,
            "LOW": 5,
        }

    finally:
        teardown_dashboard()


def test_dashboard_queries_are_scoped_to_authenticated_user(
    monkeypatch,
):
    fake_db = FakeDB()
    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/dashboard")

        assert response.status_code == 200

        queries = (
            fake_db.scalar_queries
            + fake_db.execute_queries
        )

        assert len(queries) == 3

        for query in queries:
            sql = str(
                query.compile(
                    compile_kwargs={"literal_binds": True}
                )
            )

            assert "installations.user_id = 42" in sql

    finally:
        teardown_dashboard()

class FakeRepositoryDB(FakeDB):
    def __init__(self, rows):
        super().__init__()
        self.rows = rows

    def execute(self, query):
        self.execute_queries.append(query)
        return FakeResult(self.rows)


def test_repositories_returns_repository_details(monkeypatch):
    repository = SimpleNamespace(
        id=1,
        full_name="test-user/security-demo",
        is_private=True,
        gemini_private_consent=False,
    )

    fake_db = FakeRepositoryDB([
        (repository, 5, "completed", None, None),
    ])

    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/repositories")

        assert response.status_code == 200

        data = response.json()

        assert len(data["repositories"]) == 1

        repo = data["repositories"][0]

        assert repo["id"] == 1
        assert repo["full_name"] == "test-user/security-demo"
        assert repo["is_private"] is True
        assert repo["gemini_private_consent"] is False
        assert repo["scan_count"] == 5

        assert repo["latest_scan"] == {
            "status": "completed",
            "started_at": None,
            "completed_at": None,
        }

    finally:
        teardown_dashboard()


def test_repositories_includes_repository_without_scans(monkeypatch):
    repository = SimpleNamespace(
        id=2,
        full_name="test-user/new-repo",
        is_private=False,
        gemini_private_consent=False,
    )

    fake_db = FakeRepositoryDB([
        (repository, 0, None, None, None),
    ])

    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/repositories")

        assert response.status_code == 200

        repo = response.json()["repositories"][0]

        assert repo["scan_count"] == 0
        assert repo["latest_scan"] is None

    finally:
        teardown_dashboard()


def test_repositories_query_is_scoped_to_authenticated_user(
    monkeypatch,
):
    fake_db = FakeRepositoryDB([])
    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/repositories")

        assert response.status_code == 200
        assert len(fake_db.execute_queries) == 1

        sql = str(
            fake_db.execute_queries[0].compile(
                compile_kwargs={"literal_binds": True}
            )
        )

        assert "installations.user_id = 42" in sql
        assert "repositories.is_active IS true" in sql

    finally:
        teardown_dashboard()


def test_repositories_requires_authentication(monkeypatch):
    fake_db = FakeRepositoryDB([])
    setup_dashboard(monkeypatch, fake_db)

    main.app.dependency_overrides.pop(
        main.get_authenticated_user
    )

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/repositories")

        assert response.status_code == 401

    finally:
        teardown_dashboard()

def test_repository_scans_returns_scan_history(monkeypatch):
    from datetime import datetime, timezone
    from types import SimpleNamespace

    scan = SimpleNamespace(
        id=10,
        pr_number=15,
        commit_sha="abc123",
        status="completed",
        started_at=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
        completed_at=datetime(2026, 12, 15, 10, 5, tzinfo=timezone.utc),
    )

    fake_db = FakeRepositoryDB([
        (scan, 4),
        (SimpleNamespace(
            id=9,
            pr_number=14,
            commit_sha="def456",
            status="failed",
            started_at=None,
            completed_at=None,
        ), 0),
    ])

    fake_db.scalar_values = [1]
    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/repositories/1/scans")

        assert response.status_code == 200

        scans = response.json()["scans"]

        assert len(scans) == 2
        assert scans[0]["id"] == 10
        assert scans[0]["pr_number"] == 15
        assert scans[0]["finding_count"] == 4
        assert scans[0]["status"] == "completed"

        assert scans[1]["id"] == 9
        assert scans[1]["finding_count"] == 0
        assert scans[1]["started_at"] is None

    finally:
        teardown_dashboard()


def test_repository_scans_returns_empty_list(monkeypatch):
    fake_db = FakeRepositoryDB([])
    fake_db.scalar_values = [1]

    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/repositories/1/scans")

        assert response.status_code == 200
        assert response.json() == {"scans": []}

    finally:
        teardown_dashboard()


def test_repository_scans_rejects_unowned_repository(monkeypatch):
    fake_db = FakeRepositoryDB([])
    fake_db.scalar_values = [None]

    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/repositories/999/scans")

        assert response.status_code == 404
        assert response.json()["detail"] == "Repository not found"

        # The scan query must not run after ownership fails.
        assert len(fake_db.execute_queries) == 0

    finally:
        teardown_dashboard()


def test_repository_scans_requires_authentication(monkeypatch):
    fake_db = FakeRepositoryDB([])
    setup_dashboard(monkeypatch, fake_db)

    main.app.dependency_overrides.pop(
        main.get_authenticated_user
    )

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/repositories/1/scans")

        assert response.status_code == 401

    finally:
        teardown_dashboard()


def test_repository_scans_ownership_query_is_user_scoped(
    monkeypatch,
):
    fake_db = FakeRepositoryDB([])
    fake_db.scalar_values = [1]

    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/repositories/1/scans")

        assert response.status_code == 200

        ownership_sql = str(
            fake_db.scalar_queries[0].compile(
                compile_kwargs={"literal_binds": True}
            )
        )

        assert "installations.user_id = 42" in ownership_sql
        assert "repositories.id = 1" in ownership_sql

    finally:
        teardown_dashboard()

class FakeFindingDB(FakeDB):
    def __init__(self, findings, owned_scan_id=1):
        super().__init__()
        self.scalar_values = [owned_scan_id]
        self.findings = findings
        self.scalars_queries = []

    def scalars(self, query):
        self.scalars_queries.append(query)
        return FakeResult(self.findings)


def test_scan_findings_returns_finding_details(monkeypatch):
    finding = SimpleNamespace(
        id=1,
        severity="HIGH",
        title="SQL Injection",
        description="Unsafe SQL query construction.",
        source="semgrep",
        file_path="app/database.py",
        line_number=42,
        rule_id="python.sql-injection",
    )

    fake_db = FakeFindingDB([finding])
    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/scans/1/findings")

        assert response.status_code == 200

        findings = response.json()["findings"]

        assert len(findings) == 1
        assert findings[0] == {
            "id": 1,
            "severity": "HIGH",
            "title": "SQL Injection",
            "description": "Unsafe SQL query construction.",
            "source": "semgrep",
            "file_path": "app/database.py",
            "line_number": 42,
            "rule_id": "python.sql-injection",
        }

    finally:
        teardown_dashboard()


def test_scan_findings_returns_empty_list(monkeypatch):
    fake_db = FakeFindingDB([])
    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/scans/1/findings")

        assert response.status_code == 200
        assert response.json() == {"findings": []}

    finally:
        teardown_dashboard()


def test_scan_findings_rejects_unowned_scan(monkeypatch):
    fake_db = FakeFindingDB([], owned_scan_id=None)
    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/scans/999/findings")

        assert response.status_code == 404
        assert response.json()["detail"] == "Scan not found"

        # Findings must not be queried after ownership fails.
        assert len(fake_db.scalars_queries) == 0

    finally:
        teardown_dashboard()


def test_scan_findings_requires_authentication(monkeypatch):
    fake_db = FakeFindingDB([])
    setup_dashboard(monkeypatch, fake_db)

    main.app.dependency_overrides.pop(
        main.get_authenticated_user
    )

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/scans/1/findings")

        assert response.status_code == 401

    finally:
        teardown_dashboard()


def test_scan_findings_ownership_query_is_user_scoped(
    monkeypatch,
):
    fake_db = FakeFindingDB([])
    setup_dashboard(monkeypatch, fake_db)

    try:
        with TestClient(main.app) as client:
            response = client.get("/api/scans/1/findings")

        assert response.status_code == 200

        ownership_sql = str(
            fake_db.scalar_queries[0].compile(
                compile_kwargs={"literal_binds": True}
            )
        )

        assert "installations.user_id = 42" in ownership_sql
        assert "scans.id = 1" in ownership_sql

    finally:
        teardown_dashboard()
