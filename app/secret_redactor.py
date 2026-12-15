
import re


SECRET_PATTERNS = [
    # GitHub personal and fine-grained access tokens
    (
        r"\bgithub_pat_[A-Za-z0-9_]{20,}\b",
        "[REDACTED_GITHUB_TOKEN]"
    ),
    (
        r"\bgh[pousr]_[A-Za-z0-9]{20,}\b",
        "[REDACTED_GITHUB_TOKEN]"
    ),

    # AWS access key IDs
    (
        r"\bAKIA[0-9A-Z]{16}\b",
        "[REDACTED_AWS_ACCESS_KEY]"
    ),

    # Multiline private key blocks
    (
        r"(?s)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
        "[REDACTED_PRIVATE_KEY]"
    ),

    # Common API keys, tokens, passwords and credentials
    (
        r"""(?i)\b([a-z0-9_-]*(?:api[_-]?key|secret|token|password|passwd|credential)[a-z0-9_-]*)(\s*[:=]\s*)(["']?)[^\s"'`,;]+(["']?)""",
        r"\1\2[REDACTED]"
    )
]


def redact_secrets(source_code: str) -> str:

    if not isinstance(source_code, str):
        raise ValueError("Source code must be a string")

    redacted_code = source_code

    for pattern, replacement in SECRET_PATTERNS:
        redacted_code = re.sub(
            pattern,
            replacement,
            redacted_code
        )

    return redacted_code
