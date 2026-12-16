import base64
from unittest.mock import Mock, patch

from app.github_api import (
    create_installation_access_token,
    get_pull_request,
    get_pull_request_files,
    get_analyzable_file_contents
)


# Simulate GitHub's PR metadata response

pr_response = Mock()
pr_response.json.return_value = {
    "number": 1,
    "title": "Test PR",
    "head": {
        "sha": "fake_commit_sha"
    }
}


# Simulate GitHub's changed-files response

files_response = Mock()
files_response.json.return_value = [
    {
        "filename": "README.MD",
        "status": "added"
    }
]
files_response.links = {}


# Simulate GitHub's actual file-content response

file_content = "Test PR content"

encoded_content = base64.b64encode(
    file_content.encode("utf-8")
).decode("utf-8")

content_response = Mock()
content_response.json.return_value = {
    "size": len(file_content.encode("utf-8")),
    "encoding": "base64",
    "content": encoded_content
}


# Simulate one installation token

fake_token = "fake_installation_token"


with (
    patch(
        "app.github_api.load_github_config",
        return_value=("fake_client_id", 12345, "fake_key.pem")
    ),

    patch(
        "app.github_api.get_installation_token",
        return_value=fake_token
    ) as mock_token,

    patch(
        "app.github_api.requests.get",
        side_effect=[
            pr_response,
            files_response,
            content_response
        ]
    ) as mock_get
):

    # Generate the installation token once

    installation_token = create_installation_access_token(
        installation_id=12345
    )

    # Retrieve PR metadata

    pull_request = get_pull_request(
        repository_name="owner/repository",
        pr_number=1,
        installation_id=12345,
        installation_token=installation_token
    )

    # Retrieve changed files

    changed_files = get_pull_request_files(
        repository_name="owner/repository",
        pr_number=1,
        installation_id=12345,
        installation_token=installation_token
    )

    # Retrieve actual file contents

    analyzable_files = get_analyzable_file_contents(
        repository_name="owner/repository",
        changed_files=changed_files,
        commit_sha=pull_request["head"]["sha"],
        installation_id=12345,
        installation_token=installation_token
    )


# Verify installation token generation happened once

assert mock_token.call_count == 1

# Verify three GitHub API requests happened

assert mock_get.call_count == 3

# Verify all requests used the same token

for call in mock_get.call_args_list:

    headers = call.kwargs["headers"]

    assert headers["Authorization"] == (
        f"Bearer {fake_token}"
    )

assert len(analyzable_files) == 1
assert analyzable_files[0]["content"] == file_content

print("Installation token generated:", mock_token.call_count)
print("GitHub API requests:", mock_get.call_count)
print("Same token used in all requests: True")
print("Retrieved file:", analyzable_files[0]["filename"])

print("\nToken reuse test passed!")