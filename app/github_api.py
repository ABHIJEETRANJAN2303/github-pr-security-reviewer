
import requests
import base64
import binascii
from urllib.parse import quote
import os

from app.github_auth import (
    load_github_config,
    get_installation_token
)


MAX_FILE_SIZE_BYTES = 500 * 1024
MAX_PR_FILES = 3000


class FileNotSuitableError(Exception):
    pass


def create_installation_access_token(installation_id: int) -> str:

    app_client_id, _, private_key_path = load_github_config()

    installation_token = get_installation_token(
        app_client_id,
        private_key_path,
        installation_id
    )

    return installation_token


def get_api_token(
    installation_id: int,
    installation_token: str | None = None
) -> str:

    if installation_token is not None:

        if not isinstance(installation_token, str) or not installation_token:
            raise ValueError("Invalid installation token")

        return installation_token

    return create_installation_access_token(installation_id)


def get_pull_request(
    repository_name: str,
    pr_number: int,
    installation_id: int,
    installation_token: str | None = None
) -> dict:

    installation_token = get_api_token(
        installation_id,
        installation_token
    )

    url = (
        f"https://api.github.com/repos/"
        f"{repository_name}/pulls/{pr_number}"
    )

    headers = {
        "Authorization": f"Bearer {installation_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=15
        )

        response.raise_for_status()

    except requests.RequestException as exc:
        raise RuntimeError(
            "Unable to retrieve Pull Request from GitHub"
        ) from exc

    try:
        pull_request = response.json()

    except requests.exceptions.JSONDecodeError as exc:
        raise RuntimeError(
            "GitHub returned an invalid Pull Request response"
        ) from exc

    if not isinstance(pull_request, dict):
        raise RuntimeError(
            "GitHub returned an invalid Pull Request response"
        )

    return pull_request


def get_pull_request_files(
    repository_name: str,
    pr_number: int,
    installation_id: int,
    installation_token: str | None = None
) -> list[dict]:

    installation_token = get_api_token(
        installation_id,
        installation_token
    )

    url = (
        f"https://api.github.com/repos/"
        f"{repository_name}/pulls/{pr_number}/files"
    )

    headers = {
        "Authorization": f"Bearer {installation_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    all_files = []
    page = 1

    while True:

        params = {
            "per_page": 100,
            "page": page
        }

        try:
            response = requests.get(
                url,
                headers=headers,
                params=params,
                timeout=15
            )

            response.raise_for_status()

        except requests.RequestException as exc:
            raise RuntimeError(
                "Unable to retrieve changed Pull Request files"
            ) from exc

        try:
            page_files = response.json()

        except requests.exceptions.JSONDecodeError as exc:
            raise RuntimeError(
                "GitHub returned an invalid Pull Request files response"
            ) from exc

        if (
            not isinstance(page_files, list)
            or not all(isinstance(file, dict) for file in page_files)
        ):
            raise RuntimeError(
                "GitHub returned an invalid Pull Request files response"
            )

        all_files.extend(page_files)

        # GitHub's PR files endpoint has a 3000-file limit.
        # Reject at the limit because completeness cannot be guaranteed.

        if len(all_files) >= MAX_PR_FILES:
            raise RuntimeError(
                "Pull Request reached the 3000-file API limit. "
                "A complete scan cannot be guaranteed."
            )

        if "next" not in response.links:
            break

        page += 1

    return all_files


def create_pull_request_comment(
    repository_name: str,
    pr_number: int,
    body: str,
    installation_id: int,
    installation_token: str | None = None
) -> dict:

    installation_token = get_api_token(
        installation_id,
        installation_token
    )

    if not isinstance(body, str) or not body.strip():
        raise ValueError("Comment body cannot be empty")

    url = (
        f"https://api.github.com/repos/"
        f"{repository_name}/issues/{pr_number}/comments"
    )

    headers = {
        "Authorization": f"Bearer {installation_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    payload = {
        "body": body
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=15
        )

        response.raise_for_status()

    except requests.RequestException as exc:
        raise RuntimeError(
            "Unable to create Pull Request comment on GitHub"
        ) from exc

    try:
        comment = response.json()

    except requests.exceptions.JSONDecodeError as exc:
        raise RuntimeError(
            "GitHub returned an invalid comment response"
        ) from exc

    if not isinstance(comment, dict):
        raise RuntimeError(
            "GitHub returned an invalid comment response"
        )

    return comment


def get_pull_request_comments(
    repository_name: str,
    pr_number: int,
    installation_id: int,
    installation_token: str | None = None
) -> list[dict]:

    installation_token = get_api_token(
        installation_id,
        installation_token
    )

    url = (
        f"https://api.github.com/repos/"
        f"{repository_name}/issues/{pr_number}/comments"
    )

    headers = {
        "Authorization": f"Bearer {installation_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    all_comments = []
    page = 1

    while True:
        try:
            response = requests.get(
                url,
                headers=headers,
                params={
                    "per_page": 100,
                    "page": page
                },
                timeout=15
            )

            response.raise_for_status()

        except requests.RequestException as exc:
            raise RuntimeError(
                "Unable to retrieve Pull Request comments"
            ) from exc

        try:
            comments = response.json()

        except requests.exceptions.JSONDecodeError as exc:
            raise RuntimeError(
                "GitHub returned an invalid comments response"
            ) from exc

        if (
            not isinstance(comments, list)
            or not all(isinstance(comment, dict) for comment in comments)
        ):
            raise RuntimeError(
                "GitHub returned an invalid comments response"
            )

        all_comments.extend(comments)

        if "next" not in response.links:
            break

        page += 1

    return all_comments


def update_pull_request_comment(
    repository_name: str,
    comment_id: int,
    body: str,
    installation_id: int,
    installation_token: str | None = None
) -> dict:

    installation_token = get_api_token(
        installation_id,
        installation_token
    )

    if not isinstance(body, str) or not body.strip():
        raise ValueError("Comment body cannot be empty")

    url = (
        f"https://api.github.com/repos/"
        f"{repository_name}/issues/comments/{comment_id}"
    )

    headers = {
        "Authorization": f"Bearer {installation_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    try:
        response = requests.patch(
            url,
            headers=headers,
            json={"body": body},
            timeout=15
        )

        response.raise_for_status()

    except requests.RequestException as exc:
        raise RuntimeError(
            "Unable to update Pull Request comment on GitHub"
        ) from exc

    try:
        comment = response.json()

    except requests.exceptions.JSONDecodeError as exc:
        raise RuntimeError(
            "GitHub returned an invalid updated comment response"
        ) from exc

    if not isinstance(comment, dict):
        raise RuntimeError(
            "GitHub returned an invalid updated comment response"
        )

    return comment


def get_file_content(
    repository_name: str,
    file_path: str,
    commit_sha: str,
    installation_id: int,
    installation_token: str | None = None
) -> str:

    installation_token = get_api_token(
        installation_id,
        installation_token
    )

    encoded_path = quote(file_path, safe="/")

    url = (
        f"https://api.github.com/repos/"
        f"{repository_name}/contents/{encoded_path}"
    )

    headers = {
        "Authorization": f"Bearer {installation_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    params = {
        "ref": commit_sha
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=15
        )

        response.raise_for_status()

    except requests.RequestException as exc:
        raise RuntimeError(
            "Unable to retrieve file contents from GitHub"
        ) from exc

    try:
        data = response.json()

    except requests.exceptions.JSONDecodeError as exc:
        raise RuntimeError(
            "GitHub returned an invalid file content response"
        ) from exc

    if not isinstance(data, dict):
        raise RuntimeError(
            "GitHub returned an invalid file content response"
        )

    # Validate file size before checking the content encoding.

    file_size = data.get("size")

    if (
        not isinstance(file_size, int)
        or isinstance(file_size, bool)
        or file_size < 0
    ):
        raise RuntimeError(
            "GitHub returned an invalid file size"
        )

    if file_size > MAX_FILE_SIZE_BYTES:
        raise FileNotSuitableError(
            "File exceeds the maximum allowed size"
        )

    # Validate the content format.

    if (
        data.get("encoding") != "base64"
        or not isinstance(data.get("content"), str)
    ):
        raise RuntimeError(
            "GitHub returned an unsupported file content response"
        )

    # Remove whitespace from Base64 content.

    encoded_content = "".join(data["content"].split())

    try:
        decoded_bytes = base64.b64decode(
            encoded_content,
            validate=True
        )

    except (binascii.Error, ValueError) as exc:
        raise RuntimeError(
            "Unable to decode Base64 file contents"
        ) from exc

    # Convert bytes into readable text.

    try:
        decoded_content = decoded_bytes.decode("utf-8")

    except UnicodeDecodeError as exc:
        raise FileNotSuitableError(
            "File contains non-text or unsupported content"
        ) from exc

    # Detect null bytes commonly found in binary files.

    if "\x00" in decoded_content:
        raise FileNotSuitableError(
            "File appears to contain binary content"
        )

    return decoded_content


def is_supported_file(filename: str) -> bool:

    supported_extensions = {
        ".py",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".java",
        ".cpp",
        ".c",
        ".h",
        ".hpp",
        ".go",
        ".rs",
        ".php",
        ".rb",
        ".sql",
        ".html",
        ".css",
        ".json",
        ".yaml",
        ".yml",
        ".xml",
        ".sh",
        ".md",
        ".txt"
    }

    extension = os.path.splitext(filename)[1].lower()

    return extension in supported_extensions


def get_analyzable_file_contents(
    repository_name: str,
    changed_files: list[dict],
    commit_sha: str,
    installation_id: int,
    installation_token: str | None = None
) -> list[dict]:

    analyzable_files = []

    for file in changed_files:

        filename = file.get("filename")
        status = file.get("status")

        if not isinstance(filename, str) or not isinstance(status, str):
            raise RuntimeError(
                "GitHub returned invalid changed-file metadata"
            )

        if status == "removed":
            continue

        if status not in {"added", "modified", "renamed"}:
            continue

        if not is_supported_file(filename):
            continue

        try:
            content = get_file_content(
                repository_name,
                filename,
                commit_sha,
                installation_id,
                installation_token
            )

        except FileNotSuitableError as exc:
            print(f"Skipping {filename}: {exc}")
            continue

        analyzable_files.append({
            "filename": filename,
            "status": status,
            "content": content
        })

    return analyzable_files
