import os
import secrets
import logging
import threading
from contextlib import asynccontextmanager

from app.job_queue import recover_abandoned_jobs
from app.worker import process_next_job
from urllib.parse import urlencode
from app.database import SessionLocal, get_db
from app.models import (
    User,
    Installation,
    Repository,
    Scan,
    Finding,
)
from sqlalchemy import select, func
from sqlalchemy.orm import aliased
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Depends
from app.webhook_service import enqueue_pull_request_scan, record_installation, sync_installation_repositories,deactivate_installation

from starlette.middleware.sessions import SessionMiddleware

from app.github_auth import (
    load_oauth_config,
    exchange_oauth_code,
    get_github_user,
    verify_github_signature
)

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

worker_stop_event = threading.Event()


def run_worker_loop():
    logger.info("Scan worker started.")

    try:
        recovered = recover_abandoned_jobs()
        logger.info("Recovered %s abandoned jobs.", recovered)

    except Exception:
        logger.exception("Worker startup recovery failed.")
        return

    while not worker_stop_event.is_set():

        try:
            processed = process_next_job()

            if processed:
                logger.info("Scan job processed.")
            else:
                worker_stop_event.wait(5)

        except Exception:
            logger.exception("Unexpected worker loop error.")
            worker_stop_event.wait(5)

    logger.info("Scan worker stopped.")


@asynccontextmanager
async def lifespan(app: FastAPI):

    worker_stop_event.clear()

    worker_thread = threading.Thread(
        target=run_worker_loop,
        name="scan-worker",
        daemon=True,
    )

    worker_thread.start()

    yield

    worker_stop_event.set()
    worker_thread.join(timeout=10)


app = FastAPI(
    title="AI Powered GitHub PR Security Reviewer",
    version="1.0.0",
    lifespan=lifespan,
)



# Session configuration

session_secret = os.getenv("SESSION_SECRET_KEY")

if not session_secret:
    raise ValueError("SESSION_SECRET_KEY is missing from .env")

app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    session_cookie="pr_reviewer_session",
    max_age=3600,
    same_site="lax",
    https_only=os.getenv("ENVIRONMENT", "development").lower() == "production",
    path="/",
    domain=None
)




# Serve frontend static files.
STATIC_DIR = Path(__file__).parent / "static"

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static",
)


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/logged-out")
def logged_out():
    response = FileResponse(STATIC_DIR / "logged-out.html")
    response.headers["Cache-Control"] = "no-store"
    return response


# Start GitHub OAuth login

@app.get("/auth/login")
def github_login(request: Request):

    state = secrets.token_urlsafe(32)

    request.session["oauth_state"] = state

    try:
        client_id, _ = load_oauth_config()

    except ValueError:
        request.session.clear()

        raise HTTPException(
            status_code=500,
            detail="GitHub OAuth configuration is unavailable"
        )

    params = {
        "client_id": client_id,
        "redirect_uri": os.getenv(
            "GITHUB_OAUTH_REDIRECT_URI",
            "http://localhost:8000/auth/callback"
        ),
        "scope": "read:user user:email",
        "state": state
    }

    authorization_url = (
        "https://github.com/login/oauth/authorize?"
        + urlencode(params)
    )

    return RedirectResponse(authorization_url)


# Handle GitHub OAuth callback

@app.get("/auth/callback")
def github_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None
):

    if error:
        request.session.clear()

        raise HTTPException(
            status_code=400,
            detail="GitHub authorization was denied or failed"
        )

    if not code:
        request.session.clear()

        raise HTTPException(
            status_code=400,
            detail="Authorization code is missing"
        )

    stored_state = request.session.get("oauth_state")

    if (
        not stored_state
        or not state
        or not secrets.compare_digest(state, stored_state)
    ):
        request.session.clear()

        raise HTTPException(
            status_code=400,
            detail="Invalid OAuth state"
        )

    # Clear temporary OAuth state after validation
    request.session.clear()

    try:
        client_id, client_secret = load_oauth_config()

        access_token = exchange_oauth_code(
            code,
            client_id,
            client_secret
        )

        user = get_github_user(access_token)

    except (RuntimeError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="GitHub authentication service failed"
        )

    # Validate the GitHub profile before storing it
    if (
        not isinstance(user.get("id"), int)
        or not isinstance(user.get("login"), str)
        or not user["login"].strip()
    ):
        raise HTTPException(
            status_code=502,
            detail="GitHub returned an invalid user profile"
        )


    # Persist authenticated GitHub user and link installations
    try:
        with SessionLocal.begin() as db:
            db_user = db.scalar(
                select(User).where(User.github_id == user["id"])
            )

            if db_user is None:
                db_user = User(
                    github_id=user["id"],
                    github_login=user["login"],
                    name=user.get("name"),
                    avatar_url=user.get("avatar_url"),
                    email=user.get("email"),
                )
                db.add(db_user)
            else:
                db_user.github_login = user["login"]
                db_user.name = user.get("name")
                db_user.avatar_url = user.get("avatar_url")
                db_user.email = user.get("email")

            # Ensure the user has a database ID before linking.
            db.flush()

            installations = db.scalars(
                select(Installation).where(
                    Installation.installed_by_github_id == user["id"]
                )
            ).all()

            for installation in installations:
                # Never silently transfer an installation to another user.
                if installation.user_id is None:
                    installation.user_id = db_user.id

    except Exception:
        logger.exception("Failed to persist authenticated GitHub user.")
        raise HTTPException(
            status_code=500,
            detail="Unable to complete authentication",
        )


    request.session["user"] = {
        "github_id": user["id"],
        "username": user["login"],
        "name": user.get("name"),
        "avatar_url": user.get("avatar_url"),
    }

    return RedirectResponse(
        url="/",
        status_code=303,
    )


# Get currently authenticated user

@app.get("/auth/me")
def get_current_user(request: Request):

    user = request.session.get("user")

    if not isinstance(user,dict):
        raise HTTPException(
            status_code=401,
            detail="Not authenticated"
        )

    return {
        "authenticated": True,
        "user": user
    }


def get_authenticated_user(
    request: Request,
    db=Depends(get_db),
):
    session_user = request.session.get("user")

    if not isinstance(session_user, dict):
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
        )

    github_id = session_user.get("github_id")

    if (
        not isinstance(github_id, int)
        or isinstance(github_id, bool)
        or github_id <= 0
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication session",
        )

    db_user = db.scalar(
        select(User).where(User.github_id == github_id)
    )

    if db_user is None:
        raise HTTPException(
            status_code=401,
            detail="Authenticated user not found",
        )

    return db_user


@app.get("/api/dashboard")
def get_dashboard(
    current_user: User = Depends(get_authenticated_user),
    db=Depends(get_db),
):
    # Count active repositories owned by this user.
    repository_count = db.scalar(
        select(func.count(Repository.id))
        .join(
            Installation,
            Repository.installation_id == Installation.id,
        )
        .where(
            Installation.user_id == current_user.id,
            Repository.is_active.is_(True),
        )
    ) or 0

    # Count all scans belonging to this user's repositories.
    scan_count = db.scalar(
        select(func.count(Scan.id))
        .join(
            Repository,
            Scan.repository_id == Repository.id,
        )
        .join(
            Installation,
            Repository.installation_id == Installation.id,
        )
        .where(
            Installation.user_id == current_user.id,
        )
    ) or 0

    # Count findings grouped by severity.
    severity_results = db.execute(
        select(
            Finding.severity,
            func.count(Finding.id),
        )
        .join(
            Scan,
            Finding.scan_id == Scan.id,
        )
        .join(
            Repository,
            Scan.repository_id == Repository.id,
        )
        .join(
            Installation,
            Repository.installation_id == Installation.id,
        )
        .where(
            Installation.user_id == current_user.id,
        )
        .group_by(Finding.severity)
    ).all()

    findings_by_severity = {
        severity: count
        for severity, count in severity_results
    }

    total_findings = sum(findings_by_severity.values())

    return {
        "repositories": repository_count,
        "scans": scan_count,
        "findings": {
            "total": total_findings,
            "by_severity": findings_by_severity,
        },
    }


@app.get("/api/repositories")
def get_repositories(
    current_user: User = Depends(get_authenticated_user),
    db=Depends(get_db),
):
    # Count scans for each repository.
    scan_counts = (
        select(
            Scan.repository_id,
            func.count(Scan.id).label("scan_count"),
        )
        .group_by(Scan.repository_id)
        .subquery()
    )

    # Find the latest scan record for each repository.
    latest_scan_ids = (
        select(
            Scan.repository_id,
            func.max(Scan.id).label("latest_scan_id"),
        )
        .group_by(Scan.repository_id)
        .subquery()
    )

    latest_scan = aliased(Scan)

    query = (
        select(
            Repository,
            func.coalesce(scan_counts.c.scan_count, 0),
            latest_scan.status,
            latest_scan.started_at,
            latest_scan.completed_at,
        )
        .join(
            Installation,
            Repository.installation_id == Installation.id,
        )
        .outerjoin(
            scan_counts,
            Repository.id == scan_counts.c.repository_id,
        )
        .outerjoin(
            latest_scan_ids,
            Repository.id == latest_scan_ids.c.repository_id,
        )
        .outerjoin(
            latest_scan,
            latest_scan.id == latest_scan_ids.c.latest_scan_id,
        )
        .where(
            Installation.user_id == current_user.id,
            Repository.is_active.is_(True),
        )
        .order_by(Repository.full_name)
    )

    results = db.execute(query).all()

    return {
        "repositories": [
            {
                "id": repository.id,
                "full_name": repository.full_name,
                "is_private": repository.is_private,
                "gemini_private_consent": (
                    repository.gemini_private_consent
                ),
                "scan_count": scan_count,
                "latest_scan": (
                    {
                        "status": latest_status,
                        "started_at": (
                            latest_started_at.isoformat()
                            if latest_started_at else None
                        ),
                        "completed_at": (
                            latest_completed_at.isoformat()
                            if latest_completed_at else None
                        ),
                    }
                    if latest_status is not None
                    else None
                ),
            }
            for (
                repository,
                scan_count,
                latest_status,
                latest_started_at,
                latest_completed_at,
            ) in results
        ]
    }


@app.get("/api/repositories/{repository_id}/scans")
def get_repository_scans(
    repository_id: int,
    current_user: User = Depends(get_authenticated_user),
    db=Depends(get_db),
):
    # Verify that this repository belongs to the authenticated user.
    owned_repository_id = db.scalar(
        select(Repository.id)
        .join(
            Installation,
            Repository.installation_id == Installation.id,
        )
        .where(
            Repository.id == repository_id,
            Installation.user_id == current_user.id,
        )
    )

    if owned_repository_id is None:
        raise HTTPException(
            status_code=404,
            detail="Repository not found",
        )

    # Fetch scan history and finding counts.
    results = db.execute(
        select(
            Scan,
            func.count(Finding.id).label("finding_count"),
        )
        .join(
            Repository,
            Scan.repository_id == Repository.id,
        )
        .join(
            Installation,
            Repository.installation_id == Installation.id,
        )
        .outerjoin(
            Finding,
            Finding.scan_id == Scan.id,
        )
        .where(
            Scan.repository_id == repository_id,
            Installation.user_id == current_user.id,
        )
        .group_by(Scan.id)
        .order_by(Scan.id.desc())
    ).all()

    return {
        "scans": [
            {
                "id": scan.id,
                "pr_number": scan.pr_number,
                "commit_sha": scan.commit_sha,
                "status": scan.status,
                "started_at": (
                    scan.started_at.isoformat()
                    if scan.started_at else None
                ),
                "completed_at": (
                    scan.completed_at.isoformat()
                    if scan.completed_at else None
                ),
                "finding_count": finding_count,
            }
            for scan, finding_count in results
        ]
    }


@app.get("/api/scans/{scan_id}/findings")
def get_scan_findings(
    scan_id: int,
    current_user: User = Depends(get_authenticated_user),
    db=Depends(get_db),
):
    # Verify scan ownership through its repository and installation.
    owned_scan_id = db.scalar(
        select(Scan.id)
        .join(
            Repository,
            Scan.repository_id == Repository.id,
        )
        .join(
            Installation,
            Repository.installation_id == Installation.id,
        )
        .where(
            Scan.id == scan_id,
            Installation.user_id == current_user.id,
        )
    )

    if owned_scan_id is None:
        raise HTTPException(
            status_code=404,
            detail="Scan not found",
        )

    # Retrieve findings belonging to this scan.
    findings = db.scalars(
        select(Finding)
        .join(
            Scan,
            Finding.scan_id == Scan.id,
        )
        .join(
            Repository,
            Scan.repository_id == Repository.id,
        )
        .join(
            Installation,
            Repository.installation_id == Installation.id,
        )
        .where(
            Finding.scan_id == scan_id,
            Installation.user_id == current_user.id,
        )
        .order_by(Finding.severity, Finding.id)
    ).all()

    return {
        "findings": [
            {
                "id": finding.id,
                "severity": finding.severity,
                "title": finding.title,
                "description": finding.description,
                "source": finding.source,
                "file_path": finding.file_path,
                "line_number": finding.line_number,
                "rule_id": finding.rule_id,
            }
            for finding in findings
        ]
    }


# Log out the user

@app.post("/auth/logout")
def logout(request: Request):

    request.session.clear()

    return {
        "message": "Logged out successfully!"
    }


# GitHub webhook endpoint



@app.post("/webhooks/github")
async def github_webhook(request: Request):
    payload_body = await request.body()

    signature = request.headers.get("X-Hub-Signature-256")
    webhook_secret = os.getenv("GITHUB_WEBHOOK_SECRET")

    if not webhook_secret:
        raise HTTPException(
            status_code=500,
            detail="Webhook secret is not configured.",
        )

    is_valid = verify_github_signature(
        payload_body,
        signature,
        webhook_secret,
    )

    if not is_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook signature.",
        )

    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload",
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Invalid webhook payload",
        )

    event_type = request.headers.get("X-GitHub-Event")
    delivery_id = request.headers.get("X-GitHub-Delivery")

    if not delivery_id:
        raise HTTPException(
            status_code=400,
            detail="GitHub delivery id is missing",
        )

    # --------------------------------------------------
    # 1. INSTALLATION CREATED
    # --------------------------------------------------

    if event_type == "installation":
        action = payload.get("action")

        if action == "deleted":
            installation_data = payload.get("installation")

            if not isinstance(installation_data, dict):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid installation payload",
                )

            installation_id = installation_data.get("id")

            if (
                not isinstance(installation_id, int)
                or isinstance(installation_id, bool)
                or installation_id <= 0
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid installation ID",
                )

            try:
                recorded = deactivate_installation(
                    delivery_id=delivery_id,
                    installation_id=installation_id,
                )

            except Exception:
                logger.exception(
                    "Failed to deactivate installation: %s",
                    delivery_id,
                )
                raise HTTPException(
                    status_code=500,
                    detail="Unable to deactivate installation",
                )

            if not recorded:
                return {
                    "message": "Duplicate delivery or installation not found",
                }

            return {
                "message": "Installation deactivated",
            }

        if action != "created":
            return {
                "message": "Installation action ignored",
                "action": action,
            }

        installation_data = payload.get("installation")
        sender = payload.get("sender")

        if not isinstance(installation_data, dict):
            raise HTTPException(
                status_code=400,
                detail="Invalid installation payload",
            )

        if not isinstance(sender, dict):
            raise HTTPException(
                status_code=400,
                detail="Invalid sender payload",
            )

        installation_id = installation_data.get("id")
        account = installation_data.get("account")
        sender_id = sender.get("id")

        # Extract repositories selected during installation.
        repositories = payload.get("repositories", [])

        if not isinstance(repositories, list):
            raise HTTPException(
                status_code=400,
                detail="Invalid installation repositories",
            )

        validated_repositories = []

        for repo in repositories:
            if not isinstance(repo, dict):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid repository entry",
                )

            repo_id = repo.get("id")
            full_name = repo.get("full_name")
            is_private = repo.get("private")

            if (
                not isinstance(repo_id, int)
                or isinstance(repo_id, bool)
                or repo_id <= 0
                or not isinstance(full_name, str)
                or not full_name.strip()
                or not isinstance(is_private, bool)
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid repository details",
                )

            validated_repositories.append({
                "id": repo_id,
                "full_name": full_name,
                "private": is_private,
            })

        if (
            not isinstance(installation_id, int)
            or isinstance(installation_id, bool)
            or installation_id <= 0
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid installation ID",
            )

        if (
            not isinstance(sender_id, int)
            or isinstance(sender_id, bool)
            or sender_id <= 0
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid sender ID",
            )

        if not isinstance(account, dict):
            raise HTTPException(
                status_code=400,
                detail="Invalid installation account",
            )

        account_login = account.get("login")
        account_type = account.get("type")

        if (
            not isinstance(account_login, str)
            or not account_login.strip()
            or account_type not in {"User", "Organization"}
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid installation account details",
            )

        try:
            recorded = record_installation(
                delivery_id=delivery_id,
                event_type=event_type,
                installation_id=installation_id,
                account_login=account_login,
                account_type=account_type,
                installed_by_github_id=sender_id,
                repositories=validated_repositories,
            )

        except Exception:
            logger.exception(
                "Failed to persist installation webhook: %s",
                delivery_id,
            )
            raise HTTPException(
                status_code=500,
                detail="Unable to persist installation webhook",
            )

        if not recorded:
            return {"message": "Duplicate delivery ignored"}

        return {"message": "Installation recorded"}

    # --------------------------------------------------
    # 2. INSTALLATION REPOSITORIES ADDED / REMOVED
    # --------------------------------------------------

    if event_type == "installation_repositories":
        action = payload.get("action")

        if action not in {"added", "removed"}:
            return {
                "message": "Installation repository action ignored",
                "action": action,
            }

        installation_data = payload.get("installation")

        if not isinstance(installation_data, dict):
            raise HTTPException(
                status_code=400,
                detail="Invalid installation payload",
            )

        sender = payload.get("sender")

        if not isinstance(sender, dict):
            raise HTTPException(
                status_code=400,
                detail="Invalid sender payload",
            )

        account = installation_data.get("account")

        if not isinstance(account, dict):
            raise HTTPException(
                status_code=400,
                detail="Invalid installation account",
            )

        installation_id = installation_data.get("id")
        sender_id = sender.get("id")
        sender_login = sender.get("login")
        account_login = account.get("login")
        account_type = account.get("type")

        if (
            not isinstance(installation_id, int)
            or isinstance(installation_id, bool)
            or installation_id <= 0
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid installation ID",
            )

        if (
            not isinstance(sender_id, int)
            or isinstance(sender_id, bool)
            or sender_id <= 0
            or not isinstance(sender_login, str)
            or not sender_login.strip()
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid sender details",
            )

        if (
            not isinstance(account_login, str)
            or not account_login.strip()
            or account_type not in {"User", "Organization"}
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid installation account details",
            )

        added = payload.get("repositories_added", [])
        removed = payload.get("repositories_removed", [])

        if not isinstance(added, list) or not isinstance(removed, list):
            raise HTTPException(
                status_code=400,
                detail="Invalid repository lists",
            )

        def validate_repositories(repositories):
            validated = []

            for repo in repositories:
                if not isinstance(repo, dict):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid repository entry",
                    )

                repo_id = repo.get("id")
                full_name = repo.get("full_name")
                is_private = repo.get("private")

                if (
                    not isinstance(repo_id, int)
                    or isinstance(repo_id, bool)
                    or repo_id <= 0
                    or not isinstance(full_name, str)
                    or not full_name.strip()
                    or not isinstance(is_private, bool)
                ):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid repository details",
                    )

                validated.append({
                    "id": repo_id,
                    "full_name": full_name,
                    "private": is_private,
                })

            return validated

        added = validate_repositories(added)
        removed = validate_repositories(removed)

        if action == "added" and not added:
            raise HTTPException(
                status_code=400,
                detail="Added repository list is empty",
            )

        if action == "removed" and not removed:
            raise HTTPException(
                status_code=400,
                detail="Removed repository list is empty",
            )

        try:
            recorded = sync_installation_repositories(
                delivery_id=delivery_id,
                installation_id=installation_id,
                added_repositories=added,
                removed_repositories=removed,
                account_login=account_login,
                account_type=account_type,
                sender_id=sender_id,
                sender_login=sender_login,
            )

        except Exception:
            logger.exception(
                "Failed to synchronize installation repositories: %s",
                delivery_id,
            )
            raise HTTPException(
                status_code=500,
                detail="Unable to synchronize installation repositories",
            )

        if not recorded:
            return {
                "message": "Duplicate delivery or synchronization rejected",
            }

        return {
            "message": "Installation repositories synchronized",
        }

    # --------------------------------------------------
    # 3. IGNORE OTHER EVENT TYPES
    # --------------------------------------------------

    if event_type != "pull_request":
        return {
            "message": "Event ignored",
            "event_type": event_type,
        }

    # --------------------------------------------------
    # 4. PULL REQUEST EVENTS
    # --------------------------------------------------

    action = payload.get("action")

    allowed_actions = {
        "opened",
        "synchronize",
        "reopened",
    }

    if action not in allowed_actions:
        return {
            "message": "Pull Request action ignored",
            "action": action,
        }

    repository = payload.get("repository")
    pull_request = payload.get("pull_request")
    installation = payload.get("installation")

    if (
        not isinstance(repository, dict)
        or not isinstance(pull_request, dict)
        or not isinstance(installation, dict)
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid Pull Request webhook payload",
        )

    repository_name = repository.get("full_name")
    pr_number = payload.get("number")
    is_private = repository.get("private")
    pr_title = pull_request.get("title")
    installation_id = installation.get("id")
    github_repo_id = repository.get("id")
    owner = repository.get("owner")
    head = pull_request.get("head")

    account_login = owner.get("login") if isinstance(owner, dict) else None
    account_type = owner.get("type") if isinstance(owner, dict) else None
    commit_sha = head.get("sha") if isinstance(head, dict) else None

    if (
        not isinstance(repository_name, str)
        or not repository_name.strip()
        or not isinstance(pr_number, int)
        or isinstance(pr_number, bool)
        or pr_number <= 0
        or not isinstance(pr_title, str)
        or not pr_title.strip()
        or not isinstance(installation_id, int)
        or isinstance(installation_id, bool)
        or installation_id <= 0
        or not isinstance(is_private, bool)
        or not isinstance(github_repo_id, int)
        or isinstance(github_repo_id, bool)
        or github_repo_id <= 0
        or not isinstance(account_login, str)
        or not account_login.strip()
        or account_type not in {"User", "Organization"}
        or not isinstance(commit_sha, str)
        or len(commit_sha) != 40
        or any(
            char not in "0123456789abcdefABCDEF"
            for char in commit_sha
        )
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid Pull Request webhook payload",
        )

    try:
        queued = enqueue_pull_request_scan(
            delivery_id=delivery_id,
            event_type=event_type,
            installation_id=installation_id,
            account_login=account_login,
            account_type=account_type,
            github_repo_id=github_repo_id,
            repository_name=repository_name,
            is_private=is_private,
            pr_number=pr_number,
            commit_sha=commit_sha,
        )

    except Exception:
        logger.exception(
            "Failed to persist webhook delivery: %s",
            delivery_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to persist webhook delivery",
        )

    if not queued:
        return {
            "message": "Duplicate delivery ignored",
            "delivery_id": delivery_id,
        }

    return {
        "message": "Webhook accepted for security review",
        "delivery_id": delivery_id,
        "repository": repository_name,
        "pull_request": pr_number,
    }
