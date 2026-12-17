"""Read-only access to the installed law store."""
from dataclasses import dataclass
from datetime import date
import json
import os
from pathlib import Path
import sqlite3

from lawcore import bwbxml, schema
from lawcore.reasons import reason

STORE_NAME = 'law.sqlite'


@dataclass(frozen=True)
class Hit:
    bwb_id: str
    title: str
    label: str
    valid_from: date
    valid_to: date
    stam_id: str
    unit_label: str
    heading: str
    status: str
    snippet: str
    in_force_from: str
    images: int
    inside: str
    spent_on: date | None


@dataclass(frozen=True)
class RegRow:
    bwb_id: str
    title: str
    kind: str
    authority: str
    abbreviations: list[str]
    ended_on: date | None
    spent_on: date | None


@dataclass(frozen=True)
class StoredVersion:
    label: str
    valid_from: date
    valid_to: date
    seen_from: date
    fingerprint: str
    text_sha512: str


def _date(value):
    return date.fromisoformat(value) if value else None


def _terms(query):
    terms = []
    for term in query.split():
        term = term.replace('"', '').replace('\x00', '')
        prefix = term.endswith('*')
        term = term[:-1] if prefix else term
        if any(c.isalnum() or c == '_' for c in term):
            terms.append('"' + term + '"' + ('*' if prefix else ''))
    return ' AND '.join(terms)


def _reg(row):
    return RegRow(row['bwb_id'], row['title'], row['kind'], row['authority'],
                  json.loads(row['abbreviations']), _date(row['ended_on']), _date(row['spent_on']))


def _version(row):
    end = min(row['valid_to'], row['ended_on'] or row['valid_to'])
    return StoredVersion(row['label'], _date(row['valid_from']), _date(end),
                         _date(row['seen_from']), row['fingerprint'], row['text_sha512'])


def _unit(row):
    return bwbxml.Unit(row['stam_id'], row['path'], row['kind'], row['unit_label'],
                       row['number'], row['heading'], row['status'], row['in_force_from'],
                       row['text'], tuple(row['images'].split()), row['inside'])


class Store:
    def __init__(self, path: Path):
        try:
            path = Path(path)
            for _ in range(3):
                before = path.stat()
                identity = (before.st_ino, before.st_size, before.st_mtime_ns)
                schema.check_store(path)
                self.conn = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
                self.conn.row_factory = sqlite3.Row
                meta = dict(self.conn.execute('SELECT key, value FROM meta'))
                after = path.stat()
                if identity == (after.st_ino, after.st_size, after.st_mtime_ns):
                    self.identity = identity
                    break
                self.conn.close()
            else:
                raise schema.StoreUnreadable('store changed during validation')
            version = int(meta['schema_version'])
            if version > schema.SCHEMA_VERSION:
                raise schema.StoreNewer(f'newer schema {version}')
            if version != schema.SCHEMA_VERSION:
                raise schema.StoreError('unsupported schema version')
            self.info = schema.StoreInfo(version, meta['snapshot_date'], meta['built_at'],
                                        meta['parser_revision'], int(meta['regulations']),
                                        int(meta['versions']), int(meta['units']))
        except (OSError, sqlite3.Error) as exc:
            schema._translate(exc)

    def _index(self, sql, args):
        try:
            # Both indexes belong to the same installed store. Probe the unit index as
            # well for name lookups so corruption is never reported as a result.
            self.conn.execute("SELECT rowid FROM unit_fts WHERE unit_fts MATCH ? LIMIT 1", ('"index"',)).fetchall()
            return self.conn.execute(sql, args).fetchall()
        except sqlite3.DatabaseError as exc:
            raise schema.StoreError('the search index of the installed store cannot be read') from exc

    def search(self, query: str, *, on: date, kind: str | None = None,
               authority: str | None = None, upcoming: bool = False, limit: int = 8) -> list[Hit]:
        terms = _terms(query)
        if not terms:
            return []
        sql = '''SELECT u.*, r.title, r.ended_on, r.spent_on, v.valid_from, v.valid_to,
                 snippet(unit_fts, 0, '', '', ' … ', 32) AS snippet
                 FROM unit_fts JOIN unit u ON u.id=unit_fts.rowid
                 JOIN version v ON v.bwb_id=u.bwb_id AND v.label=u.label
                 JOIN regulation r ON r.bwb_id=u.bwb_id
                 WHERE unit_fts MATCH ? AND (r.ended_on IS NULL OR r.ended_on='' OR v.valid_from<=r.ended_on)
                 AND (r.ended_on IS NULL OR r.ended_on='' OR r.ended_on>=?)'''
        args = [terms, str(on)]
        if upcoming:
            sql += ' AND (v.valid_from>? OR (v.valid_from<=? AND v.valid_to>=?))'
            args += [str(on)] * 3
        else:
            sql += ' AND v.valid_from<=? AND v.valid_to>=?'
            args += [str(on)] * 2
        for column, value in (('kind', kind), ('authority', authority)):
            if value is not None:
                sql += f' AND r.{column}=?'
                args.append(value)
        sql += ' ORDER BY rank, u.id'
        hits = []
        for row in self._index(sql, args):
            standing = bwbxml.standing(row['status'], row['in_force_from'], on)
            future = row['valid_from'] > str(on)
            if standing == 'vervallen' or (upcoming and not (future or standing == 'nogniet')) or (not upcoming and standing not in ('goed', 'started')):
                continue
            end = min(row['valid_to'], row['ended_on'] or row['valid_to'])
            hits.append(Hit(row['bwb_id'], row['title'], row['label'], _date(row['valid_from']),
                            _date(end), row['stam_id'], row['unit_label'], row['heading'], row['status'],
                            row['snippet'], row['in_force_from'], len(row['images'].split()), row['inside'], _date(row['spent_on'])))
            if len(hits) >= limit:
                break
        return hits

    def find_regulations(self, name: str, *, kind: str | None = None,
                         authority: str | None = None, limit: int = 5) -> list[RegRow]:
        terms = _terms(name)
        if not terms:
            return []
        sql = '''SELECT r.* FROM regulation_fts JOIN regulation r ON r.rowid=regulation_fts.rowid
                 WHERE regulation_fts MATCH ?'''
        args = [terms]
        for column, value in (('kind', kind), ('authority', authority)):
            if value is not None:
                sql += f' AND r.{column}=?'
                args.append(value)
        sql += ' ORDER BY rank, r.rowid LIMIT ?'
        return [_reg(row) for row in self._index(sql, args + [limit])]

    def regulation(self, bwb_id: str) -> RegRow | None:
        row = self.conn.execute('SELECT * FROM regulation WHERE bwb_id=?', (bwb_id,)).fetchone()
        return _reg(row) if row else None

    def versions(self, bwb_id: str) -> list[StoredVersion]:
        rows = self.conn.execute('''SELECT v.*, r.ended_on FROM version v JOIN regulation r ON r.bwb_id=v.bwb_id
             WHERE v.bwb_id=? AND (r.ended_on IS NULL OR r.ended_on='' OR v.valid_from<=r.ended_on)
             ORDER BY v.valid_from''', (bwb_id,))
        return [_version(row) for row in rows]

    def version_on(self, bwb_id: str, on: date) -> StoredVersion | None:
        return next((v for v in self.versions(bwb_id) if v.valid_from <= on <= v.valid_to), None)

    def nothing_in_force(self, bwb_id: str, on: date) -> bool:
        version = self.version_on(bwb_id, on)
        units = self.units(bwb_id, version.label) if version else []
        return bool(units) and all(bwbxml.standing(u.status, u.in_force_from, on) not in ('goed', 'started') for u in units)

    def _eligible_version(self, bwb_id: str, label: str) -> bool:
        return any(v.label == label for v in self.versions(bwb_id))

    def units(self, bwb_id: str, label: str, *, number: str | None = None,
              stam_id: str | None = None) -> list[bwbxml.Unit]:
        if not self._eligible_version(bwb_id, label):
            return []
        sql = 'SELECT * FROM unit WHERE bwb_id=? AND label=?'
        args = [bwb_id, label]
        for column, value in (('number', number), ('stam_id', stam_id)):
            if value is not None:
                sql += f' AND {column}=?'
                args.append(value)
        return [_unit(row) for row in self.conn.execute(sql + ' ORDER BY seq', args)]

    def units_between(self, bwb_id: str, label: str, first_stam_id: str, last_stam_id: str) -> list[bwbxml.Unit]:
        units = self.units(bwb_id, label)
        first = next((i for i, u in enumerate(units) if u.stam_id == first_stam_id), None)
        last = next((i for i, u in enumerate(units) if u.stam_id == last_stam_id), None)
        return units[first:last + 1] if first is not None and last is not None and first <= last else []

    def outline(self, bwb_id: str, label: str) -> list[bwbxml.OutlineRow]:
        if not self._eligible_version(bwb_id, label):
            return []
        return [bwbxml.OutlineRow(r['path'], r['depth'], r['row_label'], r['heading'], r['stam_id'])
                for r in self.conn.execute('SELECT * FROM outline WHERE bwb_id=? AND label=? ORDER BY seq', (bwb_id, label))]


def data_dir() -> Path:
    return Path(os.environ['CLAUDE_PLUGIN_DATA']) if os.environ.get('CLAUDE_PLUGIN_DATA') else Path(__file__).resolve().parent.parent / 'data'


_store = None
_identity = None


def reset() -> None:
    global _store, _identity
    _store = _identity = None


def current() -> Store | None:
    global _store, _identity
    path = data_dir() / STORE_NAME
    try:
        stat = path.stat()
    except FileNotFoundError:
        reset()
        return None
    except OSError as exc:
        raise schema.StoreUnreadable(reason(exc)) from exc
    identity = (stat.st_ino, stat.st_size, stat.st_mtime_ns)
    if _store is None or identity != _identity:
        reset()
        _store = Store(path)
        _identity = _store.identity
    return _store
