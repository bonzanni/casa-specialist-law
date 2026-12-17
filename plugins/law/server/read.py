"""Read a provision or outline against a fresh official version list."""
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256

from lawcore import bwbxml, official, versions
from lawcore.reasons import reason
from store import RegRow, Store, StoredVersion

MAX_TEXT_CHARS = 12000
MAX_RANGE_UNITS = 25
_IDENTIFIER = "give the regulation's identifier; find it with search_law"
_DAY = timedelta(days=1)


def _valid(regulation):
    try:
        official.manifest_url(regulation)
        return True
    except (ValueError, TypeError):
        return False


def _end(day):
    return "open" if day == versions.OPEN_END else str(day)


def _token(text):
    return sha256(text.encode()).hexdigest()[:16]


@dataclass
class _Reading:
    store: Store | None
    regulation: str
    on: date
    today: date
    row: RegRow | None
    title: str
    closing: str
    work: versions.Work | None = None
    listed: list[versions.Version] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    facts: list[str] = field(default_factory=list)
    warning: str = ""
    outcome: str = ""
    qualifications: list[str] = field(default_factory=list)
    version: versions.Version | StoredVersion | None = None
    span: str = ""
    parsed: bwbxml.Parsed | None = None

    def matches(self, version):
        return (self.store is not None
                and self.store.info.parser_revision == bwbxml.parser_revision()
                and any(v.label == version.label and v.fingerprint == version.fingerprint
                        and v.text_sha512 for v in self.store.versions(self.regulation)))

    def units(self):
        if self.parsed is not None:
            return self.parsed.units
        return self.store.units(self.regulation, self.version.label)

    def result(self, lines):
        if self.warning:
            lines.insert(0, self.warning)
        return "\n".join([*lines, self.closing])

    def dates(self, since, until, spent):
        self.span = f"applies {since} to {_end(until)}"
        if spent and spent <= self.on:
            self.span += f"; recorded as materially spent since {spent}"
        if self.work:
            if self.work.ends and self.work.ends - _DAY == until:
                self.span += f"; the regulation is withdrawn with effect from {self.work.ends}"
        elif self.row.ended_on == until:
            self.span += "; the regulation's last day according to the snapshot"


def _offline(read):
    store, row, on = read.store, read.row, read.on
    if store is None:
        read.outcome = ("could not reach the official source, and no law store is installed: "
                        "nothing can be read now (setup_law installs the store)")
        read.closing = "NOT VERIFIED: the official source could not be reached and no snapshot is installed"
        return
    snapshot = store.info.snapshot_date
    read.closing = f"NOT VERIFIED since the snapshot of {snapshot}: the official source could not be reached"
    if row is None:
        read.outcome = "could not reach the official source, and this regulation is not in the store"
        return
    if row.spent_on:
        work = versions.Work(row.bwb_id, None, None, None, spent=row.spent_on)
        read.facts = [f"According to the snapshot of {snapshot}: {line}" for line in versions.cautions(work, on)]
    v = store.version_on(row.bwb_id, on)
    if v:
        if not v.text_sha512:
            read.outcome = (f"could not reach the official source; the snapshot holds version {v.label} for {on} "
                            "without its text (the official source offered none when the snapshot was made), "
                            "so nothing can be said about its provisions")
            return
        read.version = v
        read.dates(v.valid_from, v.valid_to, row.spent_on)
        if store.info.parser_revision != bwbxml.parser_revision():
            read.notes.append("Note: this text was rendered by an earlier version of the specialist and "
                              "could not be read again from the official source; run update_law.")
        return
    if row.ended_on and row.ended_on < on:
        read.outcome = f"according to the snapshot, {row.title} ended on {row.ended_on} at the latest"
        return
    held = store.versions(row.bwb_id)
    if not held:
        clause = f", which ended on {row.ended_on} at the latest according to the snapshot" if row.ended_on else ""
        read.outcome = (f"could not reach the official source; the store holds no text of {row.title}{clause}, "
                        f"so nothing can be said about {on}")
    else:
        read.outcome = (f"could not reach the official source; the store holds no version of {row.title} for {on} "
                        f"(it holds {held[0].valid_from} to {_end(held[-1].valid_to)}), "
                        "so nothing can be said about that date")


def _unavailable(read, selection):
    work, on = read.work, read.on
    if selection.status == "withdrawn":
        line = f"{read.title} was withdrawn with effect from {work.ends}"
        if selection.last_day:
            if read.warning:
                line += f"; its own list gives {selection.last_day} as its last day"
            else:
                line += f"; its last day was {selection.last_day}"
        elif selection.last_to:
            line += f"; the last text the official list holds of it ends on {selection.last_to}"
        else:
            line += "; the official list holds no text of it"
        return f"{line}. Nothing of it applies on {on}."
    if selection.status == "no_text":
        line = f"the official source has no text of {read.title} for {on}. "
        if selection.first_from:
            line += f"The versions it lists cover {selection.first_from} to {_end(selection.last_to)}."
        else:
            line += "It lists no version."
        if work.ends:
            read.qualifications.append(f"It is withdrawn with effect from {work.ends}.")
        read.qualifications.append(f"This does not say whether it applied on {on}.")
        return line
    return f"the official source lists version {selection.version.label} for {on} but offers no text for it"


def _read(store, regulation, on, today, now):
    row = store.regulation(regulation) if store else None
    read = _Reading(store, regulation, on, today, row, row.title if row else regulation, "")
    try:
        work, listed = versions.parse_manifest(official.fetch_manifest(regulation))
        if work.bwb_id != regulation:
            raise versions.ManifestError("another regulation")
    except Exception:
        # XML codecs can raise errors outside the manifest parser's own exceptions.
        _offline(read)
        return read

    read.work, read.listed = work, listed
    checked = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    read.closing = f"version list checked {checked} at {official.HOST}"
    if row and row.ended_on and (not work.ends or (work.ends - row.ended_on).days > 1):
        read.warning = (f"THE OFFICIAL SOURCES DIFFER: the snapshot of {store.info.snapshot_date} records "
                        f"{row.ended_on} as this regulation's last day (from the official list of regulations, "
                        "or from its own list as it was then); the version list read now does not end it there. "
                        f"For a date after {row.ended_on} this text is not established as applying.")
    read.facts = versions.facts(work, on)
    selection = versions.select(work, listed, on, today)
    v = selection.version
    if selection.others:
        labels = ", ".join(other.label for other in selection.others)
        read.notes.append(f"Note: the official list gives more than one version for {on} and does not say "
                          f"which one applies. This is {v.label}, taken by a fixed rule (the one visible from "
                          "the latest day, then the one valid from the latest day, then the highest label). "
                          f"Also listed: {labels}.")
    if v is None or not v.has_xml:
        read.outcome = _unavailable(read, selection)
        return read
    if read.matches(v):
        read.closing += "; text from the store"
    else:
        try:
            text = official.fetch_version(regulation, v)
            read.parsed = bwbxml.parse_toestand(text.data, bwb_id=regulation,
                                                version_date=v.label[:10], label=v.label)
        except (official.OfficialError, bwbxml.ParseError, ValueError) as exc:
            read.outcome = f"the version of {v.label} could not be read from the official source: {reason(exc)}"
            return read
        if not row:
            read.title = read.parsed.title or regulation
        read.closing += "; text from the official repository"
    read.version = v
    read.dates(selection.since, selection.until, work.spent)
    return read


def _find(units, label, number, stam):
    if stam is not None:
        for i, unit in enumerate(units):
            if unit.stam_id == stam:
                return i
        return f"this provision (stam {stam}) does not exist in the version of {label}"
    matches = [i for i, unit in enumerate(units) if unit.number == number]
    if not matches:
        return f"no article {number} in the version of {label}"
    if len(matches) == 1:
        return matches[0]
    lines = [f"more than one article {number} in version {label}:"]
    for i in matches:
        unit = units[i]
        lines.append(f"{unit.path} {unit.heading} — stam {unit.stam_id}")
    return "\n".join(lines)


def _identity(read, unit):
    if read.work:
        current = versions.select(read.work, read.listed, read.today, read.today)
        v = current.version
        if v and not current.others:
            if v.label == read.version.label:
                return []
            if read.matches(v):
                matches = read.store.units(read.regulation, v.label, number=unit.number)
                if len(matches) == 1:
                    if matches[0].stam_id == unit.stam_id:
                        return []
                    return [f"Note: article {unit.number} in the version in force today ({v.label}) is a different "
                            f"provision (stam {matches[0].stam_id}). Read by stam_id to follow one provision across versions."]
    elif read.on == read.today:
        return []
    return [f"Note: article numbers are reused; whether article {unit.number} today is this provision was not "
            "compared. Read by stam_id to follow one provision across versions."]


def _header(read, unit):
    line = f"{read.title} ({read.regulation}), {unit.label}"
    if unit.heading:
        line += f", {unit.heading}"
    line += f" — stam {unit.stam_id}"
    if unit.inside:
        line += f" — STANDS INSIDE ANOTHER PROVISION (stam {unit.inside}): READ THAT ONE FIRST"
    lines = [line]
    if unit.images:
        path = read.version.label.replace("_", "/")
        lines.append(f"This provision contains {len(unit.images)} image(s) (a formula, a table or a map) "
                     "that cannot be shown here, so the text below is incomplete. The official page shows them: "
                     f"https://wetten.overheid.nl/{read.regulation}/{path}")
    status = bwbxml.standing(unit.status, unit.in_force_from, read.on)
    if status == "vervallen":
        lines.append("This provision has lapsed.")
    elif status == "nogniet":
        start = f" It starts on {unit.in_force_from}." if unit.in_force_from else ""
        lines.append("This provision is not yet in force." + start)
    elif status == "started":
        lines.append("NOTE: this text marks the provision as not yet in force and gives "
                     f"{unit.in_force_from} as the day it starts. {read.on} is not before that day.")
    return lines


def get_article(store: Store | None, *, regulation: str, article: str | None, stam_id: str | None,
                through: str | None = None, on: date, today: date, now: datetime,
                offset: int = 0, same: str | None = None) -> str:
    if not _valid(regulation):
        return _IDENTIFIER
    if (article is None) == (stam_id is None):
        return "give exactly one of article and stam_id"
    read = _read(store, regulation, on, today, now)
    if read.outcome:
        return read.result([read.outcome, *read.facts, *read.qualifications, *read.notes])
    units = read.units()
    label = read.version.label
    first = _find(units, label, article, stam_id)
    if isinstance(first, str):
        return read.result([first, *read.notes])
    last = first
    if through is not None:
        stam = through[5:] if through.startswith("stam:") else None
        last = _find(units, label, through, stam)
        if isinstance(last, str):
            return read.result([last, *read.notes])
        if last < first:
            return read.result(["the last provision comes before the first", *read.notes])
    selected = units[first:last + 1]
    if len(selected) > MAX_RANGE_UNITS:
        return read.result([f"that is {len(selected)} provisions; ask for at most 25 at a time", *read.notes])
    text = "\n".join(u.text for u in selected)
    total = len(text)
    if type(offset) is not int or not 0 <= offset <= total:
        return read.result([f"offset must be between 0 and {total}", *read.notes])
    if offset and same is None:
        return read.result(["to continue, pass the same= value from the line that said the text was cut", *read.notes])
    token = _token(text)
    if same is not None and same != token:
        return read.result(["this is not the text the first part came from (the text changed, or another "
                            "provision was asked for); read it again from the start", *read.notes])

    lines = versions.cautions(read.work, on) if read.work else read.facts.copy()
    lines.extend(read.notes)
    stop = min(offset + MAX_TEXT_CHARS, total)
    start = 0
    for i, unit in enumerate(selected):
        if article is not None and unit.number:
            lines.extend(_identity(read, unit))
        end = start + len(unit.text)
        if i + 1 < len(selected):
            end += 1  # Include the newline joining this unit to the next.
        lines.extend(_header(read, unit))
        if start < stop and end > offset:
            lines.append(text[max(start, offset):min(end, stop)])
        start = end
    if stop < total:
        lines.append(f"cut at {stop} of {total} characters; call again with offset={stop} same={token}")
    lines.append(f"version {label}, {read.span}")
    return read.result(lines)


def _counts(read):
    units = read.units()
    counts = Counter(bwbxml.standing(u.status, u.in_force_from, read.on) for u in units)
    line = (f"{len(units)} provisions: {counts['goed']} in force, {counts['nogniet']} not yet in force, "
            f"{counts['vervallen']} lapsed")
    if counts["started"]:
        line += f", {counts['started']} marked not yet in force with a start that has come by {read.on}"
    if units and not counts["goed"] and not counts["started"]:
        return [line, "No provision of this version is in force."]
    return [line]


def _version_dates(read):
    if read.work:
        entries = versions.current_and_future(read.work, read.listed, read.today)
        end = read.work.ends - _DAY if entries and read.work.ends else versions.OPEN_END
    else:
        entries = read.store.versions(read.regulation)
        end = versions.OPEN_END
    return [f"{v.label}: {v.valid_from} to {_end(min(end, v.valid_to))}" for v in entries
            if v.valid_to >= read.today and v.valid_from <= end]


def _listing(read, part):
    rows = (read.parsed.outline if read.parsed else
            read.store.outline(read.regulation, read.version.label))
    # In document order all descendants immediately follow their parent.
    counts = [0] * len(rows)
    parents = []
    for i, row in enumerate(rows):
        del parents[row.depth:]
        parents.append(i)
        if row.stam_id:
            for index in parents:
                counts[index] += 1
    listing = []
    depth = None
    for row, count in zip(rows, counts):
        if part is None:
            if row.depth > 1:
                continue
        elif depth is None:
            if row.path == part:
                depth = row.depth
            continue
        elif row.depth <= depth:
            break
        heading = f", {row.heading}" if row.heading else ""
        listing.append((row.path, f"{row.label}{heading} — {row.path} — {count} provisions"))
    return listing


def _outline(read, part, after, same):
    listing = _listing(read, part)
    token = _token("\n".join(line for path, line in listing))
    start = 0
    if after is not None:
        if same is None:
            return ["to continue, pass the same= value from the line that said the outline was cut"]
        start = next((i + 1 for i, (path, _) in enumerate(listing) if path == after), None)
    if start is None or (same is not None and same != token):
        return ["this is not the outline the first part came from; list it again from the start"]
    lines = []
    size = 0
    for i in range(start, len(listing)):
        path, line = listing[i]
        if lines and size + len(line) > MAX_TEXT_CHARS:
            previous = listing[i - 1][0]
            lines.append(f"cut after {previous}; call again with after={previous} same={token}")
            break
        lines.append(line)
        size += len(line) + 1
    return lines


def get_regulation(store: Store | None, *, regulation: str, on: date, today: date, now: datetime,
                   part: str | None = None, after: str | None = None, same: str | None = None) -> str:
    if not _valid(regulation):
        return _IDENTIFIER
    read = _read(store, regulation, on, today, now)
    if not read.work and not read.row:
        return read.result([read.outcome])
    lines = [read.title, *read.facts]
    if read.row:
        lines.append(", ".join(filter(None, (read.row.kind, read.row.authority))))
    else:
        lines.append("not in the store")
    lines.extend(read.notes)
    if read.outcome:
        lines.extend([read.outcome, *read.qualifications])
        if read.work:
            lines.extend(_version_dates(read))
        return read.result(lines)
    lines.append(f"version {read.version.label} applies on {on}, {read.span}")
    lines.extend(_counts(read))
    lines.extend(_version_dates(read))
    lines.extend(_outline(read, part, after, same))
    return read.result(lines)
