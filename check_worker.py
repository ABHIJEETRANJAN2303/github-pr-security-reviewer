import uuid

from sqlalchemy import select

from app.database import SessionLocal
from app.models import (
    Installation,
    Repository,
    WebhookDelivery,
    Scan,
    ScanJob,
)
from app.worker import load_job_context


delivery_id = f"worker-test-{uuid.uuid4()}"

try:
    with SessionLocal.begin() as db:
        installation = Installation(
            github_installation_id=999999999,
            account_login="worker-test",
            account_type="User",
        )
        db.add(installation)
        db.flush()

        repository = Repository(
            installation_id=installation.id,
            github_repo_id=999999999,
            full_name="worker-test/example",
            is_private=False,
        )
        db.add(repository)
        db.flush()

        delivery = WebhookDelivery(
            delivery_id=delivery_id,
            event_type="pull_request",
            status="queued",
        )
        db.add(delivery)
        db.flush()

        scan = Scan(
            repository_id=repository.id,
            pr_number=1,
            commit_sha="a" * 40,
            status="pending",
        )
        db.add(scan)
        db.flush()

        job = ScanJob(
            scan_id=scan.id,
            webhook_delivery_id=delivery.id,
            status="pending",
        )
        db.add(job)
        db.flush()

        job_id = job.id
        scan_id = scan.id
        repository_id = repository.id
        installation_db_id = installation.id
        delivery_db_id = delivery.id

    context = load_job_context(job_id)

    print("LOADED CONTEXT:")
    print(context)

    assert context is not None
    assert context["job_id"] == job_id
    assert context["scan_id"] == scan_id
    assert context["repository_name"] == "worker-test/example"
    assert context["commit_sha"] == "a" * 40
    assert context["installation_id"] == 999999999

    print("\nWORKER CONTEXT TEST PASSED.")

finally:
    with SessionLocal.begin() as db:
        db.query(ScanJob).filter(ScanJob.scan_id == scan_id).delete()
        db.query(Scan).filter(Scan.id == scan_id).delete()
        db.query(WebhookDelivery).filter(
            WebhookDelivery.id == delivery_db_id
        ).delete()
        db.query(Repository).filter(Repository.id == repository_id).delete()
        db.query(Installation).filter(
            Installation.id == installation_db_id
        ).delete()

    print("Synthetic database records cleaned up.")
