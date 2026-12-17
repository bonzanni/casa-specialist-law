import re
import xml.etree.ElementTree as ET

# tests/helpers.py   (written without bwbxml: it is the second reading the accounting compares with)
FILLER = r"\(as (?:above|left)\)"       # the cell the renderer writes where a cell above or to the left reaches; it goes with one separator
ADDED = (r"\[afbeelding [^\]]+\]|\[table: [^\]]+\]|" + FILLER + r"[^\S\n]*\|[^\S\n]*|[^\S\n]*\|[^\S\n]*" + FILLER + "|" + FILLER +
         r"|\[a provision of its own stands here: stam \d+\]|\[this provision stands inside another one: stam \d+\]")      # what the renderer writes on its own
def squeezed(s):
    """s without its whitespace, and the places in it where whitespace stood."""
    out, cuts, k = [], set(), 0
    for part in re.split(r"(\s+)", s.strip()):
        if part.isspace(): cuts.add(k)
        else: out.append(part); k += len(part)
    return "".join(out), cuts
def keeps(got, want):
    """True when got holds, in order, every character of want and has whitespace wherever want has it."""
    (g, g_cuts), (w, w_cuts) = squeezed(got), squeezed(want)
    return g == w and w_cuts <= g_cuts                   # a rendering may add whitespace (lines, cells); it may not lose any
def unaccounted(p, path):
    """The stam-ids whose text in p does not keep the text the file at path holds for them."""
    source = own_text_by_stam(path); units = {u.stam_id: u.text for u in p.units}
    return sorted(k for k in set(source) | set(units) if not keeps(re.sub(ADDED, "", units.get(k, "")), source.get(k, "")))
def misplaced(text, rows):
    """How many of the rows, taken in order, have no line of their own in text that holds each of their cells in the column that cell names."""
    lines = [[c.strip() for c in line.split("|")] for line in text.splitlines()]; start = missing = 0
    for cols, cells in rows:             # each row takes the first fitting line after the one the row before it took
        fit = next((n for n in range(start, len(lines)) if len(lines[n]) == cols
                    and all(keeps(re.sub(r"\[afbeelding [^\]]+\]", "", lines[n][i]), want) for i, want in cells.items())), None)
        if fit is None: missing += 1
        else: start = fit + 1
    return missing
def misread(p, path):
    """Everything p gives differently from a second reading of the file at path, as (what, stam-id or path) pairs."""
    units = {u.stam_id: u for u in p.units}; rows = {r.path: r for r in p.outline}; images = images_by_stam(path)
    held = lambda r, kop: keeps(r.label + " " + r.heading, kop) or keeps(r.heading, kop)      # the second when the label is not from the kop
    source = elements(path); known = {k: rest for k, *rest in source}
    out = [("order", "")] if [u.stam_id for u in p.units] != [k for k, *_ in source if k in units] else []      # the units stand in the order of the file
    out += [("identity", u.stam_id) for u in p.units if known.get(u.stam_id) != [u.path, u.kind, u.status, u.in_force_from]]
    out += [("text", k) for k in unaccounted(p, path)]
    out += [("heading", k) for k, kop in kop_texts(path).items() if not held(rows[k], kop)]
    for k, (kop, nr) in heading_by_stam(path).items():           # every unit against the kop it takes its heading from, its own or an enclosing one
        if k in units and not held(units[k], kop): out.append(("heading", k))
        if k in units and nr is not None and units[k].number != nr: out.append(("number", k))
    for k in sorted(set(units) | set(images)):
        got = units[k].images if k in units else (); named = tuple(re.findall(r"\[afbeelding ([^\]:]+)", units[k].text)) if k in units else ()
        if not got == named == images.get(k, ()): out.append(("images", k))
    out += [("table", k) for k, named_rows in cells_by_stam(path).items() if misplaced(units[k].text if k in units else "", named_rows)]
    return out


def _law(path):
    return ET.parse(path).find("wetgeving")


def _identified(path):
    law = _law(path)
    return (e for e in law.iter() if e is not law and e.get("stam-id"))


def elements(path):
    return [(e.get("stam-id"), e.get("bwb-ng-variabel-deel"), e.tag,
             e.get("status"), e.get("inwerking", "")) for e in _identified(path)]


def _source(e, *, heading=False, number=False):
    """Keep the original whitespace, including tails of omitted subtrees."""
    parts = [e.text or ""]
    seen_entry = False
    for child in e:
        tag = child.tag
        if (child.get("stam-id") or tag in ("meta-data", "intitule", "citeertitel")
                or (tag == "kop" and e.get("stam-id"))
                or (number and tag in ("noot", "nootref"))
                or (tag == "noot.nr" and e.tag == "noot")):
            parts.append(child.tail or "")
            continue
        value = _source(child, number=number)
        if tag == "lidnr":
            value = value.strip()
            if value and not value.endswith("."):
                value += "."
        elif tag in ("sup", "inf"):
            value = ("^" if tag == "sup" else "_") + "{" + value.strip() + "}"
        elif tag == "noot":
            nr = child.findtext("noot.nr", "").strip()
            value = f"[noot {nr}: {value.strip()}]"
        elif tag == "nootref":
            value = f"[noot {child.get('refid')}]"
        elif tag == "omissie":
            value = "[...]"
        elif heading and tag == "subtitel":
            value = " — " + value
        elif tag == "entry" and e.tag == "row":
            if seen_entry:
                parts.append(" | ")
            seen_entry = True
        parts.extend((value, child.tail or ""))
    return "".join(parts)


def own_text_by_stam(path):
    return {e.get("stam-id"): _source(e) for e in _identified(path)
            if e.tag not in ("intitule", "citeertitel")}


def kop_texts(path):
    return {e.get("bwb-ng-variabel-deel"): _source(e.find("kop"), heading=True)
            for e in _law(path).iter() if e.get("bwb-ng-variabel-deel") and e.find("kop") is not None}


def heading_by_stam(path):
    result = {}

    def walk(e, heading):
        kop = e.find("kop")
        if kop is not None:
            nr = kop.find("nr")
            number = None if nr is None else " ".join(_source(nr, number=True).split())
            heading = _source(kop, heading=True), number
        if heading and e.get("stam-id"):
            result[e.get("stam-id")] = heading
        for child in e:
            walk(child, heading)

    walk(_law(path), None)
    return result


def _owned(e, tag):
    for child in e:
        if child.get("stam-id") or child.tag == "meta-data":
            continue
        if child.tag == tag:
            yield child
        yield from _owned(child, tag)


def images_by_stam(path):
    result = {}
    for e in _identified(path):
        names = tuple(i.get("naam") for i in _owned(e, "illustratie"))
        if names:
            result[e.get("stam-id")] = names
    return result


def _expected_rows(group):
    cols = int(group.get("cols"))
    columns = {}
    n = 0
    for spec in group.findall("colspec"):
        n = int(spec.get("colnum", n + 1))
        if spec.get("colname"):
            columns[spec.get("colname")] = n - 1
    for section in ("thead", "tbody", "tfoot"):
        for block in group.findall(section):
            rows = block.findall("row")
            grid = [dict.fromkeys(range(cols), "") for row in rows]
            for i, row in enumerate(rows):
                entries = row.findall("entry")
                cells = grid[i]
                if all(c.get("colname", c.get("namest")) in columns for c in entries):
                    for c in entries:
                        start = columns[c.get("colname", c.get("namest"))]
                        end = columns[c.get("nameend")] if c.get("nameend") else start
                        for j in range(start, end + 1):
                            cells[j] = _source(c) if j == start else "(as left)"
                            for below in grid[i+1:i+1+int(c.get("morerows", 0))]:
                                below[j] = "(as above)"
                elif (len(entries) == cols and not any(cells.values())
                      and all(not {"colname", "namest", "nameend", "spanname"} & c.attrib.keys()
                              and not int(c.get("morerows", 0)) for c in entries)):
                    cells.update(enumerate(map(_source, entries)))
                else:
                    continue
                if any(value.strip() for value in cells.values()):
                    yield cols, cells


def cells_by_stam(path):
    result = {}
    for e in _identified(path):
        for group in _owned(e, "tgroup"):
            result.setdefault(e.get("stam-id"), []).extend(_expected_rows(group))
    return result


def with_marks(data, inside):
    through = set("nadruk ovl unl aanhaling afk cit dfn dossierref extref extref-groep "
                  "intref intref-groep indexterm redactie tekstcorrectie".split())
    root = ET.fromstring(data)

    def visit(e, active):
        active = active or e.get("stam-id") in inside
        if active and e.tag not in through:
            e.text = "␟" + (e.text or "")
            if len(e):
                e[-1].tail = (e[-1].tail or "") + "␟"
            else:
                e.text += "␟"
        for child in e:
            visit(child, active)

    visit(root, False)
    return ET.tostring(root, encoding="utf-8")
