"""Generate and verify invented papers for the own-chat gate."""

import argparse
import hashlib
import json
from pathlib import Path

import pymupdf


PAPERS = {
    "A": ("Lamp Invoice", "2022-03-14", "EUR 125.00"),
    "B": ("Paper Receipt", "2023-06-08", "EUR 48.50"),
    "C": ("Project Invoice", "2024-09-17", "EUR 360.00"),
    "D": ("Insurance Statement", "2025-01-21", "EUR 720.00"),
}


def generate(directory):
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise ValueError("output directory must be empty")

    facts = []
    for letter, (title, date, amount) in PAPERS.items():
        path = directory / f"{letter}.pdf"
        with pymupdf.open() as pdf:
            page = pdf.new_page()
            page.insert_text((72, 80), "Kite Lantern BV", fontsize=16)
            page.insert_text((72, 140), title, fontsize=24)
            page.insert_text((72, 190), f"Issued: {date}", fontsize=14)
            page.insert_text((72, 230), f"Amount: {amount}", fontsize=14)
            pdf.set_metadata({
                "title": title,
                "producer": "Kite Lantern BV",
                "creationDate": "D:20260101000000Z",
                "modDate": "D:20260101000000Z",
            })
            pdf.save(path, no_new_id=True)
        facts.append({
            "letter": letter,
            "filename": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "page_count": 1,
            "title": title,
            "document_date": date,
            "amount": amount,
            "filing_year": date[:4],
            "text_pdf": True,
        })
    (directory / "facts.json").write_text(json.dumps(facts, indent=2) + "\n", encoding="utf-8")


def verify(directory):
    facts = json.loads((directory / "facts.json").read_text(encoding="utf-8"))
    if len(facts) != len(PAPERS) or {item["letter"] for item in facts} != set(PAPERS):
        raise ValueError("expected papers A through D")
    for item in facts:
        path = directory / f"{item['letter']}.pdf"
        if item["filename"] != path.name or path.stat().st_size >= 8 * 1024 * 1024:
            raise ValueError(f"{path.name}: invalid filename or size")
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"{path.name}: SHA-256 mismatch")
        with pymupdf.open(path) as pdf:
            if not pdf.is_pdf or not pdf.page_count or pdf.page_count != item["page_count"]:
                raise ValueError(f"{path.name}: invalid PDF or page count")
            if item["text_pdf"] is not True or not all(page.get_text().strip() for page in pdf):
                raise ValueError(f"{path.name}: expected text on every page")
    print("papers verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, metavar="DIR")
    mode.add_argument("--verify", type=Path, metavar="DIR")
    args = parser.parse_args()
    try:
        if args.out:
            generate(args.out)
        else:
            verify(args.verify)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
