from app.github_api import (
    get_pull_request,
    get_pull_request_files,
    get_file_content,
    is_supported_file
)

from app.github_auth import load_github_config


_, installation_id, _ = load_github_config()

repository_name = "ABHIJEETRANJAN2303/github-pr-security-reviewer"
pr_number = 1

# Step 1: Retrieve PR metadata
pull_request = get_pull_request(
    repository_name,
    pr_number,
    installation_id
)

print("PR Title:", pull_request["title"])

# Step 2: Retrieve changed files
changed_files = get_pull_request_files(
    repository_name,
    pr_number,
    installation_id
)

# Step 3: Get the PR's latest commit SHA
commit_sha = pull_request["head"]["sha"]

# Step 4: Retrieve actual contents of changed files
for file in changed_files:

    filename = file["filename"]
    status = file["status"]

    print(f"\nFile: {filename}")
    print(f"Status: {status}")

    if status == "removed":
        print("File deleted. Skipping.")
        continue

    if status not in {"added", "modified", "renamed"}:
        print("Unsupported file status. Skipping.")
        continue

    if not is_supported_file(filename):
        print("Unsupported file type. Skipping.")
        continue

    content = get_file_content(
        repository_name,
        filename,
        commit_sha,
        installation_id
    )

    print("File contents:")
    print(content)