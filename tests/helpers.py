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
    return sorted(k for k in set(source) | set(units) if not _keeps_lines(re.sub(ADDED, "", units.get(k, "")), source.get(k, "")))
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
    for k, (label, heading, nr) in heading_by_stam(path).items():           # every unit against the kop it takes its heading from, its own or an enclosing one
        if k in units and not (keeps(units[k].label, label) and keeps(units[k].heading, heading)):
            out.append(("heading", k))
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


def _keeps_lines(got, want):
    # Compare line ends by source character offset, ignoring added whitespace.
    if not keeps(got, want.replace("\x01", " ")):
        return False
    def ends(text, separator):
        offset = 0
        for line in text.split(separator):
            offset += len("".join(line.split()))
            yield offset
    return set(ends(want, "\x01")) <= set(ends(got, "\n"))


def _source(e, *, heading=False, number=False, lines=False):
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
        value = _source(child, number=number, lines=lines and tag not in ("entry", "noot", "kop"))
        if lines and tag in ("lid", "li"):
            value += "\x01"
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
    return {e.get("stam-id"): _source(e, lines=True) for e in _identified(path)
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
            label = " ".join(_source(c) for c in kop if c.tag in ("label", "nr")).strip()
            title = " — ".join(_source(c) for c in kop if c.tag in ("titel", "subtitel"))
            heading = label or e.get("label", "").strip(), title, number
        if e.get("stam-id"):
            label, title, number = heading or ("", "", None)
            result[e.get("stam-id")] = label or e.tag, title, number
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


from datetime import date, timedelta
from dataclasses import replace
import os
import tempfile
from pathlib import Path

from lawcore import bwbxml, schema
from lawcore.versions import Version, OPEN_END

_FIXTURES = Path(__file__).parent / 'fixtures'
BW2 = bwbxml.parse_toestand((_FIXTURES / 'bw2_2026_excerpt.xml').read_bytes())
RULE = bwbxml.parse_toestand((_FIXTURES / 'policy_rule.xml').read_bytes())


def a_version(label, **overrides):
    start = date.fromisoformat(label[:10])
    values = dict(label=label, valid_from=start, valid_to=OPEN_END, seen_from=start,
                  seen_to=OPEN_END, listed_sha512='ab' * 64, listed_size=10,
                  changed='2024-01-01T00:00:00+01:00', has_xml=True, deleted=False)
    values.update(overrides)
    return Version(**values)


def _put_bw2(conn, valid_to=OPEN_END, changed=None):
    schema.put_regulation(conn, bwb_id='BWBR0003045', title=BW2.title, kind='wet', authority='',
                          abbreviations=['BW', 'BW Boek 2', 'BW2'],
                          other_titles=['Nieuw Burgerlijk Wetboek Boek 2'], areas=[], ended_on=None)
    schema.put_version(conn, bwb_id='BWBR0003045', version=a_version('2026-07-01_0', valid_to=valid_to, **({'changed': changed} if changed is not None else {})),
                       parsed=BW2, text_sha512='ab' * 64)


def new_store_with_bw2(tmp_path):
    conn = schema.create_store(tmp_path / 'law.sqlite')
    _put_bw2(conn)
    return conn


def build_store(tmp_path, *, snapshot_date='2026-12-14', built_at=None,
                extra_future_version=None, extra_version_without_text=None, nested=False,
                alike=(), own_versions=None, schema_version=None, changed=None,
                ended_on=None, spent_on=None, treaty=False, treaty_takes_effect=None,
                formula=False, starts_later=False, lone_start=False):
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / 'law.sqlite'
    conn = schema.create_store(path)
    def make_version(label, **kwargs):
        if changed is not None:
            kwargs['changed'] = changed
        return a_version(label, **kwargs)

    extra = extra_future_version or extra_version_without_text
    end = date.fromisoformat(extra[:10]) - timedelta(days=1) if extra else OPEN_END
    _put_bw2(conn, end, changed)
    if own_versions is not None:
        conn.execute("DELETE FROM version WHERE bwb_id='BWBR0003045'")
        conn.execute("DELETE FROM unit WHERE bwb_id='BWBR0003045'")
        conn.execute("DELETE FROM outline WHERE bwb_id='BWBR0003045'")
        for version in own_versions:
            schema.put_version(conn, bwb_id='BWBR0003045', version=replace(version, changed=changed) if changed is not None else version, parsed=BW2, text_sha512='ab' * 64)
    if extra:
        schema.put_version(conn, bwb_id='BWBR0003045', version=make_version(extra),
                           parsed=BW2 if extra_future_version else None,
                           text_sha512='ab' * 64 if extra_future_version else '')
    schema.put_regulation(conn, bwb_id='BWBR0031268', title=RULE.title, kind='beleidsregel', authority='',
                          abbreviations=[], other_titles=[], areas=[], ended_on=None)
    schema.put_version(conn, bwb_id='BWBR0031268', version=make_version('2012-01-01_1'),
                       parsed=RULE, text_sha512='ab' * 64)
    if nested:
        words = ' '.join(['woord'] * 40)
        xml = f'''<toestand bwb-id="BWBR0000021" inwerkingtreding="2026-07-01"><wetgeving stam-id="1">
        <artikel stam-id="2" bwb-ng-variabel-deel="artikel_1" status="goed"><kop><label>Artikel</label><nr>1</nr><titel>Uitsluitend voor minderjarigen</titel></kop>
        <binnenwet><artikel stam-id="3" bwb-ng-variabel-deel="artikel_1/binnenwet/artikel_1" status="goed"><kop><label>Artikel</label><nr>1</nr></kop>
        <lid>{words}</lid><lid>{words}</lid><lid>{words}</lid><lid>De vrijstelling bedraagt 500 euro.</lid>
        </artikel></binnenwet></artikel></wetgeving></toestand>'''.encode()
        parsed = bwbxml.parse_toestand(xml)
        schema.put_regulation(conn, bwb_id='BWBR0000021', title='Regeling tegemoetkoming', kind='regeling',
                              authority='', abbreviations=[], other_titles=[], areas=[], ended_on=None)
        schema.put_version(conn, bwb_id='BWBR0000021', version=make_version('2026-07-01_0'), parsed=parsed, text_sha512='ab' * 64)
    def add(identifier, title, kind, parsed, version):
        schema.put_regulation(conn, bwb_id=identifier, title=title, kind=kind, authority='',
                              abbreviations=[], other_titles=[], areas=[], ended_on=None)
        schema.put_version(conn, bwb_id=identifier, version=version, parsed=parsed, text_sha512='ab' * 64)

    for identifier, title, kind in alike:
        parsed = bwbxml.parse_toestand((_FIXTURES / 'modern_small.xml').read_bytes())
        add(identifier, title, kind, parsed, make_version('2026-01-01_0'))
    if treaty:
        data = (_FIXTURES / 'treaty_not_in_force.xml').read_bytes()
        parsed = bwbxml.parse_toestand(data)
        end = date.fromisoformat(treaty_takes_effect) - timedelta(days=1) if treaty_takes_effect else OPEN_END
        add('BWBV0003023', parsed.title, 'verdrag', parsed, make_version(parsed.version_date + '_0', valid_to=end))
        if treaty_takes_effect:
            root = ET.fromstring(data)
            for element in root.iter():
                if element.get('status') == 'nogniet':
                    element.set('status', 'goed')
            parsed = bwbxml.parse_toestand(ET.tostring(root))
            schema.put_version(conn, bwb_id='BWBV0003023', version=make_version(treaty_takes_effect + '_0'), parsed=parsed, text_sha512='ab' * 64)
    for enabled, filename, identifier in ((formula, 'formula_image.xml', 'BWBR0047048'),
                                          (starts_later, 'starts_later.xml', 'BWBR0051873')):
        if enabled:
            parsed = bwbxml.parse_toestand((_FIXTURES / filename).read_bytes())
            add(identifier, parsed.title, 'regeling', parsed, make_version(parsed.version_date + '_0'))
    if lone_start:
        xml = b'<toestand bwb-id="BWBR0000022" inwerkingtreding="2026-01-01"><wetgeving stam-id="1"><artikel stam-id="2" bwb-ng-variabel-deel="/Artikel1" status="nogniet" inwerking="2027-01-01"><kop><label>Artikel</label><nr>1</nr></kop>De regeling begint later.</artikel></wetgeving></toestand>'
        add('BWBR0000022', 'Regeling later begin', 'regeling', bwbxml.parse_toestand(xml), make_version('2026-01-01_0'))
    for identifier, day in (ended_on or {}).items():
        conn.execute('UPDATE regulation SET ended_on=? WHERE bwb_id=?', (day, identifier))
    for identifier, day in (spent_on or {}).items():
        conn.execute('UPDATE regulation SET spent_on=? WHERE bwb_id=?', (day, identifier))
    schema.finalize(conn, snapshot_date=snapshot_date, inventory_date=snapshot_date,
                    built_at=built_at or snapshot_date + 'T03:00:00Z', parser_revision=bwbxml.parser_revision())
    if schema_version is not None:
        conn.execute("UPDATE meta SET value=? WHERE key='schema_version'", (str(schema_version),))
        conn.commit()
    conn.close()
    return path


def replace_store(tmp_path, *, digest=False, **kwargs):
    with tempfile.TemporaryDirectory(dir=tmp_path) as directory:
        path = build_store(Path(directory), **kwargs)
        os.replace(path, tmp_path / 'law.sqlite')
        if digest:
            from hashlib import sha256
            (tmp_path / "law.sqlite.sha256").write_text(sha256((tmp_path / "law.sqlite").read_bytes()).hexdigest())


# Reader fixtures
from hashlib import sha512
from lawcore import official

FIX = _FIXTURES
manifest_url = official.manifest_url
MANIFEST = manifest_url("BWBR0003045")
MANIFEST_LONG = manifest_url("BWBR0000003")
MANIFEST_NESTED = manifest_url("BWBR0000021")
LONG_ARTICLE_TEXT = "Lees de wet." * 2500


def version_url(label, bwb_id="BWBR0003045"):
    return official.version_url(bwb_id, label)


VERSION_2012 = version_url("2012-10-01_0")
VERSION_2020 = version_url("2020-01-01_0")
VERSION_CURRENT = version_url("2026-07-01_0")
VERSION_NEW = version_url("2026-12-15_0")
VERSION_LONG = version_url("2026-07-01_0", "BWBR0000003")
_OLD = "2017-10-20T10:00:00+02:00"


def manifest_rows(rows, *, bwb_id="BWBR0003045", xml=True, withdrawn=None,
                  commenced=None, spent=None, changed=_OLD):
    root = ET.Element("work", label=bwb_id)
    meta = ET.SubElement(root, "metadata")
    for key, value in (("datum_intrekking", withdrawn), ("datum_inwerkingtreding", commenced),
                       ("datum_materiele_uitwerking", spent)):
        if value:
            ET.SubElement(meta, key).text = value
    for label, start, end, seen, until in rows:
        expression = ET.SubElement(root, "expression", label=label)
        meta = ET.SubElement(expression, "metadata")
        for key, value in (("datum_inwerkingtreding", start), ("einddatum", end),
                           ("zichtdatum_start", seen), ("zichtdatum_eind", until),
                           ("tijdstip_laatste_wijziging", changed)):
            ET.SubElement(meta, key).text = str(value)
        if xml:
            body = ET.SubElement(expression, "manifestation", label="xml")
            meta = ET.SubElement(body, "metadata")
            ET.SubElement(meta, "hashcode").text = "ab" * 64
            ET.SubElement(meta, "size").text = "10"
            ET.SubElement(body, "item", _deleted="false")
    return ET.tostring(root)


def manifest_for(store, *, bwb_id="BWBR0003045", older=None, newer=None, rival=None,
                 close_current_on=None, current_entry_changed=False, **metadata):
    current = store.versions(bwb_id)[0]
    # The official entry can still be open even if the inventory has ended it.
    end = store.conn.execute("SELECT valid_to FROM version WHERE bwb_id=? AND label=?",
                             (bwb_id, current.label)).fetchone()[0]
    row = (current.label, current.valid_from, close_current_on or end, current.seen_from, OPEN_END)
    changed = a_version(current.label).changed
    if current_entry_changed or current.fingerprint == a_version(current.label, changed=_OLD).fingerprint:
        changed = _OLD
    root = ET.fromstring(manifest_rows([row], bwb_id=bwb_id, changed=changed, **metadata))
    for label in (older, newer, rival):
        if label:
            end = current.valid_from - timedelta(days=1) if label == older else OPEN_END
            extra = manifest_rows([(label, label[:10], end, label[:10], OPEN_END)], bwb_id=bwb_id)
            root.append(ET.fromstring(extra).find("expression"))
    return ET.tostring(root)


def xml_2012_excerpt(label="2012-10-01_0"):
    root = ET.parse(FIX / "bw2_2012_excerpt.xml").getroot()
    root.set("inwerkingtreding", label[:10])
    root.set("bwb-ng-vast-deel", "http://wetten.overheid.nl/id/BWBR0003045/" + label.replace("_", "/"))
    return ET.tostring(root, encoding="utf-8")


def xml_2020():
    return xml_2012_excerpt("2020-01-01_0")


def _document(identifier, label, title, contents):
    return f"""<toestand bwb-id="{identifier}" inwerkingtreding="{label[:10]}"
        bwb-ng-vast-deel="http://wetten.overheid.nl/id/{identifier}/{label.replace('_', '/')}">
        <wetgeving stam-id="1"><citeertitel stam-id="2" bwb-ng-variabel-deel="/Titel">{title}</citeertitel>
        {contents}</wetgeving></toestand>""".encode()


def _article(n, text):
    return f"""<artikel stam-id="10{n}" status="goed" bwb-ng-variabel-deel="/Hoofdstuk1/Artikel{n}">
        <kop><label>Artikel</label><nr>{n}</nr></kop><al>{text}</al></artikel>"""


def xml_new(label="2026-12-15_0"):
    return _document("BWBR0003045", label, "Boek 2", _article(1, "NIEUWE TEKST"))


def xml_other_regulation(title):
    return _document("BWBR0000007", "2020-01-01_0", title, _article(1, "Voorbeeld."))


def xml_long(insert="", insert_article=None):
    rows = []
    for n in range(1, 2001):
        if n == 51 and insert_article:
            rows.append(_article(insert_article, "Toegevoegd."))
        text = f"Bepaling {n}."
        if n == 100:
            text = insert + LONG_ARTICLE_TEXT
        elif n == 101:
            text = "Anders. " + LONG_ARTICLE_TEXT
        rows.append(_article(n, text))
    chapter = ('<hoofdstuk stam-id="3" status="goed" bwb-ng-variabel-deel="/Hoofdstuk1">'
               '<kop><label>Hoofdstuk</label><nr>1</nr></kop>' + "".join(rows) + '</hoofdstuk>')
    return _document("BWBR0000003", "2026-07-01_0", "Lange wet", chapter)


def build_long_store(tmp_path, render=lambda t: t):
    data = xml_long()
    parsed = bwbxml.parse_toestand(data)
    parsed = replace(parsed, units=[replace(u, text=render(u.text)) for u in parsed.units])
    path = build_store(tmp_path)
    import sqlite3
    with sqlite3.connect(path) as conn:
        schema.put_regulation(conn, bwb_id=parsed.bwb_id, title=parsed.title, kind="wet", authority="",
                              abbreviations=[], other_titles=[], areas=[], ended_on=None)
        schema.put_version(conn, bwb_id=parsed.bwb_id, version=a_version("2026-07-01_0"),
                           parsed=parsed, text_sha512=sha512(data).hexdigest())
        finish_reader_store(conn)
    conn.close()
    return path


def finish_reader_store(conn):
    schema.finalize(conn, snapshot_date="2026-12-14", inventory_date="2026-12-14",
                    built_at="2026-12-14T03:00:00Z", parser_revision=bwbxml.parser_revision())
