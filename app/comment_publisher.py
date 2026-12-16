
from app.github_api import (
    create_installation_access_token,
    create_pull_request_comment,
    get_pull_request_comments,
    update_pull_request_comment
)
from app.github_auth import load_github_app_id
from app.review_pipeline import run_review
from app.comment_formatter import format_security_report


def review_and_publish_comment(
    repository_name: str,
    pr_number: int,
    installation_id: int,
    is_private: bool = False,
    private_repo_consent: bool = False,
    expected_commit_sha: str | None = None
) -> dict:

    installation_token = create_installation_access_token(
        installation_id
    )

    review_result = run_review(
        repository_name=repository_name,
        pr_number=pr_number,
        installation_id=installation_id,
        is_private=is_private,
        private_repo_consent=private_repo_consent,
        installation_token=installation_token,
        expected_commit_sha=expected_commit_sha
    )

    commit_sha = review_result.get("commit_sha")

    if not isinstance(commit_sha, str) or not commit_sha:
        raise RuntimeError(
            "Review result does not contain a valid commit SHA"
        )

    marker = f"<!-- pr-security-reviewer:{commit_sha} -->"

    report = (
        format_security_report(review_result)
        + "\n\n"
        + marker
    )

    existing_comments = get_pull_request_comments(
        repository_name=repository_name,
        pr_number=pr_number,
        installation_id=installation_id,
        installation_token=installation_token
    )

    matching_comments = [
        comment
        for comment in existing_comments
        if marker in comment.get("body", "")
    ]

    if len(matching_comments) > 1:
        raise RuntimeError(
            "Multiple security reports found for the same commit"
        )

    if matching_comments:
        existing_comment = matching_comments[0]

        app_identity = existing_comment.get(
            "performed_via_github_app"
        )

        app_id = load_github_app_id()

        if (
            not isinstance(app_identity, dict)
            or app_identity.get("id") != app_id
        ):
            raise RuntimeError(
                "Cannot verify ownership of the existing security report"
            )

        comment = update_pull_request_comment(
            repository_name=repository_name,
            comment_id=existing_comment["id"],
            body=report,
            installation_id=installation_id,
            installation_token=installation_token
        )

        action = "updated"

    else:
        comment = create_pull_request_comment(
            repository_name=repository_name,
            pr_number=pr_number,
            body=report,
            installation_id=installation_id,
            installation_token=installation_token
        )

        action = "created"

    return {
        "review_result": review_result,
        "comment_id": comment["id"],
        "comment_url": comment["html_url"],
        "comment_action": action
    }
