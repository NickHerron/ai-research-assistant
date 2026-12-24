import sys
from pathlib import Path

from app.research.evaluation import run_evaluation

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


def test_fixed_corpus_evaluation(client) -> None:
    from build_sample_corpus import main as build_corpus

    build_corpus()
    report = run_evaluation()
    failed = [item for item in report["results"] if not item["passed"]]
    assert report["ok"], failed
