from unittest.mock import patch

from app.github_api import get_analyzable_file_contents


changed_files = [
    {"filename": "auth.py", "status": "modified"},
    {"filename": "logo.png", "status": "added"},
    {"filename": "old.py", "status": "removed"},
    {"filename": "login.js", "status": "renamed"},
    {"filename": "unknown.py", "status": "copied"}
]


with patch(
    "app.github_api.get_file_content",
    side_effect=["Python source code", "JavaScript source code"]
) as mock_get_content:

    results = get_analyzable_file_contents(
        repository_name="owner/repository",
        changed_files=changed_files,
        commit_sha="fake_commit_sha",
        installation_id=12345
    )


print("Files selected:", len(results))

for file in results:
    print(file["filename"], "->", file["status"])

print("GitHub content API calls:", mock_get_content.call_count)

assert len(results) == 2
assert mock_get_content.call_count == 2
assert results[0]["content"] == "Python source code"
assert results[1]["content"] == "JavaScript source code"

print("File integration test passed!")