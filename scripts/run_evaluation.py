"""Run the fixed-corpus evaluation and print a pass/fail table."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import settings  # noqa: E402
from app.db import init_db  # noqa: E402
from app.research.evaluation import run_evaluation  # noqa: E402


def main() -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    init_db()
    report = run_evaluation()
    for item in report["results"]:
        mark = "PASS" if item["passed"] else "FAIL"
        print(f"{mark}  {item['id']}: {item['detail']}")
    print(f"{report['passed']}/{report['total']} checks passed")
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
