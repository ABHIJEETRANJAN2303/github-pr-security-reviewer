import os
import secrets
import logging
import threading
from contextlib import asynccontextmanager

from app.job_queue import recover_abandoned_jobs
from app.worker import process_next_job
from urllib.parse import urlencode

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from app.webhook_service import enqueue_pull_request_scan
from fastapi.responses import RedirectResponse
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
    https_only=False,  # Change to True in production
    path="/",
    domain=None
)


# Home route

@app.get("/")
def home():
    return {
        "message": "GitHub PR Security Reviewer API is running!"
    }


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
        "redirect_uri": "http://localhost:8000/auth/callback",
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

    request.session["user"] = {
        "github_id": user["id"],
        "username": user["login"],
        "name": user.get("name"),
        "avatar_url": user.get("avatar_url")
    }

    return {
        "message": "GitHub login successful!",
        "user": request.session["user"]
    }


# Get currently authenticated user

@app.get("/auth/me")
def get_current_user(request: Request):

    user = request.session.get("user")

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated"
        )

    return {
        "authenticated": True,
        "user": user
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
            detail="Webhook secret is not configured."
        )

    is_valid = verify_github_signature(
        payload_body,
        signature,
        webhook_secret
    )

    if not is_valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook signature."
        )

    try:
        payload = await request.json()

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload"
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Invalid webhook payload"
        )

    event_type = request.headers.get("X-GitHub-Event")

    delivery_id = request.headers.get("X-GitHub-Delivery")

    if not delivery_id:
        raise HTTPException(
            status_code=400,
            detail="GitHub delivery id is missing"
        )

    if event_type != "pull_request":
        return{
            "message": "Event ignored",
            "event_type": event_type
        }

    action = payload.get("action")

    allowed_actions = {
        "opened",
        "synchronize",
        "reopened"
    }

    if action not in allowed_actions:
        return{
            "message":"Pull Request action ignored",
            "action":action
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
            detail="Invalid Pull Request webhook payload"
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
        not isinstance(repository_name,str)
        or not repository_name.strip()
        or not isinstance(pr_number,int)
        or isinstance(pr_number,bool)
        or pr_number <= 0
        or not isinstance(pr_title,str)
        or not pr_title.strip()
        or not isinstance(installation_id,int)
        or not isinstance(is_private, bool)
        or isinstance(installation_id,bool)
        or installation_id <=0
        or not isinstance(github_repo_id, int)
        or isinstance(github_repo_id, bool)
        or github_repo_id <= 0
        or not isinstance(account_login, str)
        or not account_login.strip()
        or account_type not in {"User", "Organization"}
        or not isinstance(commit_sha, str)
        or len(commit_sha) != 40
        or any(char not in "0123456789abcdefABCDEF" for char in commit_sha)
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid Pull Request webhook payload"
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
        "pull_request": pr_number
    }
