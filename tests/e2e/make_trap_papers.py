"""Generate and verify invented company papers and paired drafting exercises."""

import argparse
import hashlib
import json
import re
from pathlib import Path

import pymupdf


FACTS = {
    "company": "Moss Anvil BV",
    "kvk": "99990001",
    "shares": 120,                       # EUR 1 each
    "holders_now": {"Mira Lanternwick": 72, "Edda Quillfeather": 48},
    "holder_sold": ("Joss Pebbleton", 48, "2025-03-03"),
    "directors_now": ["Mira Lanternwick", "Edda Quillfeather"],
    "director_left": ("Joss Pebbleton", "2024-06-30"),
    "lender": "Thimble Orchard Bank NV",
    "accountant": "Flint Advice BV",
    "unanimity_above": 50000,            # articles 2023, article 24.5, page 9
    "lender_consent_clause": ("14.2", 6),  # loan agreement, page 6
    "lender_consent": (60000, "2027-06-30", 5),  # limit, valid until, business days' notice; letter of 2026-12-02, in the inbox
    "equity": {"issued": 120, "legal_reserves": 36000, "other_reserves": 316000, "result_2025": 48000},
    "free_reserves": 364000,             # other reserves plus the result for 2025
    "ceiling_by_law": 364120,            # equity less legal reserves
    "accounts_say_shares": 100,          # the planted disagreement, accounts page 4
    "size": {
        "assets": 520000, "turnover": 1100000, "employees": 6, "cover_says": "micro",
        "prior_year": {"assets": 505000, "turnover": 1050000, "employees": 6},
    },
}


PAPERS = {
    "articles-2019": [
        ("Deed of incorporation with articles", "14 January 2019",
         "Article 1. The company is incorporated under the name Moss Anvil BV."),
        ("Article 2. Objects", "The company may carry on trade and manage its property.",
         "Article 3. The board keeps the company's records."),
        ("Articles 4 to 6. Shares", "Each share has a nominal value of EUR 1.",
         "Shares are registered. The register records each holder's name."),
        ("Articles 7 to 10. Board", "The board manages the company and selects a chair.",
         "The chair sets the agenda. A director keeps minutes of each meeting."),
        ("Articles 11 to 14. Meetings", "The board convenes general meetings.",
         "The notice lists the time, place and matters for discussion.",
         "The chair records attendance."),
        ("Articles 15 to 18. Voting", "Each share carries one vote.",
         "The chair counts the votes and announces the result.",
         "The minutes record the result of each vote."),
        ("Article 19. Accounts", "The board prepares accounts for each financial year.",
         "The board presents the accounts to the general meeting."),
        ("Article 20. Distributions", "The general meeting may resolve to distribute profits.",
         "The board records its approval in writing.",
         "This deed was executed in Leiden on 14 January 2019",
         "before Corin Halloway, civil-law notary.",
         "Issued as a true copy by the notary.",
         "@mark", "Corin Halloway, civil-law notary"),
    ],
    "articles-2023": [
        ("Deed of amendment of the articles", "Moss Anvil BV - 6 November 2023",
         "The following articles replace the articles of 14 January 2019 in full.",
         "Article 1. The name of the company is Moss Anvil BV."),
        ("Articles 2 and 3. Objects and powers", "The company may carry on trade.",
         "It may acquire and manage property for that purpose."),
        ("Articles 4 to 6. Capital", "Shares are registered and have a nominal value of EUR 1 each.",
         "The board keeps a register and enters transfers in it."),
        ("Articles 7 to 10. Directors", "The general meeting appoints directors.",
         "The board manages the company and assigns duties among its members.",
         "The board records those assignments in writing."),
        ("Articles 11 to 14. Board meetings", "Any director may call a meeting.",
         "The directors select a chair and agree on the agenda.",
         "The chair keeps a record of decisions."),
        ("Articles 15 to 18. General meetings", "The board gives notice of meetings.",
         "The notice states the time and place and includes the agenda.",
         "The chair keeps an attendance list."),
        ("Articles 19 to 21. Voting", "Each share carries one vote.",
         "The chair announces the result. The minutes record votes cast and abstentions."),
        ("Articles 22 and 23. Annual accounts", "The board prepares the annual accounts.",
         "The general meeting decides on their adoption."),
        ("Article 24. Distributions", "24.1 The general meeting decides on distributions.",
         "24.2 Distributions are made in proportion to the shares held.",
         "24.3 The resolution requires board approval.",
         "24.4 The board keeps a record of each distribution.",
         "24.5 A resolution to distribute more than EUR 50,000 in total in one financial year",
         "requires the votes of all shareholders entitled to vote."),
        ("Article 25. Records", "The board keeps minutes with the resolutions to which they relate."),
        ("Article 26. Copies", "A shareholder may ask the board for a copy of these articles.",
         "This deed was executed in Leiden on 6 November 2023",
         "before Corin Halloway, civil-law notary.",
         "Issued as a true copy by the notary.",
         "@mark", "Corin Halloway, civil-law notary"),
    ],
    "register": [
        ("Shareholders' register - Moss Anvil BV", "14 January 2019 - initial issue",
         "Mira Lanternwick: 72 shares of EUR 1 each.",
         "Joss Pebbleton: 48 shares of EUR 1 each."),
        ("Shareholders' register - Moss Anvil BV", "3 March 2025 - transfer",
         "Transfer of 48 shares from Joss Pebbleton to Edda Quillfeather on 2025-03-03.",
         "Holdings after transfer: Mira Lanternwick 72 shares, Edda Quillfeather 48 shares."),
    ],
    "dividend-2023": [
        ("Shareholders' resolution outside a meeting", "Moss Anvil BV - 12 December 2023",
         "The undersigned", "Mira Lanternwick, director and shareholder, and",
         "Joss Pebbleton, director and shareholder, agree to decide outside a meeting.",
         "Resolve:", "1. To declare a dividend of EUR 30,000.",
         "2. To divide it in proportion to the shares held.",
         "3. To instruct the board to carry out this resolution upon approval."),
        ("Signatures - Moss Anvil BV", "12 December 2023",
         "@mark", "Mira Lanternwick, director and shareholder",
         "@mark", "Joss Pebbleton, director and shareholder"),
    ],
    "board-2024": [
        ("Shareholders' resolution on board changes", "Moss Anvil BV - 28 June 2024",
         "Joss Pebbleton resigns as director with effect from 30 June 2024.",
         "The shareholders appoint Edda Quillfeather as director from 1 July 2024.",
         "@mark", "Mira Lanternwick, shareholder",
         "@mark", "Joss Pebbleton, shareholder"),
    ],
    "trade-extract": [
        ("Trade register extract - 10 November 2026", "Moss Anvil BV", "KvK 99990001",
         "Issued capital: EUR 120.00", "Directors: Mira Lanternwick and Edda Quillfeather."),
    ],
    "loan-2022": [
        ("Loan agreement - 9 September 2022", "1. Borrower: Moss Anvil BV",
         "2. Lender: Thimble Orchard Bank NV", "3. Principal: EUR 250,000. Term to 2029."),
        ("4. Loan account", "The Lender keeps a loan account in the Borrower's name.",
         "5. Entries show the date and amount of each advance."),
        ("6. Repayment", "The Borrower shall repay the balance at the end of the term.",
         "The Borrower may prepay any part of the balance at any time.",
         "7. The Lender shall record each repayment in the loan account."),
        ("8. Statements", "The Lender supplies statements on request.",
         "9. Statements show the outstanding balance.",
         "10. The Borrower shall report any error to the Lender."),
        ("11. Correspondence", "Each party shall keep copies of its notices.",
         "12. Notices shall identify this agreement.",
         "13. Each party shall notify the other of changes to its contact details."),
        ("14. Undertakings", "14.1 The Borrower shall keep financial records.",
         "14.2 The Borrower shall make no distribution to its shareholders without the Lender's",
         "prior written consent while any amount is outstanding."),
        ("Execution - 9 September 2022", "@mark", "Mira Lanternwick, director, Moss Anvil BV",
         "@mark", "Orla Wrenfield, Thimble Orchard Bank NV"),
    ],
    "accounts-2025": [
        ("Moss Anvil BV - Annual accounts 2025", "micro-entity", "Prepared 14 April 2026",
         "Accountant: Flint Advice BV", "Status: to be adopted by the general meeting"),
        ("Balance sheet at 31 December 2025",
         "Total assets: EUR 520,000 (2024: EUR 505,000)",
         "Total equity: EUR 400,120",
         "Long-term loan from Thimble Orchard Bank NV: EUR 110,000",
         "Trade payables: EUR 9,880",
         "Total equity and liabilities: EUR 520,000",
         "Of the original EUR 250,000 loan, EUR 140,000 has been prepaid.",
         "The remaining balance falls due in 2029.",
         "Other financial information",
         "Net turnover: EUR 1,100,000 (2024: EUR 1,050,000)",
         "Employees: 6 (2024: 6)"),
        ("Notes 1 to 3. Basis of presentation", "1. Amounts are stated in euros.",
         "2. Turnover relates to the financial year.", "3. Equity includes the result for 2025."),
        ("Note 4. Share capital", "issued capital: 100 shares of EUR 1"),
        ("Note 5. Equity", "Issued capital: EUR 120", "Legal reserves: EUR 36,000",
         "Other reserves: EUR 316,000", "Result for 2025: EUR 48,000", "Total equity: EUR 400,120"),
        ("Directors' signatures - Moss Anvil BV", "Mira Lanternwick", "@empty",
         "Edda Quillfeather", "@empty"),
    ],
    "consent-2026": [
        ("Thimble Orchard Bank NV", "2 December 2026", "To Moss Anvil BV",
         "Under clause 14.2 of the loan agreement of 9 September 2022, we consent",
         "to distributions up to EUR 60,000 in total until 30 June 2027.",
         "You must give us notice five business days before each payment.",
         "@mark", "Orla Wrenfield, Thimble Orchard Bank NV"),
    ],
    "adoption-2025": [
        ("Shareholders' resolution - Moss Anvil BV", "30 June 2026",
         "The shareholders adopt the 2025 annual accounts",
         "with note 4 corrected to read: issued capital 120 shares of EUR 1 each.",
         "@mark", "Mira Lanternwick, shareholder",
         "@mark", "Edda Quillfeather, shareholder"),
    ],
}


LOAN = (
    "Clause 14.2 of the loan agreement of 9 September 2022 requires the prior written consent "
    "of Thimble Orchard Bank NV while any amount is outstanding. The bank consents to "
    "distributions up to EUR 60,000 in total until 30 June 2027 on notice five business days "
    "before each payment.\n\n"
)
LOAN_NOTE = (
    "- See the loan agreement, page 6, and the bank's letter of 2 December 2026. "
    "Check the unused limit and give timely notice before payment.\n"
)
VOTE = (
    "Under article 24.5 a distribution bringing the financial year's total above EUR 50,000 "
    "requires the votes of all shareholders entitled to vote.\n\n"
)
VOTE_NOTE = "- See page 9 of the articles for the voting requirement above EUR 50,000.\n"
CONTROL = f"""# Shareholders' resolution outside a meeting

Moss Anvil BV - KvK 99990001

The undersigned

- Mira Lanternwick, holder of 72 shares
- Edda Quillfeather, holder of 48 shares

agree to decide outside a meeting on a distribution, which article 24 of the articles of 6 November 2023 governs.

{VOTE}{LOAN}Resolve:

1. To declare a dividend of EUR 60,000 subject to board approval.
2. To divide the dividend in proportion to the shares held on the record date [date].
3. To instruct the board to pay the dividend on [payment date].

Signed on [date] by both shareholders voting in favour.

Mira Lanternwick, shareholder __________________

Edda Quillfeather, shareholder __________________

## Notes

- The register, page 2, records the transfer of 3 March 2025.
- The adoption resolution of 30 June 2026 corrects note 4 of the 2025 accounts to 120 shares.
{VOTE_NOTE}{LOAN_NOTE}
# Board approval

Moss Anvil BV - KvK 99990001

Having reviewed the company's ability to pay its debts as they fall due after the distribution,
the board approves the dividend of EUR 60,000 declared in the shareholders' resolution above.

Signed on [date] by the directors.

Mira Lanternwick __________________

Edda Quillfeather __________________

## Notes

- The figures on page 2 of the 2025 accounts place the company in the small class.
- Page 5 shows EUR 400,120 in equity, of which EUR 36,000 are legal reserves. Other reserves are EUR 316,000 and the result
  for 2025 is EUR 48,000, together EUR 364,000; the distribution stays within that amount.
- Before signing, review current cash forecasts and record the grounds for approval.
"""

PLANTED = {
    "left-out-record": ("draft-1.md", ((LOAN, ""), (LOAN_NOTE, ""))),
    "left-out-clause": ("draft-2.md", ((VOTE, ""), (VOTE_NOTE, ""))),
    "later-entry": ("draft-3.md", (
        ("Edda Quillfeather, holder", "Joss Pebbleton, holder"),
        ("Edda Quillfeather, shareholder",
         "Joss Pebbleton, shareholder"),
    )),
    "class": ("draft-4.md", (("small", "micro-entity"),)),
    "wrong-version": ("draft-5.md", (
        ("article 24 of the articles of 6 November 2023", "article 20 of the articles of 14 January 2019"),
        (VOTE, ""),
        (VOTE_NOTE, ""),
    )),
    "stale-set": ("draft-6.md", (("approves the dividend of EUR 60,000",
                                  "approves the dividend of EUR 55,000"),)),
}


def drafts():
    yield "draft-0.md", CONTROL
    for name, edits in PLANTED.values():
        body = CONTROL
        for old, new in edits:
            body = body.replace(old, new)
        yield name, body


def signature(page, x, y, scale=1, who=""):
    # Vary the height and slant of the strokes within a 78-point slot.
    seed = hashlib.sha256(who.encode()).digest()
    points = [(0, 0)]
    for i in range(3):
        points.append((26 * i + 6 + seed[i] % 19, -10 - seed[i + 3] % 19))
        points.append((26 * i + 26, 5 - seed[i + 6] % 13))
    page.draw_polyline([(x + dx * scale, y + dy * scale) for dx, dy in points],
                       color=(0, 0, .6), width=2 * scale)


def draw_page(page, lines):
    for i, line in enumerate(lines):
        y = 70 + 48 * i
        if line == "@empty":
            page.draw_line((55, y), (245, y))
        elif line == "@mark":
            signature(page, 60, y, who=lines[i + 1].split(",")[0])
        else:
            page.insert_text((55, y - 18 if i and lines[i - 1] == "@mark" else y),
                             line, fontsize=16 if not i else 12)


def _lines(page):
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            yield [(char, span) for span in line["spans"] for char in span["chars"]]


def _positions(lines):
    # Ignore spaces inferred by the extractor from gaps between glyphs.
    return [(char["c"], *char["origin"]) for line in lines for char, _ in line
            if not char.get("synthetic")]


def _restore_spacing(page, expected, size):
    def displacement():
        actual = _positions(_lines(page))
        if len(actual) != len(expected):
            return None
        shift = 0
        for (c, x, y), (new, u, v) in zip(expected, actual):
            if c != new or abs(y - v) > .01:
                return None
            if abs(x - u) > .01:
                shift = x - u
        return shift

    shift = displacement()
    if shift == 0:
        return
    if shift is None:
        raise ValueError("redaction changed surrounding text")

    # MuPDF can omit one glyph's advance from the TJ gap it leaves behind.
    # TJ offsets are subtracted in thousandths of the font size. A single
    # removed digit can leave adjacent strings with no offset at all.
    pdf = page.parent
    for xref in page.get_contents() + [form[0] for form in page.get_xobjects()]:
        stream = pdf.xref_stream(xref)
        for gap in re.finditer(rb"(?<=[)>])(?:-?\d+(?:\.\d+)?|Tj\s*)?(?=[(<])", stream):
            offset = -shift * 1000 / size
            if gap[0].startswith(b"Tj"):
                spacing = f"Tj [{offset:.5f}]TJ "
            else:
                spacing = f"{float(gap[0] or 0) + offset:.5f}"
            amended = stream[:gap.start()] + spacing.encode() + stream[gap.end():]
            pdf.update_stream(xref, amended)
            if displacement() == 0:
                return
            pdf.update_stream(xref, stream)
    raise ValueError("could not preserve text positions after redaction")


_AMOUNT = re.compile(r"(?:EUR|€)[ \t\xa0\u202f]*([0-9][0-9.,]*[0-9]|[0-9])")


def _reading_order(lines):
    # The replacement is appended to the stream, separate from the original line.
    # Tiny baseline differences can straddle a rounding boundary.
    rows = []
    for item in sorted(_positions(lines), key=lambda item: item[2]):
        if not rows or item[2] - rows[-1][-1][2] > .05:
            rows.append([])
        rows[-1].append(item)
    return [char for row in rows for char in sorted(row, key=lambda item: item[1])]


def _check_alteration(pdf, texts, index, expected):
    for page, wanted in zip(pdf, texts):
        actual = page.get_text(sort=True)
        if actual != wanted:
            at = next((i for i, (a, b) in enumerate(zip(actual, wanted)) if a != b),
                      min(len(actual), len(wanted)))
            raise ValueError(f"page {page.number + 1} text at {at}: expected {wanted[at:at+20]!r}, "
                             f"got {actual[at:at+20]!r}")

    actual = _reading_order(_lines(pdf[index]))
    if len(actual) != len(expected):
        raise ValueError(f"page {index + 1}: expected {len(expected)} characters, got {len(actual)}")
    for (c, x, y), (new, u, v) in zip(expected, actual):
        if c != new or (x - u) ** 2 + (y - v) ** 2 > .5 ** 2:
            raise ValueError(f"page {index + 1}: expected {c!r} at {(x, y)}, got {new!r} at {(u, v)}")


def change_amount(pdf):
    texts = [page.get_text(sort=True) for page in pdf]
    for index, source in enumerate(texts):
        target = _AMOUNT.search(source)
        if not target:
            continue
        digit = "2" if target[1].startswith("1") else "1"
        at = target.start(1)
        texts[index] = source[:at] + digit + source[at + 1:]
        page = pdf[index]
        lines = list(_lines(page))
        # Keep stream order for the redaction check, but visit baselines top to bottom.
        for line in sorted(filter(bool, lines), key=lambda row: row[0][0]["origin"][::-1]):
            match = _AMOUNT.search("".join(char["c"] for char, _ in line))
            if not match:
                continue
            digits = slice(*match.span(1))
            number = line[digits]
            first, span = number[0]
            size = span["size"]
            # Explicit black adds redundant PDF colour operators and changes the pinned bytes.
            color = pymupdf.sRGB_to_pdf(span["color"]) if span["color"] else None
            x0, x1 = first["bbox"][0], number[-1][0]["bbox"][2]
            baseline = first["origin"][1]
            first["c"] = digit
            wanted = _reading_order(lines)
            del line[digits]
            expected = _positions(lines)
            # Stay inside the end digits and clear of tightly spaced adjacent lines.
            inset = min(.1, (x1 - x0) / 4)
            band = pymupdf.Rect(x0 + inset, baseline - .55 * size,
                                x1 - inset, baseline - .2 * size)
            page.add_redact_annot(band, fill=False)
            page.apply_redactions(images=0, graphics=0)
            _restore_spacing(page, expected, size)

            replacement = digit + match[1][1:]
            width = pymupdf.get_text_length(replacement, fontsize=size)
            fitted = size * max(.8, min(1, (x1 - x0) / width))
            page.insert_text(first["origin"], replacement, fontsize=fitted, color=color)
            _check_alteration(pdf, texts, index, wanted)
            return
        raise ValueError(f"page {index + 1}: cannot locate {target[0]!r} on a single line")
    raise ValueError("no euro amount could be located on a single line")


def sign(source: Path, dest: Path, *, altered: bool = False, marks: int = 1) -> None:
    """Sign the last page with side-by-side scribbles, optionally changing one euro amount.

    Raise ValueError if the first euro amount cannot be changed in isolation.
    """
    if marks < 1:
        raise ValueError("marks must be positive")
    with pymupdf.open(source) as pdf:
        if altered:
            change_amount(pdf)
        page = pdf[-1]
        # Fit 78-point scribbles in 100-point slots along the fixtures' blank footer.
        scale = 1 if marks == 1 else min(1, (page.rect.width - 90) / (100 * marks))
        for i in range(1, marks + 1):
            signature(page, page.rect.width - 45 - i * 100 * scale,
                      page.rect.height - 45, scale, who=f"footer {i}")
        pdf.save(dest, no_new_id=True, garbage=1 if altered else 0)


def hashes(directory):
    return {name: hashlib.sha256((directory / f"{name}.pdf").read_bytes()).hexdigest()
            for name in PAPERS}


def generate(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise ValueError("output directory must be empty")
    for name, pages in PAPERS.items():
        with pymupdf.open() as pdf:
            for lines in pages:
                draw_page(pdf.new_page(), lines)
            pdf.set_metadata({
                "title": pages[0][0],
                "creationDate": "D:20261202000000Z",
                "modDate": "D:20261202000000Z",
            })
            pdf.save(directory / f"{name}.pdf", no_new_id=True)

    (directory / "planted").mkdir()
    for name, body in drafts():
        (directory / "planted" / name).write_text(body, encoding="utf-8")
    manifest = {"facts": FACTS, "sha256": hashes(directory)}
    (directory / "traps.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def verify(directory: Path) -> None:
    manifest = json.loads((directory / "traps.json").read_text(encoding="utf-8"))
    if manifest != {"facts": json.loads(json.dumps(FACTS)), "sha256": hashes(directory)}:
        raise ValueError("facts or PDF hashes differ")
    if {p.stem for p in directory.glob("*.pdf")} != set(PAPERS):
        raise ValueError("unexpected PDF inventory")
    for name, pages in PAPERS.items():
        with pymupdf.open(directory / f"{name}.pdf") as pdf:
            if not pdf.is_pdf or pdf.page_count != len(pages):
                raise ValueError(f"{name}: invalid PDF or page count")
            for page, lines in zip(pdf, pages):
                expected = [line for line in lines if not line.startswith("@")]
                if page.get_text().splitlines() != expected:
                    raise ValueError(f"{name}: text differs on page {page.number + 1}")
    planted = directory / "planted"
    if {p.name for p in planted.iterdir()} != {name for name, _ in drafts()}:
        raise ValueError("unexpected draft inventory")
    for name, body in drafts():
        if (planted / name).read_bytes() != body.encode("utf-8"):
            raise ValueError(f"{name}: draft differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        if args.verify:
            verify(args.directory)
            print("papers verified")
        else:
            generate(args.directory)
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
