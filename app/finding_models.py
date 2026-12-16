from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


def get_vulnerability_category(title: str) -> str:

    normalized_title = title.lower().replace("-", " ").replace("_", " ")

    categories = {
        "SQL_INJECTION": [
            "sql injection",
            "sqli",
        ],
        "XSS": [
            "cross site scripting",
            "xss",
        ],
        "COMMAND_INJECTION": [
            "command injection",
            "subprocess shell true",
        ],
        "HARDCODED_SECRET": [
            "hardcoded secret",
            "hardcoded credential",
        ],
        "PATH_TRAVERSAL": [
            "path traversal",
        ],
        "INSECURE_DESERIALIZATION": [
            "insecure deserialization",
            "unsafe deserialization",
            "deserialization pickle",
            "avoid pickle",
        ],
    }

    for category, keywords in categories.items():
        if any(keyword in normalized_title for keyword in keywords):
            return category

    return " ".join(normalized_title.split())


class SecurityFinding(BaseModel):

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)

    severity: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]

    file: str = Field(min_length=1)

    line: int = Field(ge=1)

    description: str = Field(min_length=1)

    recommendation: str = Field(min_length=1)

    confidence: Literal["HIGH", "MEDIUM", "LOW"]

    sources: list[Literal["SEMGREP", "GEMINI"]] = Field(min_length=1)


def normalize_semgrep_finding(finding: dict) -> SecurityFinding:

    severity_mapping = {
        "ERROR": "HIGH",
        "WARNING": "MEDIUM",
        "INFO": "LOW"
    }

    if not isinstance(finding,dict):
        raise ValueError("Invalid semgrep finding")

    severity = severity_mapping.get(finding.get("severity"))

    if severity is None:
        raise ValueError("Unsupported Semgrep severity")

    return SecurityFinding(
        title=finding["rule_id"],
        severity=severity,
        file=finding["file"],
        line=finding["line"],
        description=finding["message"],
        recommendation="Review the finding and apply an appropriate security fix.",
        confidence="MEDIUM",
        sources=["SEMGREP"]
    )


def normalize_gemini_finding(finding: dict) -> SecurityFinding:

    if not isinstance(finding, dict):
        raise ValueError("Invalid Gemini finding")

    normalized_data = {
        **finding,
        "sources": ["GEMINI"]
    }

    return SecurityFinding(**normalized_data)


def deduplicate_findings(findings: list[SecurityFinding]) -> list[SecurityFinding]:

    unique_findings = {}

    severity_rank = {
        "CRITICAL": 4,
        "HIGH": 3,
        "MEDIUM": 2,
        "LOW": 1
    }

    confidence_rank = {
        "HIGH": 3,
        "MEDIUM": 2,
        "LOW": 1
    }

    for finding in findings:

        category = get_vulnerability_category(finding.title)

        key = (finding.file, category, finding.line)

        if key not in unique_findings:
            unique_findings[key] = finding
            continue

        existing = unique_findings[key]

        merged_sources = list(set(existing.sources + finding.sources))

        higher_severity = max(
            [existing.severity, finding.severity],
            key=lambda value: severity_rank[value]
        )

        higher_confidence = max(
            [existing.confidence, finding.confidence],
            key=lambda value: confidence_rank[value]
        )

        unique_findings[key] = existing.model_copy(update={
            "severity": higher_severity,
            "confidence": higher_confidence,
            "sources": merged_sources
        })

    return list(unique_findings.values())