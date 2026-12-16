
from sqlalchemy import select

from app.database import SessionLocal
from app.models import (
    Installation,
    Repository,
    WebhookDelivery,
    Scan,
    ScanJob,
)
from app.webhook_service import enqueue_pull_request_scan
from app.job_queue import claim_next_job


delivery_id = "day9-job-queue-test-001"

# Create a synthetic pending job.
created = enqueue_pull_request_scan(
    delivery_id=delivery_id,
    event_type="pull_request",
    installation_id=999999101,
    account_login="test-account",
    account_type="User",
    github_repo_id=999999102,
    repository_name="test-account/test-repository",
    is_private=False,
    pr_number=1,
    commit_sha="b" * 40,
)

print("JOB CREATED:", created)

# Claim the pending job.
claimed_job_id = claim_next_job()
print("CLAIMED JOB ID:", claimed_job_id)

# Verify the persisted statuses.
with SessionLocal() as db:
    delivery = db.scalar(
        select(WebhookDelivery).where(
            WebhookDelivery.delivery_id == delivery_id
        )
    )

    job = db.get(ScanJob, claimed_job_id)
    scan = db.get(Scan, job.scan_id)

    print("JOB STATUS:", job.status)
    print("JOB ATTEMPTS:", job.attempts)
    print("SCAN STATUS:", scan.status)
    print("LOCKED:", job.locked_at is not None)

# Claim again. The same job must not be claimed twice.
second_claim = claim_next_job()
print("SECOND CLAIM:", second_claim)

# Clean up synthetic records.
with SessionLocal.begin() as db:
    delivery = db.scalar(
        select(WebhookDelivery).where(
            WebhookDelivery.delivery_id == delivery_id
        )
    )

    installation = db.scalar(
        select(Installation).where(
            Installation.github_installation_id == 999999101
        )
    )

    repository = db.scalar(
        select(Repository).where(
            Repository.github_repo_id == 999999102
        )
    )

    if delivery:
        job = db.scalar(
            select(ScanJob).where(
                ScanJob.webhook_delivery_id == delivery.id
            )
        )
        if job:
            db.delete(job)

        scan = db.scalar(
            select(Scan).where(
                Scan.repository_id == repository.id,
                Scan.pr_number == 1,
            )
        ) if repository else None

        if scan:
            db.delete(scan)

        db.delete(delivery)

    if repository:
        db.delete(repository)

    if installation:
        db.delete(installation)

print("Synthetic job queue test cleaned up.")
