
import re


def escape_markdown(value: str) -> str:
    """Escape Markdown syntax in untrusted finding text."""

    value = str(value)

    return re.sub(
        r"([\\`*_{}\[\]()#+!|<>])",
        r"\\\1",
        value
    )


def format_security_report(review_result: dict) -> str:

    status = review_result["scan_status"].upper()

    changed_files = review_result["changed_files"]
    analyzable_files = review_result["analyzable_files"]

    semgrep = review_result["semgrep"]
    gemini = review_result["gemini"]

    findings = review_result["findings"]

    severity_counts = {
        "CRITICAL": 0,
        "HIGH": 0,
        "MEDIUM": 0,
        "LOW": 0
    }

    for finding in findings:
        severity = str(finding["severity"]).upper()

        if severity in severity_counts:
            severity_counts[severity] += 1

    report = [
        "## 🔐 Automated Security Review",
        "",
        f"**Overall status:** `{status}`",
        "",
        "### Scan Summary",
        "",
        f"- Changed files: {changed_files}",
        f"- Analyzable files: {analyzable_files}",
        f"- Semgrep: `{semgrep['scan_status']}`",
        f"- Gemini: `{gemini['scan_status']}`",
        "",
        "### Findings Summary",
        "",
        f"- Critical: {severity_counts['CRITICAL']}",
        f"- High: {severity_counts['HIGH']}",
        f"- Medium: {severity_counts['MEDIUM']}",
        f"- Low: {severity_counts['LOW']}",
        ""
    ]

    if findings:
        report.extend([
            "### Detected Issues",
            ""
        ])

        for index, finding in enumerate(findings, start=1):

            title = escape_markdown(finding["title"])
            severity = finding["severity"]
            filename = escape_markdown(finding["file"])
            line = finding["line"]

            description = escape_markdown(
                finding["description"]
            )

            recommendation = escape_markdown(
                finding["recommendation"]
            )

            confidence = finding["confidence"]
            sources = ", ".join(finding["sources"])

            report.extend([
                f"#### {index}. {title}",
                "",
                f"- **Severity:** {severity}",
                f"- **Location:** `{filename}:{line}`",
                f"- **Confidence:** {confidence}",
                f"- **Sources:** {sources}",
                "",
                f"**Description:** {description}",
                "",
                f"**Recommendation:** {recommendation}",
                ""
            ])

    else:
        report.extend([
            "### Detected Issues",
            "",
            "No findings were reported by the scanners.",
            ""
        ])

    if status != "COMPLETE":
        report.extend([
            "> **Important:** This review did not complete fully. "
            "Do not interpret missing findings as evidence that "
            "the code is secure.",
            ""
        ])

    report.extend([
        "---",
        "*Automated security analysis. "
        "Review findings before making code changes.*"
    ])

    return "\n".join(report)
