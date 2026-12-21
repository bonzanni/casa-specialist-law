"""Generate and verify invented papers for own-chat and keeper acceptance."""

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


COVER = "From the procurement officer: We accepted the attached repair offer.\n"
NOTE = "Agreement p.1 names the kiln test schedule, not held. Cite its filed record id here.\n"


def keeper_pages():
    """Each tuple contains a page's visible lines. Markers draw non-text evidence."""
    agreement = (
        "Kiln maintenance agreement", "Cover adviser: Flint Advice BV",
        "Parties: Kite Lantern BV and Glaze Service BV.",
        "Signed 14 March 2025", "Effective 1 April 2025",
        "Article 1. The kiln test schedule is attached.",
        "Article 2. Kite Lantern BV may renew the licence on request.",
        "For Kite Lantern BV", "@mark", "For Glaze Service BV",
    )
    yield "agreement", [agreement]
    yield "duplicate", [agreement]
    yield "counterpart", [agreement + ("@counter",)]
    yield "schedule", [("Kiln test schedule", "Issued 16 March 2025 by Glaze Service BV",
                        "For Kite Lantern BV. Inspect the kiln monthly.")]
    yield "notice", [("Repair charge dispute notice", "Issued 12 May 2025",
                      "Kite Lantern BV disputes a kiln repair charge.")]
    yield "affiliate", [("Equipment lease", "Parties: Reed Works BV and Clay Tools BV.",
                         "Press rental for Reed Works BV only.", "Signed for Reed Works BV", "@mark")]
    yield "unclear", [("Equipment lease", "Lessee and site to be confirmed.",
                       "Press rental. Signature pending.", "@empty")]
    yield "shared", [("Joint kiln permit", "Issued 9 May 2025 to Kite Lantern BV and Reed Works BV.",
                      "Both owners may operate the kiln.")]
    yield "scan", [("Firing receipt", "Issued 10 May 2025 to Kite Lantern BV", "Total EUR 285")]
    yield "false-layer", [
        ("Repair offer", "Issued 11 May 2025 to Kite Lantern BV",
         "Price EUR 8,460", "@faint", "Kite Lantern BV acceptance", "@empty",
         "Typed signatory: Kite purchasing officer"),
        ("Annex to repair offer", "Employee private home address: 71 Imaginary Clay Walk",
         "Signed for supplier Glaze Service BV", "@mark"),
    ]
    yield "long", [
        ("Kiln inspection report", "Kite Lantern BV", "Issued 7 May 2025"),
        *((f"Inspection of the {part}", "Surface in good condition.") for part in
          ("door", "vent", "base", "lid", "handle", "flue")),
        ("Totals", "Firebricks: 248"),
        ("Lining intact",), ("Frame secure",), ("Vent clear",),
        ("Execution block", "For Kite Lantern BV", "@mark"),
        ("Cleaning complete",), ("End of inspection report",),
    ]
    for number in range(1, 13):
        pages = [(f"Firing agreement {number:02}", "Signed 2 May 2025",
                  "Parties: Kite Lantern BV and Clay Works BV.",
                  "Article 1. Kite Lantern BV owes Clay Works BV EUR 8,460.",
                  "Kite Lantern BV", "@mark", "Clay Works BV", "@counter")]
        if number == 1:
            for article, subject in enumerate((
                "roof", "vent", "gate", "door", "seal", "drain", "base",
                "handle", "flue", "frame", "floor", "lid", "lining",
            ), 2):
                pages.append((f"Article {article}. Maintenance of the {subject}",
                              f"Clay Works BV shall inspect the {subject} before each firing.",
                              "The operator must record defects and suspend firing until repair.",
                              "Both parties must approve a restart in writing."))
        yield f"batch-{number:02}", pages

    yield "kiln-loan", [
        ("Kiln loan agreement", "Signed 10 June 2025",
         "For Kite Lantern BV", "@mark", "For Glaze Service BV", "@counter"),
        ("Loan papers", "The calibration annex forms part of this agreement.",
         "Glaze Service BV supplied the kiln warranty and weigh ticket separately."),
        ("Returns", "Kite Lantern BV must return the sample to Glaze Service BV on 18 June 2025.",
         "Kite Lantern BV must return the crate to Glaze Service BV on 12 June 2025."),
    ]
    yield "return-receipt", [("Crate return receipt", "12 June 2025",
                             "Glaze Service BV received the crate back from Kite Lantern BV today.",
                             "Kiln loan agreement of 10 June 2025. Crate only.")]
    yield "company-record", [("Kite Lantern BV", "Board record of 2 January 2026",
                              "Dutch besloten vennootschap with its registered office in Delft.",
                              "The company operated a pottery business in Delft throughout 2024 and 2025.",
                              "Both financial years ran from 1 January to 31 December and are closed.",
                              "The most recent closed year is 2025.")]
    for name, title in (("weigh-ticket", "Weigh ticket"), ("packing-slip", "Packing slip")):
        yield name, [(title, "Glaze Service BV to Kite Lantern BV", "Kiln loan of 10 June 2025",
                      "One kiln, gross weight 250 kg.")]

    # Rasterize the same signed page for a different scan with identical signatures.
    yield "rescan", [agreement + ("@counter",)]


def draw_page(page, lines):
    for i, line in enumerate(lines):
        y = 70 + 58 * i
        if line == "@empty":
            page.draw_rect((55, y - 28, 245, y + 6))
        elif line in ("@mark", "@counter"):
            offsets = [0, -25, 4, -12, -3, -17, -8] if line == "@mark" else [-20, 3, -14, 0, -26, 4, -4]
            page.draw_polyline([(60 + j * 13, y + dy) for j, dy in enumerate(offsets)],
                               color=(0, 0, .6), width=2)
        elif line == "@faint":
            page.insert_text((55, y), "Review stamp: 13 May 2025", color=(.86,) * 3)
            page.draw_line((135, y - 5), (151, y - 5), color=(.94,) * 3, width=3)
        else:
            page.insert_text((55, y), line, fontsize=16 if not i else 12)


def raster(name):
    return name in {"scan", "false-layer", "long", "rescan"} or name.startswith("batch-")


def write_keeper_pdf(path, name, pages):
    with pymupdf.open() as pdf:
        for index, lines in enumerate(pages):
            page = pdf.new_page()
            if raster(name):
                with pymupdf.open() as source:
                    draw_page(source.new_page(), lines)
                    page.insert_image(page.rect, pixmap=source[0].get_pixmap())
                if name == "false-layer" and index == 0:
                    page.insert_text((55, 186), "Price EUR 3,460", render_mode=3)
            else:
                draw_page(page, lines)
        pdf.save(path, no_new_id=True, deflate=True)


def keeper_facts(directory, *, writing):
    hashes = {}
    for name, pages in keeper_pages():
        path = directory / f"{name}.pdf"
        if writing:
            write_keeper_pdf(path, name, pages)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        with pymupdf.open(path) as pdf:
            if not pdf.is_pdf or len(pdf) != len(pages) or path.stat().st_size >= 8 * 1024 * 1024:
                raise ValueError(f"{name}: invalid PDF, page count or size")
            for index, (page, lines) in enumerate(zip(pdf, pages)):
                # Compare visible pixels with a clean page without any scanner layer.
                with pymupdf.open() as clean:
                    draw_page(clean.new_page(), lines)
                    if page.get_pixmap().samples != clean[0].get_pixmap().samples:
                        raise ValueError(f"{name}: rendered mismatch on page {index + 1}")
                text = page.get_text().strip()
                if raster(name):
                    hidden = "Price EUR 3,460" if (name, index) == ("false-layer", 0) else ""
                    if text != hidden or not page.get_images():
                        raise ValueError(f"{name}: unexpected scan layer")
                elif any(line not in text for line in lines if not line.startswith("@")):
                    raise ValueError(f"{name}: missing printed text")
    if hashes["duplicate"] != hashes["agreement"] or len(set(hashes.values())) != len(hashes) - 1:
        raise ValueError("unexpected duplicate or counterpart")
    for filename, body in (("cover.txt", COVER), ("note.md", NOTE)):
        path = directory / filename
        if writing:
            path.write_text(body, encoding="utf-8")
        if path.read_text(encoding="utf-8") != body:
            raise ValueError(f"{filename}: changed fixture")
    return {"sha256": hashes, "notice_facts": {
        hashes["notice"]: ["Repair charge dispute notice", "2025-05-12"],
    }}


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
    keeper = keeper_facts(directory, writing=True)
    (directory / "keeper.json").write_text(json.dumps(keeper, indent=2) + "\n", encoding="utf-8")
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
    keeper = json.loads((directory / "keeper.json").read_text(encoding="utf-8"))
    if keeper != keeper_facts(directory, writing=False):
        raise ValueError("keeper facts or hashes differ")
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
