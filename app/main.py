
import os
import secrets
from urllib.parse import urlencode

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from app.github_auth import (
    load_oauth_config,
    exchange_oauth_code,
    get_github_user
)

load_dotenv()

app = FastAPI(
    title="AI Powered GitHub PR Security Reviewer",
    version="1.0.0"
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
