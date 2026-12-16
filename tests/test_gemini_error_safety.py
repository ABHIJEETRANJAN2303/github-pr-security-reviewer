
import logging

import pytest
from google.genai import errors

from app import gemini_reviewer


def test_api_error_does_not_expose_sensitive_message(monkeypatch, caplog):
    secret_message = "API_KEY=super-sensitive-test-value"

    class FakeModels:
        def generate_content(self, **kwargs):
            raise errors.APIError(
                500,
                {"message": secret_message},
            )

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(
        gemini_reviewer,
        "get_gemini_client",
        lambda: FakeClient(),
    )

    with caplog.at_level(logging.ERROR, logger="app.gemini_reviewer"):
        with pytest.raises(RuntimeError) as exc_info:
            gemini_reviewer.review_code(
                "example.py",
                "print('hello')",
            )

    assert str(exc_info.value) == "Gemini API request failed"
    assert secret_message not in str(exc_info.value)
    assert secret_message not in caplog.text
    assert exc_info.value.__cause__ is None
