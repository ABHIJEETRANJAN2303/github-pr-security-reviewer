from unittest.mock import Mock, patch

from app.github_api import get_pull_request_files


# Simulate GitHub's first page: 100 files
page_1 = Mock()
page_1.json.return_value = [
    {"filename": f"file_{i}.py"} for i in range(100)
]
page_1.links = {
    "next": {"url": "https://api.github.com/next-page"}
}


# Simulate GitHub's second page: 35 files
page_2 = Mock()
page_2.json.return_value = [
    {"filename": f"file_{i}.py"} for i in range(100, 135)
]
page_2.links = {}


with (
    patch(
        "app.github_api.load_github_config",
        return_value=("fake_client_id", 12345, "fake_key.pem")
    ),
    patch(
        "app.github_api.get_installation_token",
        return_value="fake_installation_token"
    ),
    patch(
        "app.github_api.requests.get",
        side_effect=[page_1, page_2]
    ) as mock_get
):

    files = get_pull_request_files(
        repository_name="owner/repository",
        pr_number=1,
        installation_id=12345
    )


print("Total files retrieved:", len(files))
print("Total API requests:", mock_get.call_count)
print("First file:", files[0]["filename"])
print("Last file:", files[-1]["filename"])

assert len(files) == 135
assert mock_get.call_count == 2

print("Pagination test passed!")