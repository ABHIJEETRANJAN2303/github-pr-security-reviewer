import base64
from unittest.mock import Mock, patch

from app.github_api import (
    get_file_content,
    FileNotSuitableError
)


def create_mock_response(content, size, encoding="base64"):

    response = Mock()

    response.json.return_value = {
        "encoding": encoding,
        "size": size,
        "content": content
    }

    return response


def test_normal_text_file():

    content = base64.b64encode(
        b"print('Hello World')"
    ).decode("utf-8")

    response = create_mock_response(
        content,
        size=20
    )

    with (
        patch("app.github_api.load_github_config",
              return_value=("client_id", 12345, "key.pem")),
        patch("app.github_api.get_installation_token",
              return_value="fake_token"),
        patch("app.github_api.requests.get",
              return_value=response)
    ):

        result = get_file_content(
            "owner/repository",
            "app/main.py",
            "fake_sha",
            12345
        )

    assert result == "print('Hello World')"

    print("Test 1 passed: Normal text file accepted")


def test_oversized_file():

    content = base64.b64encode(
        b"Large file"
    ).decode("utf-8")

    response = create_mock_response(
        content,
        size=600 * 1024
    )

    with (
        patch("app.github_api.load_github_config",
              return_value=("client_id", 12345, "key.pem")),
        patch("app.github_api.get_installation_token",
              return_value="fake_token"),
        patch("app.github_api.requests.get",
              return_value=response)
    ):

        try:
            get_file_content(
                "owner/repository",
                "large.py",
                "fake_sha",
                12345
            )

        except FileNotSuitableError:
            print("Test 2 passed: Oversized file rejected")

        else:
            raise AssertionError("Oversized file was not rejected")


def test_binary_file():

    binary_content = base64.b64encode(
        b"\x00\x01\x02\x03"
    ).decode("utf-8")

    response = create_mock_response(
        binary_content,
        size=4
    )

    with (
        patch("app.github_api.load_github_config",
              return_value=("client_id", 12345, "key.pem")),
        patch("app.github_api.get_installation_token",
              return_value="fake_token"),
        patch("app.github_api.requests.get",
              return_value=response)
    ):

        try:
            get_file_content(
                "owner/repository",
                "image.png",
                "fake_sha",
                12345
            )

        except FileNotSuitableError:
            print("Test 3 passed: Binary file rejected")

        else:
            raise AssertionError("Binary file was not rejected")


def test_invalid_base64():

    response = create_mock_response(
        "not-valid-base64!!!",
        size=10
    )

    with (
        patch("app.github_api.load_github_config",
              return_value=("client_id", 12345, "key.pem")),
        patch("app.github_api.get_installation_token",
              return_value="fake_token"),
        patch("app.github_api.requests.get",
              return_value=response)
    ):

        try:
            get_file_content(
                "owner/repository",
                "app/main.py",
                "fake_sha",
                12345
            )

        except RuntimeError:
            print("Test 4 passed: Invalid Base64 rejected")

        else:
            raise AssertionError("Invalid Base64 was not rejected")


test_normal_text_file()
test_oversized_file()
test_binary_file()
test_invalid_base64()

print("\nAll file safety tests passed!")