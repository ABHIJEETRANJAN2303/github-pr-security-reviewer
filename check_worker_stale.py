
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
from app.review_pipeline import StalePullRequestError


unique_id = uuid.uuid4().hex
github_id = 8_000_000_000 + int(unique_id[:8], 16)

installation_db_id = None
repository_db_id = None
delivery_db_id = None
scan_db_id = None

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
            delivery_id=f"stale-test-{unique_id}",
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
            status="processing",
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
        side_effect=StalePullRequestError("PR head changed"),
    ) as mocked_review:
        process_job(job_id)
        mocked_review.assert_called_once()

    with SessionLocal() as db:
        job = db.get(ScanJob, job_id)
        scan = db.get(Scan, scan_db_id)

        print("JOB STATUS:", job.status)
        print("SCAN STATUS:", scan.status)
        print("JOB ATTEMPTS:", job.attempts)
        print("LOCK RELEASED:", job.locked_at is None)

        assert job.status == "cancelled"
        assert scan.status == "stale"
        assert job.attempts == 1
        assert job.locked_at is None

    print("\nSTALE PR TEST PASSED.")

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
