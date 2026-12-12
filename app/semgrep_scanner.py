import subprocess
import json


def run_semgrep(target_path: str) -> dict:

    command = [
        "semgrep",
        "scan",
        "--config",
        "p/security-audit",
        "--json",
        "--metrics=off",
        "--exclude",
        "__pycache__",
        "--exclude",
        "*.pyc",
        target_path
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=120,
            check=False
        )

    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            "Semgrep scan exceeded the time limit"
        ) from exc

    except OSError as exc:
        raise RuntimeError(
            "Unable to execute Semgrep"
        ) from exc

    try:
        scan_data = json.loads(result.stdout)

    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "Semgrep returned invalid JSON"
        ) from exc

    if not isinstance(scan_data, dict):
        raise RuntimeError("Invalid Semgrep response")

    if not isinstance(scan_data.get("results"), list):
        raise RuntimeError("Semgrep response has no valid results")

    if not isinstance(scan_data.get("errors"), list):
        raise RuntimeError("Semgrep response has no valid errors")

    if result.returncode != 0:
        raise RuntimeError(
            f"Semgrep execution failed with exit code {result.returncode}: "
            f"{result.stderr[:1000]}"
        )

    scan_data["scan_status"] = (
        "partial" if scan_data["errors"] else "complete"
    )

    return scan_data



def parse_semgrep_findings(scan_data: dict) -> list[dict]:

    if not isinstance(scan_data, dict):
        raise ValueError("Invalid scan data")

    results = scan_data.get("results")

    if not isinstance(results, list):
        raise ValueError("Invalid Semgrep findings list")

    findings = []

    for finding in results:

        if not isinstance(finding, dict):
            raise ValueError("Invalid finding structure")

        start = finding.get("start")
        extra = finding.get("extra")

        if not isinstance(start, dict) or not isinstance(extra, dict):
            raise ValueError("Finding is missing required details")

        rule_id = finding.get("check_id")
        file_path = finding.get("path")
        line = start.get("line")
        severity = extra.get("severity")
        message = extra.get("message")

        if (
            not isinstance(rule_id, str)
            or not isinstance(file_path, str)
            or not isinstance(line, int)
            or isinstance(line, bool)
            or line <= 0
            or not isinstance(severity, str)
            or not isinstance(message, str)
        ):
            raise ValueError("Finding contains invalid fields")

        findings.append({
            "rule_id": rule_id,
            "file": file_path,
            "line": line,
            "severity": severity,
            "message": message
        })

    return findings

