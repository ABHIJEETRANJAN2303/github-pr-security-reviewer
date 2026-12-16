from sqlalchemy import select

from app.database import SessionLocal
from app.models import ScanJob, Scan, Repository, Installation
from datetime import datetime, timezone, timedelta

from app.models import ScanJob, Scan, Finding
from app.job_queue import claim_next_job
from app.comment_publisher import review_and_publish_comment
from app.review_pipeline import StalePullRequestError

def load_job_context(job_id: int) -> dict | None:
    statement = (
        select(
            ScanJob.id.label("job_id"),
            Scan.id.label("scan_id"),
            Scan.pr_number,
            Scan.commit_sha,
            Repository.full_name.label("repository_name"),
            Repository.is_private,
            Repository.gemini_private_consent,
            Installation.github_installation_id.label("installation_id"),
        )
        .join(Scan, ScanJob.scan_id == Scan.id)
        .join(Repository, Scan.repository_id == Repository.id)
        .join(Installation, Repository.installation_id == Installation.id)
        .where(ScanJob.id == job_id)
    )

    with SessionLocal() as db:
        result = db.execute(statement).one_or_none()

        if result is None:
            return None

        return dict(result._mapping)



MAX_JOB_ATTEMPTS = 3


def mark_stale_job(job_id: int) -> None:
    now = datetime.now(timezone.utc)

    with SessionLocal.begin() as db:
        job = db.get(ScanJob, job_id)

        if job is None:
            return

        scan = db.get(Scan, job.scan_id)

        job.status = "cancelled"
        job.locked_at = None
        job.last_error = "PR head changed after this scan was queued."

        scan.status = "stale"
        scan.completed_at = now


def mark_job_failure(job_id: int, error: Exception) -> None:
    now = datetime.now(timezone.utc)

    with SessionLocal.begin() as db:
        job = db.get(ScanJob, job_id)

        if job is None:
            return

        scan = db.get(Scan, job.scan_id)

        job.locked_at = None
        job.last_error = type(error).__name__

        if job.attempts >= MAX_JOB_ATTEMPTS:
            job.status = "failed"
            scan.status = "failed"
            scan.completed_at = now
        else:
            delay_seconds = min(30 * (2 ** (job.attempts - 1)), 300)

            job.status = "pending"
            job.available_at = now + timedelta(
                seconds=delay_seconds
            )


def process_job(job_id: int) -> None:
    context = load_job_context(job_id)

    if context is None:
        raise RuntimeError("Queued job context not found.")

    try:
        result = review_and_publish_comment(
            repository_name=context["repository_name"],
            pr_number=context["pr_number"],
            installation_id=context["installation_id"],
            is_private=context["is_private"],
            private_repo_consent=context["gemini_private_consent"],
            expected_commit_sha=context["commit_sha"],
        )

        review_result = result["review_result"]
        findings = review_result["findings"]
        scan_status = review_result["scan_status"]

        now = datetime.now(timezone.utc)

        with SessionLocal.begin() as db:
            job = db.get(ScanJob, job_id)
            scan = db.get(Scan, context["scan_id"])

            for finding in findings:
                sources = ",".join(sorted(set(finding["sources"])))

                description = finding["description"]

                if finding.get("recommendation"):
                    description += (
                        "\n\nRecommendation: "
                        + finding["recommendation"]
                    )

                db.add(
                    Finding(
                        scan_id=scan.id,
                        source=sources,
                        severity=finding["severity"],
                        title=finding["title"],
                        description=description,
                        file_path=finding["file"],
                        line_number=finding["line"],
                        rule_id=(
                            finding["title"]
                            if "SEMGREP" in finding["sources"]
                            else None
                        ),
                    )
                )

            scan.status = scan_status
            scan.completed_at = now

            job.status = "completed"
            job.locked_at = None
            job.last_error = None

    except StalePullRequestError:
        mark_stale_job(job_id)

    except Exception as error:
        mark_job_failure(job_id, error)


def process_next_job() -> bool:
    job_id = claim_next_job()

    if job_id is None:
        return False

    process_job(job_id)
    return True
