"""Build PDF fixtures for the sample corpus, including a no-text-layer scan."""

from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "sample-corpus" / "documents"


def write_text_pdf(source: Path, destination: Path) -> None:
    text = source.read_text(encoding="utf-8")
    document = pymupdf.open()
    page = document.new_page()
    rect = pymupdf.Rect(54, 54, 558, 738)
    page.insert_textbox(rect, text, fontsize=11, fontname="helv")
    document.save(destination)
    document.close()


def write_scanned_pdf(destination: Path) -> None:
    source = pymupdf.open()
    page = source.new_page()
    page.insert_textbox(
        pymupdf.Rect(54, 54, 558, 738),
        "FIELD SHEET\nNorth Intake\nLead reading recorded by hand.\nNo digital text layer.",
        fontsize=16,
        fontname="helv",
    )
    pixmap = page.get_pixmap(dpi=120)
    source.close()

    scanned = pymupdf.open()
    image_page = scanned.new_page(width=pixmap.width, height=pixmap.height)
    image_page.insert_image(image_page.rect, pixmap=pixmap)
    scanned.save(destination)
    scanned.close()


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    write_text_pdf(DOCS / "city-annual-report-2024.md", DOCS / "city-annual-report-2024.pdf")
    write_text_pdf(DOCS / "independent-lab-memo.md", DOCS / "independent-lab-memo.pdf")
    write_scanned_pdf(DOCS / "scanned-field-sheet.pdf")
    print(f"Wrote sample PDFs in {DOCS}")


if __name__ == "__main__":
    main()
