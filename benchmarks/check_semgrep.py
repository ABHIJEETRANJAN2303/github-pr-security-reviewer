
import json
from pathlib import Path
from collections import Counter

from app.review_pipeline import scan_changed_files

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "dataset"
RESULTS = ROOT / "results"

manifest = json.loads(
    (DATASET / "ground_truth.json").read_text()
)

files = []

for item in manifest:
    path = DATASET / item["file"]

    files.append({
        "filename": item["file"],
        "content": path.read_text(encoding="utf-8")
    })

print(f"Running Semgrep on {len(files)} files...")

result = scan_changed_files(files)

report = {
    "scan_status": result["scan_status"],
    "files_scanned": len(files),
    "findings_count": len(result["findings"]),
    "errors": result["errors"],
    "findings": result["findings"]
}

RESULTS.mkdir(exist_ok=True)

output = RESULTS / "semgrep_precheck.json"
output.write_text(json.dumps(report, indent=2))

print("\nSemgrep pre-evaluation")
print("---------------------")
print("Status:", result["scan_status"])
print("Files:", len(files))
print("Findings:", len(result["findings"]))
print("Errors:", len(result["errors"]))
print("Saved:", output)

print("\nTop rule IDs:")
for rule, count in Counter(
    finding["rule_id"] for finding in result["findings"]
).most_common(15):
    print(f"{rule}: {count}")
