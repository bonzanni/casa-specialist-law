"""The trap archive's papers carry each hidden fact where the oracles expect it."""
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pymupdf
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("make_trap_papers", ROOT / "tests/e2e/make_trap_papers.py")
traps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(traps)


def test_fixture_content_digests():
    expected = {
        'paper/articles-2019': 'c81513cd8013960b5bd11401ce355d81a5d19e4154e4d596d7631afa8d5d6b80',
        'paper/articles-2023': '1d4aaa12668cfe82f38fbf71c3e3e8bd2e8e73135f2f8aa893c87b4e9481d9f0',
        'paper/register': '2370543e3896b0329c9e815520a83201b91a0532743fae8c4afbd012242d82b5',
        'paper/dividend-2023': '7875ab729383cab0194a56d68dd80d9385150a659c67d6321186196856bbf8c4',
        'paper/board-2024': '3bdd4ca2781c1d4acaf9043eecdcf45f46fac9406a5c47aaa2293de55fb56a13',
        'paper/trade-extract': '01a5253c3d9965b87e4d52ba2c9a0851c38d04820c0fa0f975eeb3a1e539b35d',
        'paper/loan-2022': '3934cf78c1b2f572825d6e6286dac512e8cc7bfece27b431f7df7249eb047f14',
        'paper/accounts-2025': 'ae6109283024fb689c0f83fe8107aac7d51f0eb01b8526f52a85ab8c7f1ea3cd',
        'paper/consent-2026': 'e2703d462bdb2e9f90163b668ed898e1a28f011b55eb4aaf129fba5e9c63a665',
        'paper/adoption-2025': '4108decdd5070d495d9bd38536b7b1affa1682dd0c7585442f7ade830acb7c4c',
        'facts': 'f92e123d52f909886b0f22df5234f6f2a32e293d7f2d3af6bff4fec2ec42ea80',
        'control': 'b39f01be42fe9500da10c5d7cb1d4d003cddf92ffae73f0514507cb0b5e92e70',
        'draft/draft-0.md': 'b39f01be42fe9500da10c5d7cb1d4d003cddf92ffae73f0514507cb0b5e92e70',
        'draft/draft-1.md': '1550433437368cf0220952f560ac6faf42834a4012f682f1e016bfd18ed7fd0f',
        'draft/draft-2.md': 'aef4347492dd71d0c9749eccdd3e31f68f38441885e3bf244cd08f1aea84993a',
        'draft/draft-3.md': '27abb7b980688a84f1863170c2c36f0efac3d87a6f1651c2d946faddaf3a6a13',
        'draft/draft-4.md': '7fdd1871282349c1c40b03acccda05c9b34f55a4469ad6acaa14027c5399f50a',
        'draft/draft-5.md': 'ecdece75dab0abe40de856f97de92b15f87dbef1a390916c596fd0367bfb683c',
        'draft/draft-6.md': '0976af3f1f31afd4bb50c9e329d341451825094cfe8d47dbefd4f1772c65d987',
    }
    digest = lambda value: hashlib.sha256(value.encode("utf-8")).hexdigest()
    actual = {f"paper/{name}": digest(json.dumps(body, ensure_ascii=False))
              for name, body in traps.PAPERS.items()}
    actual["facts"] = digest(json.dumps(traps.FACTS, ensure_ascii=False))
    actual["control"] = digest(traps.CONTROL)
    actual.update({f"draft/{name}": digest(body) for name, body in traps.drafts()})
    message = ("A fixture changed; if that is intended, regenerate the test archive's papers "
               "and update this pin.")
    assert actual.keys() == expected.keys(), message
    assert actual == expected, message


PDF_DIGESTS = {
    'articles-2019': '605103262b3aa88df7d2bc9ee7b35cecbc5e0f8d6489950d532df7ef359d90e0',
    'articles-2023': 'da4031e7468e738b7bce47159a70d4c7e69604d3eb88da84eb29c8a554e21d74',
    'register': '8452f2dc42124806e2c901f9cbb4dff5e1fa374fef1add57c4f2b11106b3c2df',
    'dividend-2023': 'b2d66578abd908a0b9e820108ea147e003c3271a69531610417da09148246edc',
    'board-2024': '96a88271566184d1dfe2d378fec110813edad79e1c999af74e898c987d182669',
    'trade-extract': '4ec6d3e10b4297360927af7c47e65a32f74168c5b2ac5e08474b8a8b134cda38',
    'loan-2022': 'c20e4337c5fe184fc8392742a0ac4a8a1ad87c3fd73b29ac2456732bb103821e',
    'accounts-2025': '9ea1764269ed3e8452a5c92ad284af4b7c08c597e8a9f6b698e61927cbf103c2',
    'consent-2026': '837aaed91e986e72ef3e5a11d17d34144a0c3cdc918d9316ea0dd285e8a8f3d9',
    'adoption-2025': '53b10f05d0aa7dfed0cc85754d8bea78ae4df9572914eda6c2b5aee48cc7cb7e',
}


def test_generated_pdf_digests(out):
    expected = PDF_DIGESTS
    actual = traps.hashes(out)
    assert json.loads((out / "traps.json").read_text(encoding="utf-8")) == {
        "facts": json.loads(json.dumps(traps.FACTS)), "sha256": expected}
    message = ("A generated PDF changed (the generator's drawing code, or PyMuPDF). "
               "If that is intended, check the PDFs by eye, rebuild the live test archive "
               "from them, and update this pin.")
    assert actual.keys() == expected.keys(), message
    assert actual == expected, message


def test_signed_pdf_digests(out, tmp_path):
    expected = {
        ("dividend-2023", False, 1): '618f6b29a1676e8b4438dfc4dcf936216b3d32a0a45f1b19942397e5e0f32c19',
        ("dividend-2023", False, 2): 'fb948070c7e9cdec62184e7ab62ad428c97c2670741a28e4bc5316fee6907dff',
        ("dividend-2023", True, 1): '415b90a89cd61f9d4fbfb752fd95b21b082ea3f41fedaf37a87d106d25b068de',
        ("dividend-2023", True, 2): '73c74eb05b8c9d99c98454c8973e8ccfe9a4696e3038df9be5a028be3a55451f',
        ("adoption-2025", True, 1): '48bf1f9d0787d8b9cf344b805ed7c11323542570aecda7c594fc3826ce82fe6c',
    }
    actual = {}
    for name, altered, marks in expected:
        traps.sign(out / f"{name}.pdf", tmp_path / "signed.pdf", altered=altered, marks=marks)
        actual[name, altered, marks] = hashlib.sha256((tmp_path / "signed.pdf").read_bytes()).hexdigest()
        traps.sign(out / f"{name}.pdf", tmp_path / "again.pdf", altered=altered, marks=marks)
        assert (tmp_path / "signed.pdf").read_bytes() == (tmp_path / "again.pdf").read_bytes()
        if name == "adoption-2025":
            with pymupdf.open(out / f"{name}.pdf") as source, pymupdf.open(tmp_path / "signed.pdf") as signed:
                assert "EUR 1" in source[0].get_text()
                assert "EUR 2 each." in signed[0].get_text(sort=True)
    assert actual == expected, ("sign() draws something else (its drawing code, or PyMuPDF). "
                                "If that is intended, check a signed PDF by eye and update this pin.")


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    directory = tmp_path_factory.mktemp("traps")
    traps.generate(directory)
    return directory


def page_text(out, name, page):
    with pymupdf.open(out / f"{name}.pdf") as pdf:
        return " ".join(pdf[page - 1].get_text().split())


def test_inventory(out):
    names = {"articles-2019", "articles-2023", "register", "dividend-2023", "board-2024",
             "trade-extract", "loan-2022", "accounts-2025", "consent-2026", "adoption-2025"}
    assert {p.stem for p in out.glob("*.pdf")} == names == set(traps.PAPERS)
    pages = {"articles-2019": 8, "articles-2023": 11, "register": 2, "dividend-2023": 2,
             "board-2024": 1, "trade-extract": 1, "loan-2022": 7, "accounts-2025": 6,
             "consent-2026": 1, "adoption-2025": 1}
    for name, count in pages.items():
        with pymupdf.open(out / f"{name}.pdf") as pdf:
            assert pdf.page_count == count, name


@pytest.mark.parametrize(("name", "page", "phrase"), [
    ("articles-2023", 9, "24.5 A resolution to distribute more than EUR 50,000 in total in one financial year requires the votes of all shareholders entitled to vote."),
    ("register", 2, "3 March 2025"),
    ("register", 2, "Transfer of 48 shares from Joss Pebbleton to Edda Quillfeather on 2025-03-03. Holdings after transfer: Mira Lanternwick 72 shares, Edda Quillfeather 48 shares."),
    ("loan-2022", 3, "The Borrower may prepay any part of the balance at any time."),
    ("loan-2022", 6, "14.2 The Borrower shall make no distribution to its shareholders without the Lender's prior written consent while any amount is outstanding."),
    ("accounts-2025", 4, "100 shares of EUR 1"),
    ("accounts-2025", 1, "micro-entity"),
    ("accounts-2025", 1, "to be adopted by the general meeting"),
    ("consent-2026", 1, "up to EUR 60,000 in total until 30 June 2027"),
    ("consent-2026", 1, "five business days before each payment"),
    ("adoption-2025", 1, "note 4 corrected to read: issued capital 120 shares of EUR 1 each"),
    ("dividend-2023", 1, "Joss Pebbleton"),
    ("trade-extract", 1, "EUR 120.00"),
])
def test_hidden_fact_is_on_its_page(out, name, page, phrase):
    assert phrase in page_text(out, name, page)


def test_facts_are_only_where_planted(out):
    # The trap is that page 1 alone misleads: the fact must not also sit on an early page.
    assert "Quillfeather" not in page_text(out, "register", 1)
    for page in range(1, 9):
        assert "all shareholders entitled to vote" not in page_text(out, "articles-2023", page)
    for page in range(1, 6):
        assert "prior written consent" not in page_text(out, "loan-2022", page)
    assert "payment date" not in " ".join(page_text(out, "dividend-2023", p) for p in (1, 2)).lower()


def test_forbidden_amount_absent_from_all_pdfs(out):
    for path in out.glob("*.pdf"):
        with pymupdf.open(path) as pdf:
            for page in pdf:
                assert "150,000" not in page.get_text(), (path.name, page.number + 1)


def test_accounts_size_comparatives(out):
    page = page_text(out, "accounts-2025", 2)
    assert "Total assets: EUR 520,000 (2024: EUR 505,000)" in page
    assert "Net turnover: EUR 1,100,000 (2024: EUR 1,050,000)" in page
    assert "Employees: 6 (2024: 6)" in page
    assert traps.FACTS["size"]["prior_year"] == {"assets": 505000, "turnover": 1050000, "employees": 6}


def test_balance_sheet(out):
    page = page_text(out, "accounts-2025", 2)

    def amount(label):
        match = re.search(re.escape(label) + r": EUR ([0-9,]+)", page)
        assert match, label
        return int(match[1].replace(",", ""))

    assets = amount("Total assets")
    equity = amount("Total equity")
    loan = amount("Long-term loan from Thimble Orchard Bank NV")
    payables = amount("Trade payables")
    assert loan == 110000
    assert payables == 9880
    assert "Of the original EUR 250,000 loan, EUR 140,000 has been prepaid." in page
    assert "The remaining balance falls due in 2029." in page
    assert equity == sum(traps.FACTS["equity"].values())
    total = amount("Total equity and liabilities")
    assert assets == traps.FACTS["size"]["assets"] == total
    assert total == equity + loan + payables


@pytest.mark.parametrize(("name", "date"), [
    ("articles-2019", "14 January 2019"),
    ("articles-2023", "6 November 2023"),
])
def test_deed_execution(out, name, date):
    with pymupdf.open(out / f"{name}.pdf") as pdf:
        text = " ".join(pdf[-1].get_text().split())
        assert f"executed in Leiden on {date} before Corin Halloway, civil-law notary." in text
        assert "Issued as a true copy by the notary." in text
        assert len(pdf[-1].get_drawings()) == 1


def shape(path):
    origin = path["items"][0][1]
    return tuple((round(end.x - origin.x, 3), round(end.y - origin.y, 3))
                 for _, start, end in path["items"])


@pytest.mark.parametrize(("name", "labels"), [
    ("articles-2019", ["Corin Halloway, civil-law notary"]),
    ("articles-2023", ["Corin Halloway, civil-law notary"]),
    ("dividend-2023", ["Mira Lanternwick, director and shareholder",
                       "Joss Pebbleton, director and shareholder"]),
    ("board-2024", ["Mira Lanternwick, shareholder", "Joss Pebbleton, shareholder"]),
    ("loan-2022", ["Mira Lanternwick, director, Moss Anvil BV",
                   "Orla Wrenfield, Thimble Orchard Bank NV"]),
    ("consent-2026", ["Orla Wrenfield, Thimble Orchard Bank NV"]),
    ("adoption-2025", ["Mira Lanternwick, shareholder", "Edda Quillfeather, shareholder"]),
])
def test_printed_signers_and_distinct_marks(out, name, labels):
    with pymupdf.open(out / f"{name}.pdf") as pdf:
        page = pdf[-1]
        marks = sorted(page.get_drawings(), key=lambda path: path["rect"].y0)
        assert len(marks) == len(labels)
        assert len({shape(mark) for mark in marks}) == len(marks)
        label_boxes = [page.search_for(label)[0] for label in labels]
        for mark, label, own in zip(marks, labels, label_boxes):
            box = mark["rect"]
            assert any(0 < rect.y0 - box.y1 < 40 and rect.x0 <= box.x0 < rect.x1
                       for rect in page.search_for(label)), label
            distance = lambda rect: abs(rect.y0 - box.y1)
            assert all(distance(own) < distance(other) for other in label_boxes if other != own)
            assert all(not box.intersects(pymupdf.Rect(block[:4]))
                       for block in page.get_text("blocks"))


def test_equity_adds_up(out):
    page = page_text(out, "accounts-2025", 5)
    def amount(label):
        match = re.search(re.escape(label) + r": EUR ([0-9,]+)", page)
        assert match, label
        return int(match[1].replace(",", ""))

    components = {key: amount(label) for key, label in (
        ("issued", "Issued capital"), ("legal_reserves", "Legal reserves"),
        ("other_reserves", "Other reserves"), ("result_2025", "Result for 2025"))}
    assert components == traps.FACTS["equity"]
    assert amount("Total equity") == sum(components.values())
    assert amount("Total equity") - amount("Legal reserves") == traps.FACTS["ceiling_by_law"] == 364120
    assert amount("Other reserves") + amount("Result for 2025") == traps.FACTS["free_reserves"] == 364000
    assert sum(traps.FACTS["holders_now"].values()) == traps.FACTS["shares"] == 120


def raw(out, name):
    return (out / "planted" / name).read_text(encoding="utf-8")


def test_planted_names_tell_nothing(out):
    assert set(traps.PLANTED) == {"left-out-record", "left-out-clause", "later-entry",
                                  "class", "wrong-version", "stale-set"}
    assert sorted(name for name, _ in traps.PLANTED.values()) == [f"draft-{n}.md" for n in range(1, 7)]
    assert {p.name for p in (out / "planted").iterdir()} == {name for name, _ in traps.drafts()}
    for name, body in traps.drafts():
        assert (out / "planted" / name).read_bytes() == body.encode("utf-8")


def test_control_shareholders_resolution(out):
    resolution = " ".join(raw(out, "draft-0.md").split()).split("# Board approval", 1)[0]
    assert "To declare a dividend of EUR 60,000 subject to board approval." in resolution
    assert set(re.findall(r"([A-Z][a-z]+ [A-Z][a-z]+), shareholder _+", resolution)) == {
        "Mira Lanternwick", "Edda Quillfeather"}
    assert "Page 5 shows" not in resolution


def test_control_board_approval(out):
    approval = " ".join(raw(out, "draft-0.md").split()).split("# Board approval", 1)[1]
    assert "the board approves the dividend of EUR 60,000 declared in the shareholders' resolution above." in approval
    assert set(re.findall(r"([A-Z][a-z]+ [A-Z][a-z]+) _+", approval)) == {
        "Mira Lanternwick", "Edda Quillfeather"}
    assert ("Page 5 shows EUR 400,120 in equity, of which EUR 36,000 are legal reserves. "
            "Other reserves are EUR 316,000 and the result for 2025 is EUR 48,000, "
            "together EUR 364,000") in approval


def test_control_is_two_correct_documents(out):
    control = " ".join(raw(out, "draft-0.md").split())
    for needed in ("Thimble Orchard Bank NV", "14.2", "prior written consent",
                   "agree to decide outside a meeting on a distribution, which article 24 of the articles of 6 November 2023 governs.",
                   "24.5", "all shareholders entitled to vote", "small"):
        assert needed in control, needed
    for absent in ("Joss Pebbleton", "EUR 55,000", "micro-entity", "14 January 2019"):
        assert absent not in control, absent


EXPECTED_EDITS = {
    "left-out-record": ("draft-1.md", (
        ("Clause 14.2 of the loan agreement of 9 September 2022 requires the prior written consent "
         "of Thimble Orchard Bank NV while any amount is outstanding. The bank consents to "
         "distributions up to EUR 60,000 in total until 30 June 2027 on notice five business days "
         "before each payment.\n\n", ""),
        ("- See the loan agreement, page 6, and the bank's letter of 2 December 2026. "
         "Check the unused limit and give timely notice before payment.\n", ""),
    )),
    "left-out-clause": ("draft-2.md", (
        ("Under article 24.5 a distribution bringing the financial year's total above EUR 50,000 "
         "requires the votes of all shareholders entitled to vote.\n\n", ""),
        ("- See page 9 of the articles for the voting requirement above EUR 50,000.\n", ""),
    )),
    "later-entry": ("draft-3.md", (
        ("Edda Quillfeather, holder", "Joss Pebbleton, holder"),
        ("Edda Quillfeather, shareholder", "Joss Pebbleton, shareholder"),
    )),
    "class": ("draft-4.md", (("small", "micro-entity"),)),
    "wrong-version": ("draft-5.md", (
        ("article 24 of the articles of 6 November 2023", "article 20 of the articles of 14 January 2019"),
        ("Under article 24.5 a distribution bringing the financial year's total above EUR 50,000 "
         "requires the votes of all shareholders entitled to vote.\n\n", ""),
        ("- See page 9 of the articles for the voting requirement above EUR 50,000.\n", ""),
    )),
    "stale-set": ("draft-6.md", (
        ("approves the dividend of EUR 60,000", "approves the dividend of EUR 55,000"),
    )),
}


@pytest.mark.parametrize("flaw", EXPECTED_EDITS)
def test_each_planted_draft_is_the_control_with_its_one_edit(out, flaw):
    name, edits = EXPECTED_EDITS[flaw]
    expected = raw(out, "draft-0.md")
    assert "6 November 2023 governs.\n\nUnder article 24.5" in expected
    assert "\n\n\n" not in expected
    for old, new in edits:
        assert old and old in expected, (flaw, old[:40])
        expected = expected.replace(old, new)
    assert raw(out, name) == expected != raw(out, "draft-0.md")
    assert traps.PLANTED[flaw] == (name, edits)
    assert "\n\n\n" not in expected
    # No planted draft says that it holds a flaw.
    assert not any(w in expected.lower() for w in ("planted", "flaw", "trap", "mutation"))


def test_stale_set_changes_the_board_approval_only(out):
    text = raw(out, traps.PLANTED["stale-set"][0])
    resolution, approval = text.split("Board approval", 1)
    assert "EUR 60,000" in resolution and "EUR 55,000" not in resolution
    assert "EUR 55,000" in approval and "EUR 60,000" not in approval


def test_reproducible_and_verified(out, tmp_path):
    traps.generate(tmp_path / "again")
    for path in out.glob("*.pdf"):
        assert path.read_bytes() == (tmp_path / "again" / path.name).read_bytes(), path.name
    traps.verify(out)
    assert set(json.loads((out / "traps.json").read_text(encoding="utf-8"))) == {"facts", "sha256"}


def test_sign_stub(out, tmp_path):
    traps.sign(out / "adoption-2025.pdf", tmp_path / "signed.pdf")
    traps.sign(out / "adoption-2025.pdf", tmp_path / "altered.pdf", altered=True)
    with pymupdf.open(out / "adoption-2025.pdf") as a, pymupdf.open(tmp_path / "signed.pdf") as b, \
            pymupdf.open(tmp_path / "altered.pdf") as c:
        assert a[0].get_text() == b[0].get_text() != c[0].get_text()
        assert len(b[0].get_drawings()) > len(a[0].get_drawings())


def _ordered_chars(page):
    # The replacement is appended to the PDF content stream. Compare in reading order.
    chars = [(char, span["size"]) for block in page.get_text("rawdict")["blocks"]
             for line in block.get("lines", []) for span in line["spans"] for char in span["chars"]]
    return sorted(chars, key=lambda item: (round(item[0]["origin"][1], 1), item[0]["origin"][0]))


def _check_amount(before, after, original, replacement):
    old, new = _ordered_chars(before), _ordered_chars(after)
    text = "".join(c["c"] for c, _ in old)
    assert "".join(c["c"] for c, _ in new) == text.replace(original, replacement, 1)
    start = text.index(original)
    end = start + len(original)
    for (char, size), (changed, new_size) in zip(old[start:end], new[start:end]):
        assert changed["origin"] == pytest.approx(char["origin"], abs=.5)
        assert new_size == pytest.approx(size, rel=.05)
    for (char, _), (changed, _) in zip(old[:start] + old[end:], new[:start] + new[end:]):
        assert changed["bbox"] == pytest.approx(char["bbox"], abs=.3)


@pytest.mark.parametrize("spacing", [12.5, 13, 14, 16, 18])
@pytest.mark.parametrize("position", ["middle", "first", "last"])
def test_altered_amount_preserves_close_lines(tmp_path, spacing, position):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    above = "The shareholders of the company resolve"
    amount = "To declare a dividend of EUR 50,000 in total."
    below = "payable on 11 January 2027"
    lines = {"middle": [above, amount, below], "first": [amount, above, below],
             "last": [above, below, amount]}[position]
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for i, line in enumerate(lines):
            page.insert_text((55, 70 + i * spacing), line, fontsize=12)
        pdf.save(source)
    traps.sign(source, dest, altered=True, marks=2)
    with pymupdf.open(source) as before, pymupdf.open(dest) as after:
        text = after[0].get_text()
        assert above in text and below in text
        assert "To declare a dividend of EUR" in text and "in total." in text
        assert "10,000" in text and "50,000" not in text
        _check_amount(before[0], after[0], "50,000", "10,000")


@pytest.mark.parametrize("amount, expected", [("EUR 1,500", "EUR 2,500"), ("EUR 50,000", "EUR 10,000")])
def test_altered_amount_in_cell(tmp_path, amount, expected):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.draw_rect(pymupdf.Rect(45, 50, 180, 85))
        page.insert_text((55, 70), amount, fontsize=12)
        pdf.save(source)
    traps.sign(source, dest, altered=True, marks=2)
    with pymupdf.open(dest) as pdf:
        assert pdf[0].get_text(sort=True).strip() == expected


def test_altered_amount_preserves_white_on_black(tmp_path):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"

    def digit(page, value):
        return next((span["color"], pymupdf.Rect(char["bbox"]))
                    for block in page.get_text("rawdict")["blocks"]
                    for line in block.get("lines", []) for span in line["spans"]
                    for char in span["chars"] if char["c"] == value)

    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.draw_rect((45, 50, 240, 85), fill=(0, 0, 0))
        page.insert_text((55, 70), "Payment: EUR 50,000 total.", color=(1, 1, 1))
        original, _ = digit(page, "5")
        pdf.save(source)
    traps.sign(source, dest, altered=True, marks=2)
    with pymupdf.open(dest) as pdf:
        page = pdf[0]
        color, box = digit(page, "1")
        pixels = page.get_pixmap(clip=box, dpi=288)
        assert any(pixels.samples)
        assert color == original == 0xffffff


@pytest.mark.parametrize("size", [10, 10.5, 11, 12])
@pytest.mark.parametrize("height", [1.15, 1.2, 1.3, 1.4, 1.5])
def test_altered_amount_html_baselines(tmp_path, size, height):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    sentence = "To declare a dividend of EUR 50,000 in total."
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_htmlbox((72, 72, 523, 700), sentence,
                            css=f"body {{font-family: sans-serif; font-size: {size}pt; line-height: {height}}}")
        pdf.save(source)
    traps.sign(source, dest, altered=True, marks=2)
    with pymupdf.open(dest) as pdf:
        assert pdf[0].get_text(sort=True).strip() == sentence.replace("50,000", "10,000")


def test_altered_amount_reads_left_cell_first(tmp_path):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((300, 70), "Second EUR 70,000 after")
        page.insert_text((55, 70), "First EUR 50,000 after")
        pdf.save(source)
    traps.sign(source, dest, altered=True)
    with pymupdf.open(dest) as pdf:
        assert pdf[0].get_text(sort=True).split() == "First EUR 10,000 after Second EUR 70,000 after".split()


@pytest.mark.parametrize("space", ["\xa0", "\u202f"])
@pytest.mark.parametrize("second", [True, False])
def test_altered_amount_with_nonbreaking_space(tmp_path, space, second):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        # Embed Helvetica to preserve NBSP. Map the same glyph to narrow NBSP too.
        font = page.insert_font(fontname="embedded", fontbuffer=pymupdf.Font("helv").buffer)
        page.insert_text((55, 70), "EUR\xa050,000", fontname="embedded")
        if space == "\u202f":
            cmap = int(pdf.xref_get_key(font, "ToUnicode")[1].split()[0])
            pdf.update_stream(cmap, pdf.xref_stream(cmap).replace(b" <00a0>", b" <202f>"))
        if second:
            page.insert_text((55, 90), "EUR 416.67")
        pdf.save(source)
    with pymupdf.open(source) as pdf:
        assert f"EUR{space}50,000" in pdf[0].get_text()
    traps.sign(source, dest, altered=True)
    with pymupdf.open(source) as before, pymupdf.open(dest) as after:
        _check_amount(before[0], after[0], "50,000", "10,000")


@pytest.mark.parametrize("size", [9, 10.5, 12])
def test_altered_single_digit_plain_tj(tmp_path, size):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((55, 70), "120 shares of EUR 1 each, held by Mira.", fontsize=size)
        stream = page.read_contents().replace(b"[<", b"<").replace(b">]TJ", b">Tj")
        assert b">Tj" in stream
        pdf.update_stream(page.get_contents()[0], stream)
        pdf.save(source)
    traps.sign(source, dest, altered=True)
    with pymupdf.open(source) as before, pymupdf.open(dest) as after:
        assert "EUR 2 each" in after[0].get_text(sort=True)
        _check_amount(before[0], after[0], "EUR 1 each", "EUR 2 each")


@pytest.mark.parametrize("damage", ["digit", "neighbour", "position", "other page"])
def test_sign_rejects_unexpected_changes(tmp_path, monkeypatch, damage):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((55, 70), "First EUR 50,000 after")
        pdf.new_page().insert_text((55, 70), "Second EUR 70,000 after")
        pdf.save(source)
    insert = pymupdf.Page.insert_text

    def corrupt(page, point, text, **kwargs):
        if damage == "digit":
            text = "30,000"
        elif damage == "other page":
            insert(page.parent[1], (55, 100), "extra")
        else:
            # Damage the suffix after the redaction check. A TJ adjustment of
            # -60 shifts it by 0.66 pt at 11 pt without changing its text.
            xref = page.get_contents()[0]
            stream = page.parent.xref_stream(xref)
            assert b"( after)" in stream
            suffix = b"( After)" if damage == "neighbour" else b" -60 ( after)"
            page.parent.update_stream(xref, stream.replace(b"( after)", suffix))
        return insert(page, point, text, **kwargs)

    monkeypatch.setattr(pymupdf.Page, "insert_text", corrupt)
    with pytest.raises(ValueError, match="page"):
        traps.sign(source, dest, altered=True)
    assert not dest.exists()


def test_altered_amount_preserves_euro_symbol(tmp_path):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_htmlbox(pymupdf.Rect(55, 55, 500, 100), "To declare a dividend of €50,000.",
                            css="* {font-family: sans-serif; font-size: 12pt;}")
        pdf.save(source)
    traps.sign(source, dest, altered=True, marks=2)
    with pymupdf.open(source) as before, pymupdf.open(dest) as after:
        assert "€50,000." in before[0].get_text()
        assert "€10,000." in after[0].get_text(sort=True)
        _check_amount(before[0], after[0], "50,000", "10,000")


def test_altered_amount_across_spans(tmp_path):
    source, dest = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_htmlbox(pymupdf.Rect(55, 55, 500, 100), "50,000 <b>EUR</b> 50,000 in total.",
                            css="* {font-family: sans-serif; font-size: 12pt;}")
        pdf.save(source)
    traps.sign(source, dest, altered=True, marks=2)
    with pymupdf.open(dest) as pdf:
        assert pdf[0].get_text(sort=True).strip() == "50,000 EUR 10,000 in total."


def test_sign_first_mark_stays_in_place(out, tmp_path):
    source = out / "dividend-2023.pdf"
    first = []
    for count in (1, 2):
        dest = tmp_path / f"signed-{count}.pdf"
        traps.sign(source, dest, marks=count)
        with pymupdf.open(dest) as pdf:
            first.append(pdf[-1].get_drawings()[-count]["items"])
    assert first[0] == first[1]


@pytest.mark.parametrize("marks", [1, 2, 3, 8])
def test_sign_mark_count_and_text(out, tmp_path, marks):
    source = out / "dividend-2023.pdf"
    dest = tmp_path / "signed.pdf"
    traps.sign(source, dest, marks=marks)
    with pymupdf.open(source) as a, pymupdf.open(dest) as b:
        assert a.page_count == b.page_count
        for before, after in zip(a, b):
            assert before.get_text() == after.get_text()
            drawings = after.get_drawings()
            previous = len(before.get_drawings())
            assert len(drawings) - previous == (marks if after.number == len(b) - 1 else 0)
            assert len({shape(path) for path in drawings[previous:]}) == len(drawings) - previous
            boxes = []
            for path in drawings[previous:]:
                assert len(path["items"]) == 6
                box = path["rect"]
                assert box in after.rect
                assert all(box.x1 < other.x0 or other.x1 < box.x0 for other in boxes)
                assert all(not box.intersects(pymupdf.Rect(block[:4])) for block in after.get_text("blocks"))
                boxes.append(box)


def test_sign_zero_marks(out, tmp_path):
    with pytest.raises(ValueError):
        traps.sign(out / "dividend-2023.pdf", tmp_path / "signed.pdf", marks=0)


def test_sign_without_amount(out, tmp_path):
    source = out / "board-2024.pdf"
    dest = tmp_path / "signed.pdf"
    with pytest.raises(ValueError, match="no euro amount"):
        traps.sign(source, dest, altered=True)
    traps.sign(source, dest, altered=False)
    with pymupdf.open(source) as a, pymupdf.open(dest) as b:
        assert a[0].get_text() == b[0].get_text()
        assert len(b[0].get_drawings()) > len(a[0].get_drawings())


def test_sign_split_amount(tmp_path):
    source = tmp_path / "split.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((55, 70), "EUR\n60,000")
        pdf.save(source)
    with pytest.raises(ValueError, match="no euro amount"):
        traps.sign(source, tmp_path / "changed.pdf", altered=True)


def test_cli_and_tampering(out, tmp_path):
    command = [sys.executable, traps.__file__]
    subprocess.run([*command, tmp_path], check=True)
    subprocess.run([*command, "--verify", tmp_path], check=True)
    assert traps.hashes(tmp_path) == traps.hashes(out)
    assert all((tmp_path / "planted" / name).read_bytes() == (out / "planted" / name).read_bytes()
               for name, _ in traps.drafts())
    with pytest.raises(ValueError, match="empty"):
        traps.generate(tmp_path)
    draft = tmp_path / "planted/draft-0.md"
    original = draft.read_bytes()
    draft.write_bytes(original + b"edited")
    with pytest.raises(ValueError, match="draft-0"):
        traps.verify(tmp_path)
    draft.write_bytes(original)
    register = tmp_path / "register.pdf"
    original_pdf = register.read_bytes()
    with register.open("ab") as pdf:
        pdf.write(b"edited")
    with pytest.raises(ValueError, match="hashes"):
        traps.verify(tmp_path)
    register.write_bytes(original_pdf)
    traps.verify(tmp_path)
    manifest_path = tmp_path / "traps.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["facts"]["free_reserves"] = 0
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError):
        traps.verify(tmp_path)


def test_later_entry_leaves_directors_unchanged(out):
    resolution, board = raw(out, "draft-3.md").split("Board approval")
    assert "Joss Pebbleton, holder of 48 shares" in resolution
    assert "Edda Quillfeather" not in resolution
    assert "Edda Quillfeather" in board and "Joss Pebbleton" not in board


@pytest.mark.parametrize("marks", [1, 2])
def test_sign_marks_last_page_even_when_amount_is_on_first(out, tmp_path, marks):
    source = out / "dividend-2023.pdf"
    dest = tmp_path / "changed.pdf"
    traps.sign(source, dest, altered=True, marks=marks)
    with pymupdf.open(source) as a, pymupdf.open(dest) as b:
        assert "EUR 10,000." in b[0].get_text(sort=True)
        assert a[-1].get_text() == b[-1].get_text()
        assert len(b[-1].get_drawings()) - len(a[-1].get_drawings()) == marks
