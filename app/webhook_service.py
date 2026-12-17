
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import (
    Installation,
    Repository,
    WebhookDelivery,
    Scan,
    ScanJob,
    User,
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


def record_installation(
    delivery_id: str,
    event_type: str,
    installation_id: int,
    account_login: str,
    account_type: str,
    installed_by_github_id: int,
    repositories: list[dict],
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

            user = db.scalar(
                select(User).where(
                    User.github_id == installed_by_github_id
                )
            )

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
                    installed_by_github_id=installed_by_github_id,
                    user_id=user.id if user else None,
                )
                db.add(installation)
                db.flush()
            else:
                installation.account_login = account_login
                installation.account_type = account_type
                installation.installed_by_github_id = installed_by_github_id

                if user is not None and installation.user_id is None:
                    installation.user_id = user.id

            for repo_data in repositories:
                repo = db.scalar(
                    select(Repository).where(
                        Repository.installation_id == installation.id,
                        Repository.github_repo_id == repo_data["id"],
                    )
                )

                if repo is None:
                    repo = Repository(
                        installation_id=installation.id,
                        github_repo_id=repo_data["id"],
                        full_name=repo_data["full_name"],
                        is_private=repo_data["private"],
                        is_active=True,
                    )
                    db.add(repo)
                else:
                    repo.full_name = repo_data["full_name"]
                    repo.is_private = repo_data["private"]
                    repo.is_active = True

            delivery.status = "processed"

        return True

    except IntegrityError:
        return False




def sync_installation_repositories(
    delivery_id: str,
    installation_id: int,
    added_repositories: list[dict],
    removed_repositories: list[dict],
    account_login: str,
    account_type: str,
    sender_id: int,
    sender_login: str,
) -> bool:
    try:
        with SessionLocal.begin() as db:
            installation = db.scalar(
                select(Installation).where(
                    Installation.github_installation_id
                    == installation_id
                )
            )

            # Bootstrap an installation when its created event was missed.
            if installation is None:
                is_personal_owner = (
                    account_type == "User"
                    and sender_login.casefold() == account_login.casefold()
                )

                installed_by_github_id = (
                    sender_id if is_personal_owner else None
                )

                user = None
                if installed_by_github_id is not None:
                    user = db.scalar(
                        select(User).where(
                            User.github_id == installed_by_github_id
                        )
                    )

                installation = Installation(
                    github_installation_id=installation_id,
                    account_login=account_login,
                    account_type=account_type,
                    installed_by_github_id=installed_by_github_id,
                    user_id=user.id if user else None,
                )
                db.add(installation)
                db.flush()

            # Record delivery for idempotency.
            delivery = WebhookDelivery(
                delivery_id=delivery_id,
                event_type="installation_repositories",
                status="received",
            )
            db.add(delivery)
            db.flush()

            # Add or reactivate repositories.
            for repo_data in added_repositories:
                repo = db.scalar(
                    select(Repository).where(
                        Repository.installation_id == installation.id,
                        Repository.github_repo_id == repo_data["id"],
                    )
                )

                if repo is None:
                    repo = Repository(
                        installation_id=installation.id,
                        github_repo_id=repo_data["id"],
                        full_name=repo_data["full_name"],
                        is_private=repo_data["private"],
                        is_active=True,
                    )
                    db.add(repo)
                else:
                    repo.full_name = repo_data["full_name"]
                    repo.is_private = repo_data["private"]
                    repo.is_active = True

            # Deactivate removed repositories without deleting history.
            for repo_data in removed_repositories:
                repo = db.scalar(
                    select(Repository).where(
                        Repository.installation_id == installation.id,
                        Repository.github_repo_id == repo_data["id"],
                    )
                )

                if repo is not None:
                    repo.is_active = False

            delivery.status = "processed"

        return True

    except IntegrityError:
        return False
def deactivate_installation(
    delivery_id: str,
    installation_id: int,
) -> bool:
    try:
        with SessionLocal.begin() as db:
            installation = db.scalar(
                select(Installation).where(
                    Installation.github_installation_id
                    == installation_id
                )
            )

            if installation is None:
                return False

            delivery = WebhookDelivery(
                delivery_id=delivery_id,
                event_type="installation",
                status="received",
            )
            db.add(delivery)
            db.flush()

            db.execute(
                update(Repository)
                .where(
                    Repository.installation_id == installation.id
                )
                .values(is_active=False)
            )

            delivery.status = "processed"

        return True

    except IntegrityError:
        return False