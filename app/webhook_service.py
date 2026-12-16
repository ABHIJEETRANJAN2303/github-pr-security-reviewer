
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import (
    Installation,
    Repository,
    WebhookDelivery,
    Scan,
    ScanJob,
)


def enqueue_pull_request_scan(
    delivery_id: str,
    event_type: str,
    installation_id: int,
    account_login: str,
    account_type: str,
    github_repo_id: int,
    repository_name: str,
    is_private: bool,
    pr_number: int,
    commit_sha: str,
) -> bool:
    try:
        with SessionLocal.begin() as db:
            delivery = WebhookDelivery(
                delivery_id=delivery_id,
                event_type=event_type,
                status="received",
            )
            db.add(delivery)
            db.flush()

            installation = db.scalar(
                select(Installation).where(
                    Installation.github_installation_id
                    == installation_id
                )
            )

            if installation is None:
                installation = Installation(
                    github_installation_id=installation_id,
                    account_login=account_login,
                    account_type=account_type,
                )
                db.add(installation)
                db.flush()
            else:
                installation.account_login = account_login
                installation.account_type = account_type

            repository = db.scalar(
                select(Repository).where(
                    Repository.installation_id == installation.id,
                    Repository.github_repo_id == github_repo_id,
                )
            )

            if repository is None:
                repository = Repository(
                    installation_id=installation.id,
                    github_repo_id=github_repo_id,
                    full_name=repository_name,
                    is_private=is_private,
                )
                db.add(repository)
                db.flush()
            else:
                repository.full_name = repository_name
                repository.is_private = is_private
                repository.is_active = True

            scan = Scan(
                repository_id=repository.id,
                pr_number=pr_number,
                commit_sha=commit_sha,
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

            delivery.status = "queued"

        return True

    except IntegrityError:
        return False
