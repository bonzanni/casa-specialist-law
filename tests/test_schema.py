import dataclasses
from datetime import date
import sqlite3

import pytest

from lawcore import bwbxml, schema as s
from helpers import BW2, RULE, a_version, build_store, new_store_with_bw2


def raising(exc):
    def fail(*args, **kwargs):
        raise exc
    return fail


SHA = "ab" * 64
def test_round_trip(tmp_path):
    path = build_store(tmp_path, snapshot_date="2026-12-14")
    info = s.check_store(path)
    assert (info.schema_version, info.snapshot_date, info.built_at, info.regulations, info.versions) == (1, "2026-12-14", "2026-12-14T03:00:00Z", 2, 2)
    assert info.units == len(BW2.units) + len(RULE.units) and info.parser_revision == bwbxml.parser_revision()

def test_put_version_replaces_units(tmp_path):
    conn = new_store_with_bw2(tmp_path)
    first, *rest = BW2.units                                              # another text under the same label: one provision gone, one changed
    other = dataclasses.replace(BW2, units=(dataclasses.replace(rest[0], text="ANDERE TEKST"), *rest[1:]))
    assert s.put_version(conn, bwb_id="BWBR0003045", version=a_version("2026-07-01_0"), parsed=other, text_sha512="cd" * 64) == len(BW2.units) - 1
    rows = conn.execute("SELECT stam_id, text FROM unit WHERE bwb_id = 'BWBR0003045' ORDER BY seq").fetchall()
    assert rows == [(u.stam_id, u.text) for u in other.units] and first.stam_id not in {r[0] for r in rows}
    assert conn.execute("SELECT text_sha512 FROM version WHERE label = '2026-07-01_0'").fetchone()[0] == "cd" * 64

def test_refresh_rewrites_the_dates_and_keeps_the_text(tmp_path):
    conn = new_store_with_bw2(tmp_path)                                   # 2026-07-01_0, open end
    closed = a_version("2026-07-01_0", valid_to=date(2026, 12, 31))
    kept = "SELECT stam_id, text FROM unit WHERE bwb_id = 'BWBR0003045' ORDER BY seq"; before = conn.execute(kept).fetchall()
    assert s.refresh_version(conn, bwb_id="BWBR0003045", version=closed) == len(BW2.units)
    assert ("BWBR0003045", "2026-07-01_0", "2026-07-01", "2026-12-31", a_version("2026-07-01_0").fingerprint) in s.version_rows(conn)
    assert conn.execute(kept).fetchall() == before and before[0][1] == BW2.units[0].text
    assert conn.execute("SELECT text_sha512 FROM version WHERE label = '2026-07-01_0'").fetchone()[0] == SHA

def test_refresh_refuses_a_changed_list_entry(tmp_path):
    conn = new_store_with_bw2(tmp_path)
    for other in (dict(listed_sha512="cd" * 64), dict(changed="2026-12-15T06:00:00+01:00")):
        with pytest.raises(s.StoreError, match="entry"):
            s.refresh_version(conn, bwb_id="BWBR0003045", version=a_version("2026-07-01_0", **other))

def test_a_version_without_text_is_a_row_without_units(tmp_path):
    path = build_store(tmp_path, extra_version_without_text="2027-01-01_0")
    assert s.check_store(path, index=True).versions == 3
    c = sqlite3.connect(path)
    assert c.execute("SELECT text_sha512 FROM version WHERE label='2027-01-01_0'").fetchone()[0] == ""
    assert c.execute("SELECT COUNT(*) FROM unit WHERE label='2027-01-01_0'").fetchone()[0] == 0

@pytest.mark.parametrize("damage, message", [
    ("DROP TABLE outline", "outline"),
    ("UPDATE meta SET value='0' WHERE key='schema_version'", "schema"),
    ("UPDATE meta SET value='1' WHERE key='units'", "count"),
    ("DELETE FROM meta WHERE key='built_at'", "built_at"),
    ("DELETE FROM meta WHERE key='parser_revision'", "parser_revision"),
    ("DROP TABLE unit_fts", "unit_fts"),
    ("DELETE FROM version WHERE bwb_id='BWBR0031268'; UPDATE meta SET value = value - 1 WHERE key='versions'", "version"),
    ("UPDATE version SET text_sha512='' WHERE bwb_id='BWBR0003045'", "text"),
    ("INSERT INTO version(bwb_id, label, valid_from, valid_to, seen_from, fingerprint, text_sha512) "
     "VALUES ('BWBR0003045', '2000-01-01_0', '2000-01-01', '9999-12-31', '2000-01-01', 'ab', ''); "
     "UPDATE meta SET value = value + 1 WHERE key='versions'", "share a day"),
    ("INSERT INTO unit_fts(unit_fts, rowid, text, heading, unit_label) "
     "SELECT 'delete', id, text, heading, unit_label FROM unit LIMIT 1", "index"),
])
def test_check_refuses_a_damaged_store(tmp_path, damage, message):
    path = build_store(tmp_path); c = sqlite3.connect(path); c.executescript(damage); c.commit(); c.close()
    with pytest.raises(s.StoreError, match=message):
        s.check_store(path)                                  # read-only is enough for each of these

def test_a_store_of_a_later_schema_is_newer_not_damaged(tmp_path):
    path = build_store(tmp_path); c = sqlite3.connect(path)
    c.executescript("UPDATE meta SET value='2' WHERE key='schema_version'; DROP TABLE outline"); c.commit(); c.close()
    with pytest.raises(s.StoreNewer):
        s.check_store(path)
    assert not issubclass(s.StoreNewer, s.StoreError)

def test_an_index_row_with_another_text_needs_the_index_check(tmp_path):
    path = build_store(tmp_path); c = sqlite3.connect(path)
    c.execute("INSERT INTO unit_fts(unit_fts, rowid, text, heading, unit_label) SELECT 'delete', id, text, heading, unit_label FROM unit WHERE id = 1")
    c.execute("INSERT INTO unit_fts(rowid, text, heading, unit_label) SELECT id, 'heel andere tekst', heading, unit_label FROM unit WHERE id = 1")
    c.commit(); c.close()
    s.check_store(path)                                      # the read-only checks cannot see it
    with pytest.raises(s.StoreError, match="index"):
        s.check_store(path, index=True)

def test_the_index_check_passes_on_a_sound_store_and_leaves_the_file_alone(tmp_path):
    path = build_store(tmp_path); before = path.read_bytes()
    assert s.check_store(path, index=True).units > 0
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir()) == [path.name]

def test_the_plain_check_works_on_a_file_that_cannot_be_written(tmp_path):
    path = build_store(tmp_path); path.chmod(0o444); tmp_path.chmod(0o555)
    try:
        assert s.check_store(path).units > 0
    finally:
        tmp_path.chmod(0o755)

def test_a_content_row_that_was_never_indexed_is_caught(tmp_path):
    path = build_store(tmp_path); c = sqlite3.connect(path)
    c.execute("INSERT INTO unit(bwb_id, label, stam_id, path, kind, unit_label, number, heading, status, in_force_from, seq, text) "
              "SELECT bwb_id, label, 'x', path, kind, unit_label, number, heading, status, in_force_from, 9999, 'nooit geindexeerd' FROM unit LIMIT 1")
    c.execute("UPDATE meta SET value = value + 1 WHERE key='units'"); c.commit(); c.close()
    with pytest.raises(s.StoreError, match="index"):
        s.check_store(path)

def test_check_refuses_a_file_that_is_not_sqlite(tmp_path):
    p = tmp_path / "law.sqlite"; p.write_bytes(b"<html>")
    with pytest.raises(s.StoreError):
        s.check_store(p)

def test_a_file_that_cannot_be_read_is_not_called_damaged(tmp_path, monkeypatch):
    path = build_store(tmp_path)
    monkeypatch.setattr(s, "_read_magic", raising(OSError("Input/output error")))   # the first read check_store makes
    with pytest.raises(s.StoreUnreadable):
        s.check_store(path)


@pytest.mark.parametrize('removed', [1, 100])
@pytest.mark.parametrize('index', [False, True])
def test_check_refuses_truncated_store(tmp_path, removed, index):
    path = build_store(tmp_path)
    data = path.read_bytes()
    path.write_bytes(data[:-removed])
    with pytest.raises(s.StoreError):
        s.check_store(path, index=index)


@pytest.mark.parametrize('index', [False, True])
def test_newer_schema_is_classified_before_other_metadata(tmp_path, index):
    path = build_store(tmp_path)
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE meta SET value='2' WHERE key='schema_version'")
        conn.execute("UPDATE meta SET value=CAST(x'80' AS TEXT) WHERE key='parser_revision'")
    with pytest.raises(s.StoreNewer):
        s.check_store(path, index=index)


@pytest.mark.parametrize('reader', [s.check_store, s.identity])
@pytest.mark.parametrize('key, value', [
    ('built_at', '2026-12-14\n03:00:00Z'),
    ('built_at', '2026-12-14T03:00:00.500Z'),
    ('built_at', '2026-12-14T03:00:00+00:00'),
    ('built_at', '2026-12-14T24:00:00Z'),
    ('snapshot_date', '2026-13-01'),
    ('snapshot_date', None),
    ('snapshot_date', ''),
    ('built_at', None),
    ('built_at', ''),
])
def test_malformed_store_dates(tmp_path, reader, key, value):
    path = build_store(tmp_path)
    with sqlite3.connect(path) as conn:
        conn.execute('UPDATE meta SET value=? WHERE key=?', (value, key))
    with pytest.raises(s.StoreError, match=key):
        reader(path)


def test_malformed_store_inventory_date(tmp_path):
    path = build_store(tmp_path)
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE meta SET value='2026-02-30' WHERE key='inventory_date'")
    with pytest.raises(s.StoreError, match='inventory_date'):
        s.check_store(path)


@pytest.mark.parametrize('change', ['truncate', 'append'])
@pytest.mark.parametrize('index', [False, True])
def test_newer_schema_is_classified_before_file_length(tmp_path, change, index):
    path = build_store(tmp_path)
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE meta SET value='2' WHERE key='schema_version'")
    data = path.read_bytes()
    path.write_bytes(data[:-1] if change == 'truncate' else data + b'\x00')
    with pytest.raises(s.StoreNewer):
        s.check_store(path, index=index)


@pytest.mark.parametrize("field", ["ended_on", "spent_on"])
def test_regulation_writer_requires_calendar_day(tmp_path, field):
    conn = s.create_store(tmp_path / "law.sqlite")
    days = dict(ended_on=None, spent_on="")
    days[field] = "20261230"
    with pytest.raises(ValueError, match=field):
        s.put_regulation(conn, bwb_id="BWBR0049677", title="Regeling", kind="regeling",
                         authority="", abbreviations=[], other_titles=[], areas=[], **days)


@pytest.mark.parametrize("field", ["valid_from", "valid_to", "seen_from"])
@pytest.mark.parametrize("writer", [s.put_version, s.refresh_version])
def test_version_writers_require_calendar_day(tmp_path, field, writer):
    conn = new_store_with_bw2(tmp_path)
    version = a_version("2026-07-01_0", **{field: "20261230"})
    extra = dict(parsed=BW2, text_sha512=SHA) if writer is s.put_version else {}
    with pytest.raises(ValueError, match=field):
        writer(conn, bwb_id="BWBR0003045", version=version, **extra)


def test_unit_writer_requires_calendar_day(tmp_path):
    conn = new_store_with_bw2(tmp_path)
    unit = dataclasses.replace(BW2.units[0], in_force_from="20261230")
    with pytest.raises(ValueError, match="in_force_from"):
        s.put_version(conn, bwb_id="BWBR0003045", version=a_version("2026-07-01_0"),
                      parsed=dataclasses.replace(BW2, units=(unit,)), text_sha512=SHA)


@pytest.mark.parametrize("table,field,value", [
    ("regulation", "ended_on", "20261230"),
    ("regulation", "spent_on", "2026-02-30"),
    ("version", "valid_from", "20261230"),
    ("version", "valid_to", None),
    ("version", "seen_from", ""),
    ("unit", "in_force_from", "20261230"),
])
def test_whole_check_requires_calendar_day(tmp_path, table, field, value):
    path = build_store(tmp_path)
    with sqlite3.connect(path) as conn:
        conn.execute(f"UPDATE {table} SET {field}=? WHERE rowid=(SELECT max(rowid) FROM {table})", (value,))
    s.check_store(path)
    with pytest.raises(s.StoreError, match=field):
        s.check_store(path, index=True)
