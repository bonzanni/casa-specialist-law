"""Read one BWB toestand in document order."""
from dataclasses import dataclass
from datetime import date
import hashlib
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from lawcore.reasons import reason

class ParseError(Exception):
    pass


ALWAYS_IDENTIFIED: frozenset[str] = frozenset(
    "artikel enig-artikel aanhef intitule citeertitel boek deel titeldeel hoofdstuk "
    "afdeling paragraaf sub-paragraaf structuurtekst bijlage verdrag verdragtekst "
    "wetsluiting regeling-sluiting circulaire.aanhef circulaire.divisie circulaire-sluiting wetgeving".split()
)
THROUGH = frozenset(
    "nadruk ovl unl aanhaling afk cit dfn dossierref extref extref-groep intref "
    "intref-groep indexterm redactie tekstcorrectie".split()
)
_OMIT = {"meta-data", "intitule", "citeertitel"}
_PATH = "bwb-ng-variabel-deel"


def _start_date(value: str) -> date:
    # xs:date can include a timezone after the calendar day.
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:Z|[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00))?", value):
        raise ParseError("invalid inwerking")
    try:
        day = date.fromisoformat(value[:10])
    except ValueError as exc:
        raise ParseError("invalid inwerking") from exc
    if day.isoformat() != value[:10]:
        raise ParseError("invalid inwerking")
    return day


def standing(status: str, in_force_from: str, on: date) -> str:
    if status == "nogniet" and in_force_from and _start_date(in_force_from) <= on:
        return "started"
    return status


@dataclass(frozen=True)
class Unit:
    stam_id: str
    path: str
    kind: str
    label: str
    number: str
    heading: str
    status: str
    in_force_from: str
    text: str
    images: tuple[str, ...] = ()
    inside: str = ""


@dataclass(frozen=True)
class OutlineRow:
    path: str
    depth: int
    label: str
    heading: str
    stam_id: str | None


@dataclass(frozen=True)
class Parsed:
    bwb_id: str
    version_date: str
    title: str
    units: list[Unit]
    outline: list[OutlineRow]
    status_conflicts: int = 0


def parser_revision() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]


def _columns(parent):
    names = {}
    n = 0
    for spec in parent.findall("colspec"):
        n = int(spec.get("colnum", n + 1))
        if spec.get("colname"):
            names[spec.get("colname")] = n - 1
    return names


def _place(group, sections, values):
    width = int(group.attrib["cols"])
    names = _columns(group)
    spans = {s.attrib["spanname"]: s for s in group.findall("spanspec")}
    for section in sections:
        columns = names | _columns(section)
        rows = section.findall("row")
        grid = [[None] * width for row in rows]
        for i, row in enumerate(rows):
            cursor = 0
            for entry in row:
                if entry.tag != "entry" or entry.find(".//table") is not None:
                    raise ValueError
                spec = spans[entry.attrib["spanname"]] if "spanname" in entry.attrib else entry
                if "namest" in spec.attrib or "nameend" in spec.attrib:
                    first = columns[spec.attrib["namest"]]
                    last = columns[spec.attrib["nameend"]]
                elif "colname" in spec.attrib:
                    first = last = columns[spec.attrib["colname"]]
                else:
                    first = last = grid[i].index(None, cursor)
                bottom = i + int(entry.get("morerows", 0))
                if not (0 <= first <= last < width and i <= bottom < len(rows)):
                    raise ValueError
                for r in range(i, bottom + 1):
                    for c in range(first, last + 1):
                        if grid[r][c] is not None:
                            raise ValueError
                        grid[r][c] = "(as above)" if r > i else "(as left)"
                grid[i][first] = values[entry]
                cursor = last + 1
        for line in grid:
            yield " | ".join(cell or "" for cell in line)


def _table(group, cell):
    sections = [s for tag in ("thead", "tbody", "tfoot") for s in group.findall(tag)]
    rows = [row for section in sections for row in section.findall("row")]
    # Render once, in source order, even when placement fails partway through.
    values = {entry: cell(entry) for section in group if section in sections
              for row in section.findall("row") for entry in row}
    try:
        return list(_place(group, sections, values))
    except (ValueError, KeyError):
        warning = "[table: the positions of its cells could not be determined; they are listed row by row]"
        return [warning] + [" | ".join(values[e] for e in row) for row in rows]


def _collapse(text):
    return " ".join(text.split())


# XML cannot contain these controls. Source newlines remain ordinary whitespace.
_BREAK = "\x01"
_JOIN = "\x02"
_OWN_LINE = "\x03"


class _Renderer:
    def __init__(self, nested):
        self.nested = nested
        self.images = []

    def contents(self, e, flat=False, *, omit_notes=False):
        parts = [e.text or ""]
        for child in e:
            if child in self.nested:
                parts.append(" ")
                for unit in self.nested[child]:
                    parts.append(f"{_OWN_LINE}[a provision of its own stands here: stam {unit.get('stam-id')}]{_BREAK}")
            elif omit_notes and child.tag in ("noot", "nootref"):
                pass
            elif (child.tag in _OMIT or (child.tag == "kop" and e.get("stam-id"))
                  or (e.tag == "noot" and child.tag == "noot.nr")):
                parts.append(" ")
            else:
                parts.append(self.element(child, flat, omit_notes))
            parts.append(child.tail or "")
        return "".join(parts)

    def element(self, e, flat, omit_notes):
        tag = e.tag
        line = " " if flat else _OWN_LINE
        if tag == "illustratie":
            name = e.attrib["naam"]
            self.images.append(name)
            alt = _collapse(e.get("alt", ""))
            suffix = ": " + alt if alt else ""
            return f"{line}[afbeelding {name}{suffix}]{line}"
        if tag == "omissie":
            return " [...] "
        if tag == "nootref":
            return f" [noot {e.get('refid')}] "
        if tag == "noot":
            nr = _collapse(e.findtext("noot.nr", ""))
            return f" [noot {nr}: {self.inline(e)}] "
        if tag == "tgroup" and not flat:
            return line + line.join(_table(e, self.inline)) + line
        body = self.contents(e, flat or tag == "kop", omit_notes=omit_notes)
        if tag in THROUGH:
            return body
        if tag in ("sup", "inf"):
            return ("^" if tag == "sup" else "_") + "{" + body.strip() + "}"
        if tag in ("lidnr", "li.nr"):
            number = body.strip()
            if tag == "lidnr" and number and not number.endswith("."):
                number += "."
            return " " + number + (" " if flat else _JOIN)
        if tag in ("lid", "li") and not flat:
            body = re.sub(r"\x02[\s\x01]*", " ", body)
        if tag in ("kop", "tussenkop"):
            return line + body + line
        boundary = _BREAK if not flat and tag in ("lid", "li", "al") else " "
        return boundary + body + boundary

    def inline(self, e, *, omit_notes=False):
        return _collapse(self.contents(e, True, omit_notes=omit_notes))

    def text(self, e):
        raw = self.contents(e).replace(_JOIN, " ")
        return "\n".join(filter(None, map(_collapse, raw.replace(_OWN_LINE, _BREAK).split(_BREAK))))


def _heading(e, owner):
    if owner is None:
        return e.tag, "", ""
    kop = owner.find("kop")
    render = _Renderer({})
    label = _collapse(" ".join(render.inline(c) for c in kop if c.tag in ("label", "nr")))
    label = label or _collapse(owner.get("label", "")) or e.tag
    nr = kop.find("nr")
    number = render.inline(nr, omit_notes=True) if nr is not None else label.partition(" ")[2]
    heading = " — ".join(render.inline(c) for c in kop if c.tag in ("titel", "subtitel"))
    return label, number, heading


def _bare_heading(kop):
    def inline(e):
        return all(child.tag in THROUGH | {"sup", "inf"}
                   and not (child.tail or "").strip() and inline(child) for child in e)

    return (not (kop.text or "").strip()
            and all(child.tag in ("label", "nr", "titel", "subtitel")
                    and not (child.tail or "").strip() and inline(child) for child in kop))


def _classify(law):
    """Map each identified subtree to the first units reached on each branch."""
    nested = {}
    status_conflicts = 0

    def visit(e, parent, excluded=False):
        nonlocal status_conflicts
        status = e.get("status")
        if "inwerking" in e.attrib:
            _start_date(e.attrib["inwerking"])
        if e is not law:
            if e.get("stam-id"):
                if not e.get(_PATH):
                    raise ParseError("provision without a path")
                parent_status = parent.get("status")
                if parent_status in ("vervallen", "nogniet") and status != parent_status:
                    status_conflicts += 1
            elif e.tag in ALWAYS_IDENTIFIED and parent is law:
                raise ParseError("provision without an identity")
            elif status in ("goed", "nogniet", "vervallen"):
                raise ParseError("status without an identity")
        identified = e is law or bool(e.get("stam-id"))
        ancestor = e if identified else parent
        if excluded or e.tag in _OMIT:
            # Identity checks apply even to material omitted from unit text.
            for child in e:
                visit(child, ancestor, True)
            return False, []
        own = bool((e.text or "").strip()) or e.tag in ("illustratie", "omissie", "nootref")
        below = []
        for child in e:
            own |= bool((child.tail or "").strip())
            if child.tag == "kop" and not identified and not _bare_heading(child):
                own = True
            content, units = visit(child, ancestor, child.tag == "kop")
            own |= content
            if (identified and e is not law and units and not child.get("stam-id")
                    and child.tag not in ("wettekst", "vrije-tekst")):
                own = True
            below.extend(units)
        if not identified:
            return own, below
        if e is law:
            if own:
                raise ParseError("text outside any provision")
            if not e.get("stam-id"):
                raise ParseError("provision without an identity")
        elif own:
            if not status:
                raise ParseError("provision without a status")
            below = [e]
        nested[e] = below
        return False, below

    visit(law, None)
    return nested, status_conflicts


def parse_toestand(data: bytes, *, bwb_id: str | None = None, version_date: str | None = None, label: str | None = None) -> Parsed:
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, LookupError, ValueError) as exc:
        raise ParseError(reason(exc)) from exc
    identifier = root.get("bwb-id")
    start = root.get("inwerkingtreding")
    law = root.find("wetgeving")
    if root.tag != "toestand" or not identifier or not start or law is None:
        raise ParseError("incomplete or foreign document")
    if (bwb_id is not None and bwb_id != identifier) or (version_date is not None and version_date != start):
        raise ParseError("another document")
    if label is not None:
        match = re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2})_([0-9]+)", label)
        if not match or not root.get("bwb-ng-vast-deel", "").endswith(f"/{identifier}/{match[1]}/{match[2]}"):
            raise ParseError("another document")

    nested, status_conflicts = _classify(law)
    units = []
    outline = []

    def collect(e, owner, depth, inside):
        if e.tag in _OMIT:
            return
        has_kop = e.find("kop") is not None
        if has_kop and e.get("stam-id"):
            owner = e
        is_unit = nested.get(e) == [e]
        if e.get(_PATH) and (has_kop or is_unit):
            label, number, heading = _heading(e, e if has_kop else owner)
            stam = e.get("stam-id") if is_unit else None
            outline.append(OutlineRow(e.get(_PATH), depth, label, heading, stam))
            depth += 1
            if is_unit:
                renderer = _Renderer(nested)
                text = renderer.text(e)
                if inside:
                    text = f"[this provision stands inside another one: stam {inside}]\n" + text
                units.append(Unit(stam, e.get(_PATH), e.tag, label, number, heading,
                                  e.get("status"), e.get("inwerking", ""), text,
                                  tuple(renderer.images), inside))
                inside = stam
        for child in e:
            collect(child, owner, depth, inside)

    collect(law, None, 0, "")
    title = ""
    for tag in ("citeertitel", "intitule"):
        element = law.find(tag)
        if element is not None:
            title = _Renderer({}).inline(element)
            if title:
                break
    return Parsed(identifier, start, title, units, outline, status_conflicts)
