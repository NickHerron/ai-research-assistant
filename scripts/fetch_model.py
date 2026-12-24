"""Download the local MiniLM embedding model once, then reuse it offline."""

from pathlib import Path

from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "data" / "models" / "all-MiniLM-L6-v2"


def main() -> None:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    model.save(str(TARGET))
    print(f"Saved embedding model to {TARGET}")


if __name__ == "__main__":
    main()
