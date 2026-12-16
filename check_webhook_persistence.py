
from sqlalchemy import select, func

from app.database import SessionLocal
from app.models import (
    WebhookDelivery,
    Scan,
    ScanJob,
)
from app.webhook_service import enqueue_pull_request_scan


delivery_id = "day9-persistence-test-001"

result = enqueue_pull_request_scan(
    delivery_id=delivery_id,
    event_type="pull_request",
    installation_id=999999001,
    account_login="test-account",
    account_type="User",
    github_repo_id=999999002,
    repository_name="test-account/test-repository",
    is_private=False,
    pr_number=1,
    commit_sha="a" * 40,
)

print("FIRST INSERT:", result)

duplicate_result = enqueue_pull_request_scan(
    delivery_id=delivery_id,
    event_type="pull_request",
    installation_id=999999001,
    account_login="test-account",
    account_type="User",
    github_repo_id=999999002,
    repository_name="test-account/test-repository",
    is_private=False,
    pr_number=1,
    commit_sha="a" * 40,
)

print("DUPLICATE INSERT:", duplicate_result)

with SessionLocal() as db:
    delivery_count = db.scalar(
        select(func.count()).select_from(WebhookDelivery).where(
            WebhookDelivery.delivery_id == delivery_id
        )
    )

    delivery = db.scalar(
        select(WebhookDelivery).where(
            WebhookDelivery.delivery_id == delivery_id
        )
    )

    job = db.scalar(
        select(ScanJob).where(
            ScanJob.webhook_delivery_id == delivery.id
        )
    )

    scan = db.get(Scan, job.scan_id)

    print("DELIVERY COUNT:", delivery_count)
    print("DELIVERY STATUS:", delivery.status)
    print("JOB STATUS:", job.status)
    print("SCAN STATUS:", scan.status)
    print("COMMIT SHA:", scan.commit_sha)
