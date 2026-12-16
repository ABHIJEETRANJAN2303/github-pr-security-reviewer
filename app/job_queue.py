
from datetime import datetime, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models import ScanJob


def claim_next_job() -> int | None:
    now = datetime.now(timezone.utc)

    with SessionLocal.begin() as db:
        job = db.scalar(
            select(ScanJob)
            .where(
                ScanJob.status == "pending",
                ScanJob.available_at <= now,
            )
            .order_by(ScanJob.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )

        if job is None:
            return None

        job.status = "processing"
        job.locked_at = now
        job.attempts += 1

        job.scan.status = "processing"

        if job.scan.started_at is None:
            job.scan.started_at = now

        job_id = job.id

    return job_id



from datetime import datetime, timezone, timedelta

from sqlalchemy import select

from app.database import SessionLocal
from app.models import ScanJob, Scan


MAX_JOB_ATTEMPTS = 3
JOB_LOCK_TIMEOUT_MINUTES = 10


def recover_abandoned_jobs() -> int:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=JOB_LOCK_TIMEOUT_MINUTES)

    recovered_count = 0

    with SessionLocal.begin() as db:
        jobs = db.scalars(
            select(ScanJob)
            .where(
                ScanJob.status == "processing",
                ScanJob.locked_at < cutoff,
            )
            .with_for_update(skip_locked=True)
        ).all()

        for job in jobs:
            scan = db.get(Scan, job.scan_id)

            job.locked_at = None
            job.last_error = "Worker stopped before completing the job."

            if job.attempts >= MAX_JOB_ATTEMPTS:
                job.status = "failed"
                scan.status = "failed"
                scan.completed_at = now
            else:
                job.status = "pending"
                job.available_at = now
                scan.status = "pending"

            recovered_count += 1

    return recovered_count
