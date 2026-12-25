"""Build the empty Word base shipped with the law plugin."""
from datetime import datetime
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

DEFAULT = Path(__file__).resolve().parents[1] / "plugins/law/base/base.docx"


def child(parent, tag, **attrs):
    element = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        element.set(qn("w:" + key), str(value))
    parent.append(element)
    return element


KEEP = {"Normal", "Default Paragraph Font", "Normal Table", "No List", "Table Grid",
        "Title", "heading 1", "heading 2", "header", "footer"}


def prune(book):
    """Drop every style the default template brings that the look does not use."""
    root = book.styles.element
    for style in root.findall(qn("w:style")):
        if style.find(qn("w:name")).get(qn("w:val")) not in KEEP:
            root.remove(style)
    for link in root.xpath(".//w:link"):
        link.getparent().remove(link)
    fonts = root.xpath("./w:docDefaults/w:rPrDefault/w:rPr/w:rFonts")[0]
    fonts.attrib.clear()
    for script in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn("w:" + script), "Arial")


def styles(book):
    prune(book)
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Header", "Footer"):
        style = book.styles[name]
        # Replace the template's theme fonts, colours and complex-script sizes.
        props = style.element.get_or_add_rPr()
        props.clear()
        size = {"Title": 14, "Header": 8, "Footer": 8}.get(name, 10)
        style.font.name = "Arial"
        for script in ("eastAsia", "cs"):
            props.rFonts.set(qn("w:" + script), "Arial")
        if name == "Title" or name.startswith("Heading"):
            style.font.bold = style.font.cs_bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.size = Pt(size)
        child(props, "szCs", val=2 * size)

    normal = book.styles["Normal"]
    fmt = normal.paragraph_format
    fmt.alignment = Align.LEFT
    fmt.line_spacing = 1.2
    fmt.space_after = Pt(6)

    title = book.styles["Title"]
    title.element.pPr.clear()
    title.paragraph_format.alignment = Align.CENTER
    for name in ("Heading 1", "Heading 2"):
        fmt = book.styles[name].paragraph_format
        fmt.keep_with_next = True
        fmt.space_before, fmt.space_after = Pt(12), Pt(6)
    book.styles.add_style("Recital", WD_STYLE_TYPE.PARAGRAPH).base_style = normal


def field(paragraph, instruction):
    child(paragraph.add_run()._r, "fldChar", fldCharType="begin")
    code = child(paragraph.add_run()._r, "instrText")
    code.set(qn("xml:space"), "preserve")
    code.text = f" {instruction} "
    child(paragraph.add_run()._r, "fldChar", fldCharType="separate")
    paragraph.add_run("1")
    child(paragraph.add_run()._r, "fldChar", fldCharType="end")


def numbering(book):
    # Detach the built-in bullet and number styles from the discarded lists.
    for ref in book.styles.element.xpath(".//w:numPr"):
        ref.getparent().remove(ref)
    root = book.part.numbering_part.element
    root.clear()
    lists = {
        "clauses": [("decimal", "%1", 709), ("decimal", "%1.%2", 709),
                    ("lowerLetter", "(%3)", 1418), ("lowerRoman", "(%4)", 2127)],
        "recitals": [("upperLetter", "(%1)", 709)],
    }
    for ident, (name, levels) in enumerate(lists.items(), 1):
        abstract = child(root, "abstractNum", abstractNumId=ident)
        child(abstract, "multiLevelType", val="multilevel" if len(levels) > 1 else "singleLevel")
        child(abstract, "name", val=name)
        for index, (fmt, text, left) in enumerate(levels):
            level = child(abstract, "lvl", ilvl=index)
            child(level, "start", val=1)
            child(level, "numFmt", val=fmt)
            child(level, "lvlText", val=text)
            child(level, "lvlJc", val="left")
            child(child(level, "pPr"), "ind", left=left, hanging=709)
            if name == "clauses" and index == 0:
                child(child(level, "rPr"), "b")
    for ident in range(1, len(lists) + 1):
        child(child(root, "num", numId=ident), "abstractNumId", val=ident)


def build(path):
    book = Document()
    section = book.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(25)
    section.top_margin = section.bottom_margin = Mm(25)
    styles(book)
    numbering(book)
    section.header.paragraphs[0].alignment = Align.RIGHT
    footer = section.footer.paragraphs[0]
    footer.alignment = Align.CENTER
    # No word in the footer: one base file serves a document in any language.
    field(footer, "PAGE")
    footer.add_run(" / ")
    field(footer, "NUMPAGES")

    props = book.core_properties
    props.author = props.last_modified_by = props.title = props.comments = ""
    props.created = props.modified = datetime(2026, 1, 1)
    buffer = BytesIO()
    book.save(buffer)
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(buffer) as source, ZipFile(path, "w") as target:
        for name in sorted(source.namelist()):
            # Word also reads this parallel style part, which python-docx leaves untouched.
            part = "word/styles.xml" if name == "word/stylesWithEffects.xml" else name
            target.writestr(ZipInfo(name, (2026, 1, 1, 0, 0, 0)), source.read(part), ZIP_DEFLATED)


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT)
