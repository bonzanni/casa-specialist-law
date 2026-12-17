from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
import json
from pathlib import Path
import sqlite3
from typing import Iterable

from lawcore.versions import Version
from lawcore.bwbxml import Parsed
from lawcore.reasons import reason

SCHEMA_VERSION = 1


class StoreError(Exception):
    def __init__(self, *args, snapshot_date=None):
        super().__init__(*args)
        self.snapshot_date = snapshot_date


class StoreNewer(Exception):
    pass


class StoreUnreadable(Exception):
    pass


VersionRow = tuple[str, str, str, str, str]


@dataclass(frozen=True)
class StoreInfo:
    schema_version: int
    snapshot_date: str
    built_at: str
    parser_revision: str
    regulations: int
    versions: int
    units: int


def create_store(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.executescript('''
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE regulation(bwb_id TEXT PRIMARY KEY, title TEXT, kind TEXT, authority TEXT,
            abbreviations TEXT, other_titles TEXT, areas TEXT, ended_on TEXT, wti_changed TEXT, spent_on TEXT DEFAULT '');
        CREATE TABLE version(bwb_id TEXT, label TEXT, valid_from TEXT, valid_to TEXT, seen_from TEXT,
            fingerprint TEXT, text_sha512 TEXT, PRIMARY KEY(bwb_id, label));
        CREATE TABLE unit(id INTEGER PRIMARY KEY, bwb_id TEXT, label TEXT, stam_id TEXT, path TEXT,
            kind TEXT, unit_label TEXT, number TEXT, heading TEXT, status TEXT, in_force_from TEXT,
            seq INTEGER, text TEXT, images TEXT DEFAULT '', inside TEXT DEFAULT '');
        CREATE TABLE outline(bwb_id TEXT, label TEXT, seq INTEGER, path TEXT, depth INTEGER,
            row_label TEXT, heading TEXT, stam_id TEXT);
        CREATE VIRTUAL TABLE unit_fts USING fts5(text, heading, unit_label, content='unit',
            content_rowid='id', tokenize='unicode61 remove_diacritics 2');
        CREATE VIRTUAL TABLE regulation_fts USING fts5(title, abbreviations, other_titles,
            content='regulation', tokenize='unicode61 remove_diacritics 2');
    ''')
    return conn


_DAY_COLUMNS = {
    'regulation': {'ended_on': (None, ''), 'spent_on': ('',)},
    'version': {'valid_from': (), 'valid_to': (), 'seen_from': ()},
    'unit': {'in_force_from': ('',)},
}


def _require_day(table, field, value):
    if value not in _DAY_COLUMNS[table][field] and not valid_day(value):
        raise ValueError(f'invalid {field}')


def _version_days(version):
    days = []
    for field in _DAY_COLUMNS['version']:
        value = str(getattr(version, field))
        _require_day('version', field, value)
        days.append(value)
    return days


def put_regulation(conn, *, bwb_id: str, title: str, kind: str, authority: str,
                   abbreviations: list[str], other_titles: list[str], areas: list[str],
                   ended_on: str | None, wti_changed: str = '', spent_on: str = '') -> None:
    _require_day('regulation', 'ended_on', ended_on)
    _require_day('regulation', 'spent_on', spent_on)
    conn.execute('''INSERT INTO regulation VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(bwb_id) DO UPDATE SET title=excluded.title, kind=excluded.kind,
        authority=excluded.authority, abbreviations=excluded.abbreviations,
        other_titles=excluded.other_titles, areas=excluded.areas, ended_on=excluded.ended_on,
        wti_changed=excluded.wti_changed, spent_on=excluded.spent_on''',
        (bwb_id, title, kind, authority, json.dumps(abbreviations, ensure_ascii=False),
         json.dumps(other_titles, ensure_ascii=False), json.dumps(areas, ensure_ascii=False),
         ended_on, wti_changed, spent_on))


def put_version(conn, *, bwb_id: str, version: Version, parsed: Parsed | None, text_sha512: str) -> int:
    days = _version_days(version)
    if parsed is not None:
        for unit in parsed.units:
            _require_day('unit', 'in_force_from', unit.in_force_from)
    conn.execute('INSERT OR REPLACE INTO version VALUES (?, ?, ?, ?, ?, ?, ?)',
                 (bwb_id, version.label, *days, version.fingerprint, text_sha512))
    for table in ('unit', 'outline'):
        conn.execute(f'DELETE FROM {table} WHERE bwb_id=? AND label=?', (bwb_id, version.label))
    if parsed is None:
        return 0
    conn.executemany('''INSERT INTO unit(bwb_id, label, stam_id, path, kind, unit_label, number,
        heading, status, in_force_from, seq, text, images, inside) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        ((bwb_id, version.label, u.stam_id, u.path, u.kind, u.label, u.number, u.heading,
          u.status, u.in_force_from, n, u.text, ' '.join(u.images), u.inside) for n, u in enumerate(parsed.units)))
    conn.executemany('INSERT INTO outline VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
        ((bwb_id, version.label, n, r.path, r.depth, r.label, r.heading, r.stam_id)
         for n, r in enumerate(parsed.outline)))
    return len(parsed.units)


def refresh_version(conn, *, bwb_id: str, version: Version) -> int:
    days = _version_days(version)
    row = conn.execute('SELECT fingerprint FROM version WHERE bwb_id=? AND label=?', (bwb_id, version.label)).fetchone()
    if row is None or row[0] != version.fingerprint:
        raise StoreError('version list entry differs')
    conn.execute('UPDATE version SET valid_from=?, valid_to=?, seen_from=? WHERE bwb_id=? AND label=?',
                 (*days, bwb_id, version.label))
    return conn.execute('SELECT COUNT(*) FROM unit WHERE bwb_id=? AND label=?', (bwb_id, version.label)).fetchone()[0]


def drop_versions(conn, bwb_id: str, keep_labels: set[str]) -> None:
    labels = [r[0] for r in conn.execute('SELECT label FROM version WHERE bwb_id=?', (bwb_id,)) if r[0] not in keep_labels]
    for label in labels:
        for table in ('unit', 'outline', 'version'):
            conn.execute(f'DELETE FROM {table} WHERE bwb_id=? AND label=?', (bwb_id, label))


def version_rows(conn, bwb_ids: Iterable[str] | None = None) -> set[VersionRow]:
    rows = conn.execute('SELECT bwb_id, label, valid_from, valid_to, fingerprint FROM version')
    ids = None if bwb_ids is None else set(bwb_ids)
    return {tuple(row) for row in rows if ids is None or row[0] in ids}


def finalize(conn, *, snapshot_date: str, inventory_date: str, built_at: str, parser_revision: str) -> StoreInfo:
    for table in ('unit_fts', 'regulation_fts'):
        conn.execute(f"INSERT INTO {table}({table}) VALUES('rebuild')")
    counts = [conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0] for table in ('regulation', 'version', 'unit')]
    meta = dict(schema_version=SCHEMA_VERSION, snapshot_date=snapshot_date, inventory_date=inventory_date,
                built_at=built_at, parser_revision=parser_revision, regulations=counts[0], versions=counts[1], units=counts[2])
    conn.executemany('INSERT OR REPLACE INTO meta VALUES (?, ?)', meta.items())
    conn.commit()
    conn.execute('PRAGMA journal_mode=DELETE')
    return StoreInfo(SCHEMA_VERSION, snapshot_date, built_at, parser_revision, *counts)


def _read_magic(path):
    with open(path, 'rb') as f:
        return f.read(16)


def _readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)


def _translate(exc):
    code = getattr(exc, 'sqlite_errorcode', 0) & 255
    if isinstance(exc, OSError) or code in (sqlite3.SQLITE_IOERR, sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_PERM, sqlite3.SQLITE_READONLY):
        raise StoreUnreadable(reason(exc)) from exc
    raise StoreError(reason(exc)) from exc


def valid_day(value) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def valid_build_time(value) -> bool:
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").isoformat() + "Z" == value
    except (TypeError, ValueError):
        return False


def _check_dates(meta):
    if not valid_day(meta.get('snapshot_date')):
        raise StoreError('invalid snapshot_date')
    if not valid_build_time(meta.get('built_at')):
        raise StoreError('invalid built_at', snapshot_date=meta['snapshot_date'])


def _identity_fields(path: Path, query: str) -> dict:
    try:
        with closing(_readonly(path)) as conn:
            return dict(conn.execute(query))
    except (OSError, sqlite3.Error) as exc:
        code = getattr(exc, 'sqlite_errorcode', 0) & 255
        if isinstance(exc, OSError) or code in (sqlite3.SQLITE_IOERR, sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_PERM, sqlite3.SQLITE_READONLY):
            raise StoreUnreadable(reason(exc)) from exc
        return {}


def identity(path: Path) -> tuple[int, str, str] | None:
    meta = _identity_fields(path, "SELECT key, value FROM meta WHERE key IN ('schema_version', 'snapshot_date', 'built_at')")
    if 'snapshot_date' not in meta or 'built_at' not in meta:
        return None
    _check_dates(meta)
    try:
        return int(meta['schema_version']), meta['snapshot_date'], meta['built_at']
    except (KeyError, ValueError, TypeError):
        return None


def installed_build_time(path: Path) -> str | None:
    meta = _identity_fields(path, "SELECT key, value FROM meta NOT INDEXED WHERE key='built_at'")
    built = meta.get('built_at')
    return built if valid_build_time(built) else None


_COLUMNS = {
    'meta': 'key value',
    'regulation': 'bwb_id title kind authority abbreviations other_titles areas ended_on wti_changed spent_on',
    'version': 'bwb_id label valid_from valid_to seen_from fingerprint text_sha512',
    'unit': 'id bwb_id label stam_id path kind unit_label number heading status in_force_from seq text images inside',
    'outline': 'bwb_id label seq path depth row_label heading stam_id',
    'unit_fts': 'text heading unit_label',
    'regulation_fts': 'title abbreviations other_titles',
}


def check_store(path: Path, *, index: bool = False) -> StoreInfo:
    try:
        if _read_magic(path) != b'SQLite format 3\x00':
            raise StoreError('not a SQLite store')
        with closing(_readonly(path)) as conn:
            try:
                row = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
                schema = int(row[0])
            except (IndexError, ValueError, TypeError) as exc:
                raise StoreError('missing or invalid schema version') from exc
            if schema > SCHEMA_VERSION:
                raise StoreNewer(f'newer schema {schema}')
            with open(path, 'rb') as f:
                header = f.read(32)
                f.seek(0, 2)
                size = f.tell()
            if len(header) < 32:
                raise StoreError('incomplete SQLite header')
            page_size = int.from_bytes(header[16:18], 'big')
            if page_size == 1:
                page_size = 65536
            page_count = int.from_bytes(header[28:32], 'big')
            if size != page_size * page_count:
                raise StoreError('SQLite file size mismatch')
            if schema != SCHEMA_VERSION:
                raise StoreError('unsupported schema version')
            meta = dict(conn.execute('SELECT key, value FROM meta'))
            for table, columns in _COLUMNS.items():
                row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
                if not row:
                    raise StoreError(f'missing table {table}')
                if table.endswith('_fts') and 'using fts5' not in ' '.join(row[0].lower().split()):
                    raise StoreError(f'{table} is not an FTS5 index')
                actual = {r[1] for r in conn.execute(f'PRAGMA table_info({table})')}
                if not set(columns.split()) <= actual:
                    raise StoreError(f'missing columns in {table}')
            _check_dates(meta)
            if not valid_day(meta.get('inventory_date')):
                raise StoreError('invalid inventory_date')
            if not meta.get('parser_revision'):
                raise StoreError('missing parser_revision')
            counts = []
            for key, table in (('regulations', 'regulation'), ('versions', 'version'), ('units', 'unit')):
                count = conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                if meta.get(key) != str(count):
                    raise StoreError(f'{key} count mismatch')
                counts.append(count)
            for table, count in (('unit_fts', counts[2]), ('regulation_fts', counts[0])):
                if conn.execute(f'SELECT COUNT(*) FROM {table}_docsize').fetchone()[0] != count:
                    raise StoreError(f'{table} index count mismatch')
            for table in ('unit', 'outline'):
                if conn.execute(f'SELECT 1 FROM {table} t LEFT JOIN version v ON t.bwb_id=v.bwb_id AND t.label=v.label WHERE v.bwb_id IS NULL LIMIT 1').fetchone():
                    raise StoreError(f'{table} without version')
            if conn.execute('SELECT 1 FROM version v LEFT JOIN regulation r ON v.bwb_id=r.bwb_id WHERE r.bwb_id IS NULL LIMIT 1').fetchone():
                raise StoreError('version without regulation')
            if conn.execute("SELECT 1 FROM unit u JOIN version v ON u.bwb_id=v.bwb_id AND u.label=v.label WHERE v.text_sha512='' LIMIT 1").fetchone():
                raise StoreError('units without text')
            if conn.execute('''SELECT 1 FROM version a JOIN version b ON a.bwb_id=b.bwb_id AND a.label < b.label
                AND a.valid_from <= b.valid_to AND b.valid_from <= a.valid_to LIMIT 1''').fetchone():
                raise StoreError('versions share a day')
            info = StoreInfo(schema, meta['snapshot_date'], meta['built_at'], meta['parser_revision'], *counts)
        if index:
            with closing(sqlite3.connect(path)) as conn:
                conn.create_function('valid_day', 1, valid_day)
                for table, fields in _DAY_COLUMNS.items():
                    for field, allowed in fields.items():
                        exclusions = ''.join(f' AND {field} IS NOT ?' for _ in allowed)
                        sql = f'SELECT 1 FROM {table} WHERE NOT valid_day({field}){exclusions} LIMIT 1'
                        if conn.execute(sql, allowed).fetchone():
                            raise StoreError(f'invalid {table}.{field}')
                for table in ('unit_fts', 'regulation_fts'):
                    try:
                        conn.execute(f"INSERT INTO {table}({table}, rank) VALUES('integrity-check', 1)")
                    except sqlite3.DatabaseError as exc:
                        code = getattr(exc, 'sqlite_errorcode', 0) & 255
                        if code in (sqlite3.SQLITE_IOERR, sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_PERM, sqlite3.SQLITE_READONLY):
                            raise
                        raise StoreError(f'{table} index integrity check failed') from exc
        return info
    except (OSError, sqlite3.Error) as exc:
        _translate(exc)
