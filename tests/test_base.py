from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml.ns import qn
from docx.shared import Pt
from lxml import etree
import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "plugins/law/base/base.docx"
NS = {"w": qn("w:t")[1:-2]}


@pytest.fixture(scope="module")
def book():
    return Document(BASE)


def test_empty_a4(book):
    section, = book.sections
    assert (section.page_width.twips, section.page_height.twips) == (11906, 16838)
    for side in ("left", "right", "top", "bottom"):
        assert getattr(section, side + "_margin").twips == 1417
    assert not book.element.xpath("//w:titlePg")
    assert not book.settings.element.xpath(".//w:evenAndOddHeaders")
    assert not book.element.body.xpath(".//w:t")
    assert len(book.paragraphs) <= 1 and not book.tables


@pytest.mark.parametrize("name,size", [("Normal", 10), ("Title", 14), ("Heading 1", 10), ("Heading 2", 10)])
def test_fonts(book, name, size):
    style = book.styles[name]
    props = style.element.rPr
    assert dict(props.rFonts.attrib) == {qn("w:" + k): "Arial" for k in ("ascii", "hAnsi", "eastAsia", "cs")}
    assert dict(props.color.attrib) == {qn("w:val"): "000000"}
    assert style.font.size == Pt(size)
    assert props.find(qn("w:szCs")).get(qn("w:val")) == str(2 * size)
    if name != "Normal":
        assert style.font.bold and style.font.cs_bold


def test_paragraph_styles(book):
    fmt = book.styles["Normal"].paragraph_format
    assert (fmt.line_spacing, fmt.space_after, fmt.alignment) == (1.2, Pt(6), Align.LEFT)
    title = book.styles["Title"]
    assert title.paragraph_format.alignment == Align.CENTER
    assert not title.font.all_caps and not title.font.small_caps
    assert not title.element.xpath(".//w:pBdr")
    for name in ("Heading 1", "Heading 2"):
        fmt = book.styles[name].paragraph_format
        assert fmt.keep_with_next
        assert (fmt.space_before, fmt.space_after) == (Pt(12), Pt(6))
    recital = book.styles["Recital"]
    assert recital.type == WD_STYLE_TYPE.PARAGRAPH
    assert recital.base_style.name == "Normal"
    assert [node.tag for node in recital.element] == [qn("w:name"), qn("w:basedOn")]


def test_only_the_styles_of_the_look_and_no_theme_formatting(book):
    root = book.styles.element
    names = sorted(s.find(qn("w:name")).get(qn("w:val")) for s in root.findall(qn("w:style")))
    assert names == ["Default Paragraph Font", "No List", "Normal", "Normal Table", "Recital", "Table Grid",
                     "Title", "footer", "header", "heading 1", "heading 2"]
    ids = {s.get(qn("w:styleId")) for s in root.findall(qn("w:style"))}
    for ref in root.xpath(".//w:basedOn | .//w:next | .//w:link"):
        assert ref.get(qn("w:val")) in ids
    assert not root.xpath(".//w:style//@w:asciiTheme | .//w:style//@w:themeColor | .//w:docDefaults//@w:asciiTheme")
    with ZipFile(BASE) as package:
        assert package.read("word/stylesWithEffects.xml") == package.read("word/styles.xml")


def test_header_and_footer(book):
    section = book.sections[0]
    header, = section.header.paragraphs
    footer, = section.footer.paragraphs
    assert header.text == "" and header.alignment == Align.RIGHT
    assert footer.alignment == Align.CENTER
    for p in (header, footer):
        assert p.style.font.size == Pt(8)
        assert all(run.font.size in (None, Pt(8)) for run in p.runs)
    nodes = footer._p.xpath("./w:r/*[not(self::w:rPr)]")
    assert [(etree.QName(n).localname, n.get(qn("w:fldCharType"), n.text)) for n in nodes] == [
        ("fldChar", "begin"), ("instrText", " PAGE "), ("fldChar", "separate"),
        ("t", "1"), ("fldChar", "end"), ("t", " / "), ("fldChar", "begin"),
        ("instrText", " NUMPAGES "), ("fldChar", "separate"), ("t", "1"), ("fldChar", "end"),
    ]


def test_lists_and_references():
    with ZipFile(BASE) as package:
        root = etree.fromstring(package.read("word/numbering.xml"))
        assert [etree.QName(n).localname for n in root] == ["abstractNum"] * 2 + ["num"] * 2
        abstracts = {n.get(qn("w:abstractNumId")): n for n in root[:2]}
        nums = {n.get(qn("w:numId")): n[0].get(qn("w:val")) for n in root[2:]}
        assert len(nums) == len(abstracts) == 2 and set(nums.values()) == set(abstracts)
        lists = {}
        for abstract in abstracts.values():
            kind, name, *levels = abstract
            assert kind.tag == qn("w:multiLevelType") and name.tag == qn("w:name")
            rows = []
            for index, level in enumerate(levels):
                assert level.tag == qn("w:lvl") and level.get(qn("w:ilvl")) == str(index)
                assert level.find("w:start", NS).get(qn("w:val")) == "1"
                indent = level.find("w:pPr/w:ind", NS)
                assert indent.get(qn("w:hanging")) == "709"
                rows.append((level.find("w:numFmt", NS).get(qn("w:val")),
                             level.find("w:lvlText", NS).get(qn("w:val")),
                             int(indent.get(qn("w:left"))), level.find("w:rPr/w:b", NS) is not None))
            lists[name.get(qn("w:val"))] = kind.get(qn("w:val")), rows
        assert lists == {
            "clauses": ("multilevel", [("decimal", "%1", 709, True), ("decimal", "%1.%2", 709, False),
                                       ("lowerLetter", "(%3)", 1418, False), ("lowerRoman", "(%4)", 2127, False)]),
            "recitals": ("singleLevel", [("upperLetter", "(%1)", 709, False)]),
        }
        for part in package.namelist():
            if part.startswith("word/") and part.endswith(".xml"):
                for ref in etree.fromstring(package.read(part)).iter(qn("w:numId")):
                    assert ref.get(qn("w:val")) in nums, part


def test_neutral_properties_and_reproducible_build(book, tmp_path):
    props = book.core_properties
    assert props.author == props.last_modified_by == props.title == ""
    assert props.created == props.modified
    assert props.created.isoformat() == "2026-01-01T00:00:00+00:00"
    output = tmp_path / "rebuilt.docx"
    subprocess.run([sys.executable, ROOT / "scripts/build_base.py", output], check=True)
    assert output.read_bytes() == BASE.read_bytes()
