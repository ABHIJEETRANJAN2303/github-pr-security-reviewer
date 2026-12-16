
import argparse
import json
import logging
import re
import time
from collections import Counter
from pathlib import Path

from app.finding_models import (
    deduplicate_findings,
    get_vulnerability_category,
    normalize_semgrep_finding,
)
from app.review_pipeline import (
    scan_changed_files,
    review_changed_files,
)


ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "dataset"
RESULTS = ROOT / "results"
MANIFEST = DATASET / "ground_truth.json"

GEMINI_LOGGER = logging.getLogger("app.gemini_reviewer")


class TokenUsageHandler(logging.Handler):
    """Collect Gemini token usage from the existing application logger."""

    def __init__(self):
        super().__init__()
        self.usage = []

    def emit(self, record):
        message = record.getMessage()

        if not message.startswith("Gemini usage"):
            return

        values = re.search(
            r"input_tokens=(\d+).*?"
            r"output_tokens=(\d+).*?"
            r"total_tokens=(\d+)",
            message,
        )

        if values:
            self.usage.append({
                "input_tokens": int(values.group(1)),
                "output_tokens": int(values.group(2)),
                "total_tokens": int(values.group(3)),
            })


def load_dataset():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    files = []

    for item in manifest:
        path = DATASET / item["file"]

        files.append({
            "filename": item["file"],
            "content": path.read_text(encoding="utf-8"),
        })

    return manifest, files


def calculate_metrics(manifest, findings):
    """Evaluate at file + vulnerability-category level."""

    expected = {
        item["file"]: item["category"]
        for item in manifest
        if item["label"] == "vulnerable"
    }

    predicted = {}

    for finding in findings:
        category = get_vulnerability_category(finding["title"])

        key = (finding["file"], category)
        predicted[key] = True

    tp = 0
    fp = 0
    fn = 0

    category_results = {}

    for filename, expected_category in expected.items():
        matching = (filename, expected_category) in predicted

        if matching:
            tp += 1
        else:
            fn += 1

    for filename, category in predicted:
        if expected.get(filename) != category:
            fp += 1

    for category in sorted(set(expected.values())):
        category_tp = sum(
            1
            for filename, expected_category in expected.items()
            if expected_category == category
            and (filename, category) in predicted
        )

        category_fn = sum(
            1
            for filename, expected_category in expected.items()
            if expected_category == category
            and (filename, category) not in predicted
        )

        category_fp = sum(
            1
            for filename, predicted_category in predicted
            if predicted_category == category
            and expected.get(filename) != category
        )

        category_precision = (
            category_tp / (category_tp + category_fp)
            if category_tp + category_fp else 0
        )

        category_recall = (
            category_tp / (category_tp + category_fn)
            if category_tp + category_fn else 0
        )

        category_f1 = (
            2 * category_precision * category_recall
            / (category_precision + category_recall)
            if category_precision + category_recall else 0
        )

        category_results[category] = {
            "tp": category_tp,
            "fp": category_fp,
            "fn": category_fn,
            "precision": round(category_precision, 4),
            "recall": round(category_recall, 4),
            "f1": round(category_f1, 4),
        }

    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    safe_files = {
        item["file"]
        for item in manifest
        if item["label"] == "safe"
    }

    safe_flagged = sum(
        1 for filename, _ in predicted
        if filename in safe_files
    )

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "safe_files_flagged": safe_flagged,
        "category_metrics": category_results,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Make Gemini API requests. Without this flag, only validate.",
    )
    args = parser.parse_args()

    manifest, files = load_dataset()

    if len(manifest) != 100 or len(files) != 100:
        raise RuntimeError("Expected exactly 100 dataset samples")

    if len({item["filename"] for item in files}) != 100:
        raise RuntimeError("Duplicate dataset filenames detected")

    RESULTS.mkdir(exist_ok=True)

    print(f"Loaded {len(files)} samples.")

    if not args.execute:
        print("Validation successful. No Gemini API calls were made.")
        print("Run with --execute to start the full benchmark.")
        return

    # Configure a temporary handler for Gemini token usage.
    handler = TokenUsageHandler()
    old_level = GEMINI_LOGGER.level
    GEMINI_LOGGER.setLevel(logging.INFO)
    GEMINI_LOGGER.addHandler(handler)

    started = time.perf_counter()

    try:
        print("\nRunning Semgrep on all 100 files...")
        semgrep_started = time.perf_counter()

        semgrep_result = scan_changed_files(files)

        semgrep_seconds = time.perf_counter() - semgrep_started

        print(
            f"Semgrep completed: "
            f"{len(semgrep_result['findings'])} findings "
            f"in {semgrep_seconds:.2f}s"
        )

        if semgrep_result["scan_status"] != "complete":
            raise RuntimeError(
                "Semgrep scan was not complete. "
                "Stopping benchmark to avoid misleading results."
            )

        semgrep_findings = [
            normalize_semgrep_finding(finding).model_dump()
            for finding in semgrep_result["findings"]
        ]

        gemini_findings = []
        sample_timings = []
        gemini_errors = []
        successful_reviews = 0

        print("\nStarting Gemini reviews...")

        for index, file in enumerate(files, start=1):
            sample_started = time.perf_counter()

            result = review_changed_files([file])

            elapsed = time.perf_counter() - sample_started
            sample_timings.append(elapsed)

            gemini_findings.extend(
                finding.model_dump()
                for finding in result["findings"]
            )
            successful_reviews += result["reviewed_files"]

            if result["scan_status"] != "complete":
                gemini_errors.extend(result["errors"])

            if index % 10 == 0:
                print(
                    f"Reviewed {index}/100 files | "
                    f"Elapsed: {sum(sample_timings):.1f}s | "
                    f"Findings: {len(gemini_findings)}"
                )

        combined = semgrep_findings + gemini_findings

        final_findings = [
            finding.model_dump()
            for finding in deduplicate_findings(
                [
                    __import__(
                        "app.finding_models",
                        fromlist=["SecurityFinding"],
                    ).SecurityFinding(**finding)
                    for finding in combined
                ]
            )
        ]

        total_seconds = time.perf_counter() - started

        token_totals = {
            "input_tokens": sum(
                item["input_tokens"] for item in handler.usage
            ),
            "output_tokens": sum(
                item["output_tokens"] for item in handler.usage
            ),
            "total_tokens": sum(
                item["total_tokens"] for item in handler.usage
            ),
            "requests_with_usage_metadata": len(handler.usage),
        }

        sorted_timings = sorted(sample_timings)

        p95_index = max(
            0,
            int(len(sorted_timings) * 0.95) - 1,
        )

        metrics = calculate_metrics(manifest, final_findings)

        report = {
            "dataset": {
                "total_samples": len(manifest),
                "vulnerable_samples": sum(
                    item["label"] == "vulnerable" for item in manifest
                ),
                "safe_samples": sum(
                    item["label"] == "safe" for item in manifest
                ),
                "type": "Curated synthetic Python security fixtures",
            },
            "execution": {
                "semgrep_status": semgrep_result["scan_status"],
                "semgrep_seconds": round(semgrep_seconds, 3),
                "gemini_requests_expected": len(files),
                "gemini_requests_with_usage_metadata": len(handler.usage),
                "gemini_errors": gemini_errors,
                "total_seconds": round(total_seconds, 3),
                "average_gemini_review_seconds": round(
                    sum(sample_timings) / len(sample_timings), 3
                ),
                "successful_gemini_reviews": successful_reviews,
                "benchmark_complete": successful_reviews == len(files),
                "p95_gemini_review_seconds": round(
                    sorted_timings[p95_index], 3
                ),
            },
            "tokens": token_totals,
            "metrics": metrics if successful_reviews == len(files) else None,
            "findings": final_findings,
            "semgrep_findings": semgrep_findings,
            "gemini_findings": gemini_findings,
        }

        output = RESULTS / "benchmark_report.json"
        output.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8",
        )

        print("\nBenchmark finished.")
        print("Precision:", metrics["precision"])
        print("Recall:", metrics["recall"])
        print("F1:", metrics["f1"])
        print("Tokens:", token_totals)
        print("Total time:", round(total_seconds, 2), "seconds")
        print("Saved:", output)

    finally:
        GEMINI_LOGGER.removeHandler(handler)
        GEMINI_LOGGER.setLevel(old_level)


if __name__ == "__main__":
    main()
