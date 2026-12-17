from dataclasses import dataclass
from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Iterable, TypeVar
from xml.etree import ElementTree as ET

from lawcore.reasons import reason
OPEN_END = date(9999, 12, 31)
DIGESTS_FROM = "2020-07-01"
_DAY = timedelta(days=1)


class ManifestError(Exception):
    pass


@dataclass(frozen=True)
class Work:
    bwb_id: str
    commenced: date | None
    withdrawn: date | None
    works_back_to: date | None
    wti_changed: str = ""
    commenced_back_to: date | None = None
    commenced_back_scope: str = ""
    works_back_scope: str = ""
    spent: date | None = None
    provisional_from: date | None = None
    fields: tuple[str, ...] = ()

    @property
    def ends(self) -> date | None:
        back = self.works_back_to
        if back is not None and self.works_back_scope == "tot":
            back += _DAY
        return min((d for d in (self.withdrawn, back) if d is not None), default=None)


def cautions(work: Work, on: date) -> list[str]:
    if work.spent is None:
        return []
    if on >= work.spent:
        return [f"NOTE: the official source records this regulation as materially spent (materieel uitgewerkt) since {work.spent}: according to the source it has no effect left from that day."]
    return [f"The official source records this regulation as materially spent from {work.spent}."]


def _back_to(day: date, scope: str) -> str:
    if scope == "tot-en-met":
        return f"back to and including {day}"
    if scope == "tot":
        return f"back to but not including {day}"
    return f"back to {day} (scope as the list gives it: {scope})"


def facts(work: Work, on: date) -> list[str]:
    result = cautions(work, on)
    if work.commenced is not None:
        sentence = f"It took effect on {work.commenced}"
        if work.commenced_back_to is not None:
            sentence += f", with effect {_back_to(work.commenced_back_to, work.commenced_back_scope)}"
        result.append(sentence + ".")
    if work.provisional_from is not None:
        result.append(f"It is applied provisionally from {work.provisional_from}.")
    if work.withdrawn is not None and work.works_back_to is not None:
        result.append(f"(Withdrawn on {work.withdrawn}, with effect {_back_to(work.works_back_to, work.works_back_scope)}.)")
    return result


@dataclass(frozen=True)
class Version:
    label: str
    valid_from: date
    valid_to: date
    seen_from: date
    seen_to: date
    listed_sha512: str
    listed_size: int
    changed: str
    has_xml: bool
    deleted: bool

    @property
    def fingerprint(self) -> str:
        value = f"{self.label}|{self.listed_sha512}|{self.listed_size}|{self.changed}|{'xml' if self.has_xml else 'none'}"
        return sha256(value.encode()).hexdigest()[:32]

    @property
    def digest_usable(self) -> bool:
        return self.changed[:10] >= DIGESTS_FROM


@dataclass(frozen=True)
class Selection:
    status: str
    version: Version | None
    since: date | None
    until: date | None
    others: tuple[Version, ...]
    last_day: date | None
    first_from: date | None
    last_to: date | None


def parse_manifest(data: bytes) -> tuple[Work, list[Version]]:
    try:
        root = ET.fromstring(data)
        if root.tag != "work" or not root.get("label"):
            raise ValueError("missing work label")
        metadata = root.find("metadata")

        def value(element, name):
            return element.findtext(name, default="") if element is not None else ""

        def day(element, name, required=False):
            found = element.find(name) if element is not None else None
            if found is None and not required:
                return None
            return date.fromisoformat((found.text or "") if found is not None else "")

        work = Work(
            root.get("label"), day(metadata, "datum_inwerkingtreding"),
            day(metadata, "datum_intrekking"), day(metadata, "datum_terugwerking_int"),
            value(metadata, "tijdstip_laatste_wijziging_wti"), day(metadata, "datum_terugwerking_iwt"),
            value(metadata, "scope_terugwerking_iwt"), value(metadata, "scope_terugwerking_int"),
            day(metadata, "datum_materiele_uitwerking"), day(metadata, "datum_voorlopige_toepassing"),
            tuple(sorted(child.tag for child in metadata)) if metadata is not None else (),
        )
        versions = []
        for expression in root.findall("expression"):
            meta = expression.find("metadata")
            xml = expression.find("manifestation[@label='xml']")
            item = xml.find("item") if xml is not None else None
            changed = value(meta, "tijdstip_laatste_wijziging")
            if len(changed) != 25 or datetime.strptime(changed, "%Y-%m-%dT%H:%M:%S%z").isoformat() != changed:
                raise ValueError("invalid tijdstip_laatste_wijziging")
            versions.append(Version(
                expression.get("label", ""), day(meta, "datum_inwerkingtreding", True),
                day(meta, "einddatum", True), day(meta, "zichtdatum_start", True),
                day(meta, "zichtdatum_eind", True), value(xml, "metadata/hashcode"),
                int(value(xml, "metadata/size") or 0), changed,
                xml is not None, item is not None and item.get("_deleted") == "true",
            ))
        return work, versions
    except (ET.ParseError, ValueError, TypeError) as exc:
        raise ManifestError(reason(exc)) from exc


def _visible(versions: Iterable[Version], today: date) -> list[Version]:
    return [v for v in versions if not v.deleted and v.seen_from <= today <= v.seen_to]


T = TypeVar("T")


def pick(candidates: list[T]) -> T:
    return max(candidates, key=lambda v: (v.seen_from, v.valid_from, v.label))


def read_span(versions: Iterable[Version], on: date) -> tuple[date, date]:
    start, end = date.min, OPEN_END
    for version in versions:
        if version.valid_from <= on <= version.valid_to:
            start = max(start, version.valid_from)
            end = min(end, version.valid_to)
        elif version.valid_to < on:
            start = max(start, version.valid_to + _DAY)
        else:
            end = min(end, version.valid_from - _DAY)
    return start, end


def select(work: Work, versions: list[Version], on: date, today: date) -> Selection:
    visible = _visible(versions, today)
    first = min((v.valid_from for v in visible), default=None)
    last = max((v.valid_to for v in visible), default=None)
    if work.ends is not None and on >= work.ends:
        last_day = work.ends - _DAY if work.ends > date.min else None
        if last_day is not None and not any(v.valid_from <= last_day <= v.valid_to for v in visible):
            last_day = None
        return Selection("withdrawn", None, None, None, (), last_day, first, last)
    candidates = [v for v in visible if v.valid_from <= on <= v.valid_to]
    if not candidates:
        return Selection("no_text", None, None, None, (), None, first, last)
    chosen = pick(candidates)
    since, until = read_span(visible, on)
    if work.ends is not None:
        until = min(until, work.ends - _DAY)
    return Selection("in_force", chosen, since, until, tuple(v for v in candidates if v is not chosen), None, None, None)


def current_and_future(work: Work, versions: list[Version], today: date) -> list[Version]:
    if work.ends is not None and work.ends <= today:
        return []
    return sorted((v for v in _visible(versions, today) if v.valid_to >= today), key=lambda v: (v.valid_from, v.label))


def stored_span(v: Version, versions: list[Version], today: date) -> tuple[date, date] | None:
    visible = _visible(versions, today)
    if v not in visible or v.valid_to < today:
        return None
    starts = {max(today, v.valid_from)}
    starts.update(other.valid_to + _DAY for other in visible if other.valid_to < OPEN_END and other.valid_to >= today)
    for on in sorted(starts):
        if on > v.valid_to:
            break
        covering = [other for other in visible if other.valid_from <= on <= other.valid_to]
        if len(covering) == 1 and covering[0] == v:
            return read_span(visible, on)
    return None
