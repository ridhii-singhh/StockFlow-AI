import hashlib
import json
import subprocess
import sys
import time
import shutil

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent

RUN_ID = datetime.now(timezone.utc).strftime(
    "%Y%m%dT%H%M%S%fZ"
)

RUN_DIR = ROOT / "runs" / RUN_ID
RUN_DIR.mkdir(parents=True, exist_ok=False)

STAGES = [
    ("Data Extraction", "extract_data.py"),
    ("Exploratory Data Analysis", "eda.py"),
    ("Data Preprocessing", "preprocess.py"),
    ("Model Training", "train_model.py"),
    ("Demand Forecasting", "forecast.py"),
    ("Restocking Recommendations", "recommend.py"),
    ("Pipeline Validation", "pipeline/validate.py")
]

manifest = {
    "run_id": RUN_ID,
    "started_at": datetime.now(timezone.utc).isoformat(),
    "status": "RUNNING",
    "stages": [],
    "artifacts": {}
}

print("=" * 65)
print("STOCKFLOW AI - AUTOMATED MLOPS PIPELINE")
print("Run ID:", RUN_ID)
print("=" * 65)

pipeline_start = time.perf_counter()

try:

    for index, (name, script) in enumerate(STAGES, 1):

        print(
            f"\n[{index}/{len(STAGES)}] {name}",
            flush=True
        )

        start = time.perf_counter()

        result = subprocess.run(
            [sys.executable, "-u", str(ROOT / script)],
            cwd=str(ROOT)
        )

        duration = round(
            time.perf_counter() - start, 2
        )

        stage = {
            "name": name,
            "duration_seconds": duration,
            "status": (
                "PASSED"
                if result.returncode == 0
                else "FAILED"
            )
        }

        manifest["stages"].append(stage)

        if result.returncode != 0:

            raise RuntimeError(
                f"Pipeline stage failed: {name}"
            )

        print(
            f"[PASSED] {name} ({duration} seconds)",
            flush=True
        )

    files = [
        "model_metadata.json",
        "model_comparison.csv",
        "seven_day_metrics.json",
        "future_forecast.csv",
        "restock_recommendations.csv",
        "restock_summary.json",
        "validation_report.json"
    ]

    for filename in files:

        source = ROOT / "results" / filename
        destination = RUN_DIR / filename

        shutil.copy2(source, destination)

    shutil.copy2(
        ROOT / "models" / "best_model.joblib",
        RUN_DIR / "best_model.joblib"
    )

    for path in RUN_DIR.iterdir():

        manifest["artifacts"][path.name] = {
            "size_bytes": path.stat().st_size,
            "sha256": hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
        }

    manifest["status"] = "SUCCESS"

except Exception as error:

    manifest["status"] = "FAILED"
    manifest["error"] = str(error)

    print("\nPIPELINE FAILED:", error)

finally:

    manifest["completed_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    manifest["total_duration_seconds"] = round(
        time.perf_counter() - pipeline_start, 2
    )

    with open(
        RUN_DIR / "run_manifest.json", "w"
    ) as file:

        json.dump(manifest, file, indent=4)

    print("\nRun status:", manifest["status"])
    print("Run artifacts:", RUN_DIR)
    print(
        "Total duration:",
        manifest["total_duration_seconds"],
        "seconds"
    )

sys.exit(
    0 if manifest["status"] == "SUCCESS" else 1
)
