
import tempfile
from pathlib import Path, PurePosixPath

from app.github_api import (
    create_installation_access_token,
    get_pull_request,
    get_pull_request_files,
    get_analyzable_file_contents
)

from app.semgrep_scanner import (
    run_semgrep,
    parse_semgrep_findings
)

from app.gemini_reviewer import review_code
from app.secret_redactor import redact_secrets

from app.finding_models import (
    normalize_semgrep_finding,
    normalize_gemini_finding,
    deduplicate_findings
)


GEMINI_MAX_FILE_BYTES = 50 * 1024

class StalePullRequestError(Exception):
    pass

def retrieve_pr_files(
    repository_name: str,
    pr_number: int,
    installation_id: int,
    installation_token: str | None = None,
    expected_commit_sha: str | None = None
) -> dict:

    if installation_token is None:
        installation_token = create_installation_access_token(
            installation_id
        )

    pull_request = get_pull_request(
        repository_name,
        pr_number,
        installation_id,
        installation_token
    )

    head = pull_request.get("head")

    if not isinstance(head, dict):
        raise RuntimeError("Pull Request is missing head information")

    commit_sha = head.get("sha")

    if not isinstance(commit_sha, str) or not commit_sha.strip():
        raise RuntimeError("Pull Request has an invalid head commit SHA")

    if expected_commit_sha is not None and commit_sha != expected_commit_sha:
        raise StalePullRequestError(
            "Pull Request head has changed since this scan was queued"
        )

    changed_files = get_pull_request_files(
        repository_name,
        pr_number,
        installation_id,
        installation_token
    )

    analyzable_files = get_analyzable_file_contents(
        repository_name,
        changed_files,
        commit_sha,
        installation_id,
        installation_token
    )

    return {
        "pull_request": pull_request,
        "commit_sha": commit_sha,
        "changed_files": changed_files,
        "files": analyzable_files
    }


def scan_changed_files(files: list[dict]) -> dict:

    if not isinstance(files, list):
        raise ValueError("Invalid files input")

    if not files:
        return {
            "scan_status": "complete",
            "findings": [],
            "errors": []
        }

    with tempfile.TemporaryDirectory() as temp_dir:

        workspace = Path(temp_dir).resolve()

        for file in files:

            filename = file.get("filename")
            content = file.get("content")

            if (
                not isinstance(filename, str)
                or not filename
                or not isinstance(content, str)
            ):
                raise ValueError("Invalid file data")

            relative_path = PurePosixPath(filename)

            if (
                relative_path.is_absolute()
                or ".." in relative_path.parts
                or "\\" in filename
                or "\x00" in filename
                or not relative_path.parts
            ):
                raise ValueError("Unsafe file path")

            file_path = (
                workspace / Path(*relative_path.parts)
            ).resolve()

            if not file_path.is_relative_to(workspace):
                raise ValueError(
                    "File path escapes temporary workspace"
                )

            file_path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            file_path.write_text(
                content,
                encoding="utf-8"
            )

        scan_data = run_semgrep(str(workspace))

        findings = parse_semgrep_findings(scan_data)

        for finding in findings:

            result_path = Path(finding["file"])

            if not result_path.is_absolute():
                result_path = workspace / result_path

            result_path = result_path.resolve()

            if not result_path.is_relative_to(workspace):
                raise RuntimeError(
                    "Semgrep returned an unexpected file path"
                )

            finding["file"] = (
                result_path.relative_to(workspace).as_posix()
            )

        return {
            "scan_status": scan_data["scan_status"],
            "findings": findings,
            "errors": scan_data["errors"]
        }


def review_changed_files(
    files: list[dict],
    is_private: bool = False,
    private_repo_consent: bool = False
) -> dict:

    if not isinstance(files, list):
        raise ValueError("Invalid files input")

    if is_private and not private_repo_consent:
        return {
            "scan_status": "skipped",
            "reviewed_files": 0,
            "skipped_files": len(files),
            "findings": [],
            "errors": []
        }

    findings = []
    errors = []
    reviewed_files = 0
    skipped_files = 0

    for file in files:

        filename = file["filename"]
        source_code = file["content"]

        redacted_code = redact_secrets(source_code)

        if not redacted_code.strip():
            skipped_files += 1
            continue

        if len(redacted_code.encode("utf-8")) > GEMINI_MAX_FILE_BYTES:
            skipped_files += 1
            continue

        try:
            review = review_code(
                filename,
                redacted_code
            )

            file_findings = [
                normalize_gemini_finding(finding.model_dump())
                for finding in review.findings
            ]

            findings.extend(file_findings)
            reviewed_files += 1

        except RuntimeError:
            errors.append({
                "file": filename,
                "message": "Gemini review request failed"
            })

    if reviewed_files == 0 and not errors:
        scan_status = "skipped"

    elif errors or skipped_files > 0:
        scan_status = (
            "partial" if reviewed_files > 0 else "failed"
        )

    else:
        scan_status = "complete"

    return {
        "scan_status": scan_status,
        "reviewed_files": reviewed_files,
        "skipped_files": skipped_files,
        "findings": findings,
        "errors": errors
    }


def run_review(
    repository_name: str,
    pr_number: int,
    installation_id: int,
    is_private: bool = False,
    private_repo_consent: bool = False,
    installation_token: str | None = None,
    expected_commit_sha: str | None = None
) -> dict:

    pr_data = retrieve_pr_files(
        repository_name,
        pr_number,
        installation_id,
        installation_token,
        expected_commit_sha
    )

    files = pr_data["files"]

    if not files:
        return {
            "repository": repository_name,
            "pull_request": pr_number,
            "commit_sha": pr_data["commit_sha"],
            "changed_files": len(pr_data["changed_files"]),
            "analyzable_files": 0,
            "scan_status": "skipped",
            "message": "No supported files available for security analysis.",
            "semgrep": {
                "scan_status": "skipped",
                "findings_count": 0,
                "errors_count": 0
            },
            "gemini": {
                "scan_status": "skipped",
                "reviewed_files": 0,
                "skipped_files": 0,
                "findings_count": 0,
                "errors": []
            },
            "findings": []
        }

    try:
        semgrep_result = scan_changed_files(files)

    except RuntimeError:
        semgrep_result = {
            "scan_status": "failed",
            "findings": [],
            "errors": [
                {"message": "Semgrep scan failed"}
            ]
        }

    semgrep_findings = [
        normalize_semgrep_finding(finding)
        for finding in semgrep_result["findings"]
    ]

    gemini_result = review_changed_files(
        files,
        is_private,
        private_repo_consent
    )

    all_findings = (
        semgrep_findings + gemini_result["findings"]
    )

    final_findings = deduplicate_findings(all_findings)

    statuses = [
        semgrep_result["scan_status"],
        gemini_result["scan_status"]
    ]

    if all(status == "complete" for status in statuses):
        overall_status = "complete"

    elif all(
        status in {"failed", "skipped"}
        for status in statuses
    ):
        overall_status = (
            "failed" if "failed" in statuses else "partial"
        )

    else:
        overall_status = "partial"

    return {
        "repository": repository_name,
        "pull_request": pr_number,
        "commit_sha": pr_data["commit_sha"],
        "changed_files": len(pr_data["changed_files"]),
        "analyzable_files": len(files),
        "scan_status": overall_status,
        "semgrep": {
            "scan_status": semgrep_result["scan_status"],
            "findings_count": len(semgrep_findings),
            "errors_count": len(semgrep_result["errors"])
        },
        "gemini": {
            "scan_status": gemini_result["scan_status"],
            "reviewed_files": gemini_result["reviewed_files"],
            "skipped_files": gemini_result["skipped_files"],
            "findings_count": len(gemini_result["findings"]),
            "errors": gemini_result["errors"]
        },
        "findings": [
            finding.model_dump()
            for finding in final_findings
        ]
    }
