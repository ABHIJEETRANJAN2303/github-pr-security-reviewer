
import uuid
from unittest.mock import patch

from app.database import SessionLocal
from app.models import (
    Installation,
    Repository,
    WebhookDelivery,
    Scan,
    ScanJob,
)
from app.worker import process_job


installation_db_id = None
repository_db_id = None
delivery_db_id = None
scan_db_id = None

unique_id = uuid.uuid4().hex
github_id = 8_000_000_000 + int(unique_id[:8], 16)

fake_result = {
    "review_result": {
        "commit_sha": "a" * 40,
        "scan_status": "partial",
        "findings": [
            {
                "title": "SQL Injection",
                "severity": "HIGH",
                "file": "app.py",
                "line": 12,
                "description": "Unsafe SQL query construction.",
                "recommendation": "Use parameterized queries.",
                "confidence": "HIGH",
                "sources": ["SEMGREP", "GEMINI"],
            }
        ],
    },
    "comment_id": 123,
    "comment_url": "https://example.com/comment/123",
    "comment_action": "created",
}

try:
    with SessionLocal.begin() as db:
        installation = Installation(
            github_installation_id=github_id,
            account_login="worker-test",
            account_type="User",
        )
        db.add(installation)
        db.flush()
        installation_db_id = installation.id

        repository = Repository(
            installation_id=installation.id,
            github_repo_id=github_id,
            full_name=f"worker-test/{unique_id[:8]}",
            is_private=False,
        )
        db.add(repository)
        db.flush()
        repository_db_id = repository.id

        delivery = WebhookDelivery(
            delivery_id=f"worker-test-{unique_id}",
            event_type="pull_request",
            status="queued",
        )
        db.add(delivery)
        db.flush()
        delivery_db_id = delivery.id

        scan = Scan(
            repository_id=repository.id,
            pr_number=1,
            commit_sha="a" * 40,
            status="pending",
        )
        db.add(scan)
        db.flush()
        scan_db_id = scan.id

        job = ScanJob(
            scan_id=scan.id,
            webhook_delivery_id=delivery.id,
            status="processing",
            attempts=1,
        )
        db.add(job)
        db.flush()
        job_id = job.id

    with patch(
        "app.worker.review_and_publish_comment",
        return_value=fake_result,
    ) as mocked_review:
        process_job(job_id)

        mocked_review.assert_called_once()

    with SessionLocal() as db:
        job = db.get(ScanJob, job_id)
        scan = db.get(Scan, scan_db_id)

        print("JOB STATUS:", job.status)
        print("SCAN STATUS:", scan.status)
        print("FINDINGS SAVED:", len(scan.findings))
        print("FINDING SOURCE:", scan.findings[0].source)
        print("FINDING TITLE:", scan.findings[0].title)
        print("FINDING FILE:", scan.findings[0].file_path)
        print("FINDING LINE:", scan.findings[0].line_number)
        print("RECOMMENDATION SAVED:", "Recommendation:" in scan.findings[0].description)

        assert job.status == "completed"
        assert scan.status == "partial"
        assert len(scan.findings) == 1
        assert scan.findings[0].source == "GEMINI,SEMGREP"
        assert scan.findings[0].line_number == 12
        assert "Recommendation:" in scan.findings[0].description

    print("\nWORKER SUCCESS TEST PASSED.")

finally:
    if scan_db_id is not None:
        with SessionLocal.begin() as db:
            db.query(ScanJob).filter(
                ScanJob.scan_id == scan_db_id
            ).delete()
            db.query(Scan).filter(
                Scan.id == scan_db_id
            ).delete()

    if delivery_db_id is not None:
        with SessionLocal.begin() as db:
            db.query(WebhookDelivery).filter(
                WebhookDelivery.id == delivery_db_id
            ).delete()

    if repository_db_id is not None:
        with SessionLocal.begin() as db:
            db.query(Repository).filter(
                Repository.id == repository_db_id
            ).delete()

    if installation_db_id is not None:
        with SessionLocal.begin() as db:
            db.query(Installation).filter(
                Installation.id == installation_db_id
            ).delete()

    print("Synthetic database records cleaned up.")
