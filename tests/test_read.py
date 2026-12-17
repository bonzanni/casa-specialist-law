from datetime import date, datetime, timezone
from io import BytesIO
import re
import sqlite3

import pytest

from helpers import (FIX, LONG_ARTICLE_TEXT, MANIFEST, MANIFEST_LONG, MANIFEST_NESTED,
                     VERSION_2012, VERSION_2020, VERSION_CURRENT, VERSION_LONG, VERSION_NEW,
                     a_version, build_long_store, build_store, finish_reader_store, manifest_for,
                     manifest_rows, manifest_url, version_url, xml_2012_excerpt, xml_2020,
                     xml_long, xml_new, xml_other_regulation)
from lawcore import bwbxml, official as o, schema
from store import Store
import read as r


@pytest.fixture
def serving(monkeypatch):
    def serve(responses):
        asked = []

        def open_response(request, timeout):
            url = request.full_url
            asked.append(url)
            data = responses.get(url, OSError("down"))
            if isinstance(data, Exception):
                raise data
            # The brief uses the new text for both a new label and a republication.
            if url == VERSION_CURRENT and data == xml_new():
                data = xml_new("2026-07-01_0")
            response = BytesIO(data)
            response.status = 200
            response.headers = {"Content-Length": str(len(data))}
            return response

        monkeypatch.setattr(o, "_urlopen", open_response)
        return asked
    return serve


@pytest.fixture
def store(tmp_path):
    path = build_store(tmp_path)
    with sqlite3.connect(path) as conn:
        conn.execute("""INSERT INTO unit(bwb_id, label, stam_id, path, kind, unit_label,
                     number, heading, status, in_force_from, seq, text)
                     VALUES ('BWBR0003045', '2026-07-01_0', '900', '/Bijlage/Artikel335',
                     'artikel', 'Artikel 335', '335', 'Bijlage', 'goed', '', 100, 'Bijlage.')""")
        finish_reader_store(conn)
    conn.close()
    return Store(path)


@pytest.fixture
def store_with_ended_regulation(tmp_path):
    path = build_store(tmp_path)
    with sqlite3.connect(path) as conn:
        schema.put_regulation(conn, bwb_id="BWBR0000009", title="Oude wet", kind="wet",
                              authority="", abbreviations=[], other_titles=[], areas=[],
                              ended_on="2026-06-30")
        finish_reader_store(conn)
    conn.close()
    return Store(path)


@pytest.fixture
def store_with_long_regulation(tmp_path):
    return Store(build_long_store(tmp_path))


def body_of(out):
    return out.split("\n", 1)[1].split("\ncut at ", 1)[0].split("\nversion ", 1)[0]


def outline_rows_of(out):
    return re.findall(r"^Artikel \d+[a-z]?", out, re.MULTILINE)


T = dict(today=date(2026, 12, 16), now=datetime(2026, 12, 16, 18, 3, tzinfo=timezone.utc))
def art(store, **kw):
    kw.setdefault("stam_id", None); kw.setdefault("article", None); kw.setdefault("on", T["today"])
    return r.get_article(store, regulation=kw.pop("regulation", "BWBR0003045"), **kw, **T)

def test_text_from_the_store_after_a_fresh_check(store, serving):
    asked = serving({MANIFEST: manifest_for(store)})
    out = art(store, article="1")
    assert "bezitten rechtspersoonlijkheid" in out and "version 2026-07-01_0, applies 2026-07-01 to open" in out
    assert "version list checked 2026-12-16T18:03Z" in out and "text from the store" in out
    assert asked == [MANIFEST]

def test_whitespace_in_a_recent_timestamp_prevents_a_verified_read(serving):
    reg = "BWBR0046971"
    data = (FIX / "manifest_modern_small.xml").read_bytes()
    stamp = b"2022-07-28T06:18:42+02:00"
    changed = (FIX / "modern_small.xml").read_bytes().replace(b"subsidieplafond", b"GEWIJZIGD")
    asked = serving({manifest_url(reg): data.replace(stamp, b" " + stamp),
                     version_url("2022-07-27_0", reg): changed})
    out = art(None, regulation=reg, stam_id="16437223")
    assert "NOT VERIFIED" in out and "GEWIJZIGD" not in out
    assert asked == [manifest_url(reg)]


def test_search_and_read_the_sole_provision_of_a_decree(tmp_path, serving):
    reg = "BWBR0013300"
    decree = bwbxml.parse_toestand((FIX / "enig_artikel.xml").read_bytes())
    path = tmp_path / "law.sqlite"
    conn = schema.create_store(path)
    schema.put_regulation(conn, bwb_id=reg, title=decree.title, kind="besluit", authority="",
                          abbreviations=[], other_titles=[], areas=[], ended_on=None)
    schema.put_version(conn, bwb_id=reg, version=a_version("2002-03-01_0"),
                       parsed=decree, text_sha512="ab" * 64)
    finish_reader_store(conn)
    conn.close()
    st = Store(path)
    serving({manifest_url(reg): manifest_for(st, bwb_id=reg)})
    hit, = st.search("bodemsanering", on=T["today"])
    assert (hit.bwb_id, hit.stam_id) == (reg, "4095153")
    out = art(st, regulation=hit.bwb_id, stam_id=hit.stam_id)
    assert "€ 40.658.707,- beschikbaar is voor het verschaffen van garanties" in out
    assert "version 2002-03-01_0, applies 2002-03-01 to open" in out
    assert "version list checked 2026-12-16T18:03Z" in out and "text from the store" in out


def test_the_date_asked_about_never_leaves_the_box(store, serving):
    asked = serving({MANIFEST: manifest_for(store, older="2020-01-01_0"), VERSION_2020: xml_2020()})
    art(store, article="1", on=date(2021, 3, 9))
    assert asked == [MANIFEST, VERSION_2020] and not any("2021-03-09" in u for u in asked)

def test_a_version_newer_than_the_snapshot_is_fetched_live(store, serving):
    serving({MANIFEST: manifest_for(store, close_current_on="2026-12-14", newer="2026-12-15_0"), VERSION_NEW: xml_new()})
    out = art(store, article="1")
    assert "version 2026-12-15_0" in out and "text from the official repository" in out and "NIEUWE TEKST" in out

def test_same_label_with_a_changed_list_entry_is_read_live(store, serving):
    serving({MANIFEST: manifest_for(store, current_entry_changed=True), VERSION_CURRENT: xml_new()})
    assert "NIEUWE TEKST" in art(store, article="1")

def test_two_labels_for_one_start_date_uses_the_view_valid_today(store, serving):
    asked = serving({MANIFEST: manifest_rows([("2011-07-01_0", "2011-07-01", "2011-12-31", "2011-07-01", "2011-12-31"),
                                             ("2011-07-01_1", "2011-07-01", "2011-12-31", "2012-01-01", "9999-12-31")]),
                     version_url("2011-07-01_1"): xml_2012_excerpt(label="2011-07-01_1")})
    out = art(store, article="1", on=date(2011, 8, 1))
    assert asked[-1].endswith("BWBR0003045_2011-07-01_1.xml")
    assert "bezitten rechtspersoonlijkheid" in out and "version 2011-07-01_1, applies 2011-07-01 to 2011-12-31" in out

@pytest.mark.parametrize("failure", [OSError("down"), b"<html>503</html>", b"<work label='BWBR0003045'>"])
def test_unreachable_or_broken_list_gives_store_text_marked_unverified(store, serving, failure):
    serving({MANIFEST: failure})
    out = art(store, article="1")
    assert "bezitten rechtspersoonlijkheid" in out and "NOT VERIFIED since the snapshot of 2026-12-14" in out
    assert "version list checked" not in out

def test_offline_without_a_store_reports_nothing_can_be_read(serving):
    serving({MANIFEST: OSError("down")})
    for out in (art(None, article="1"), r.get_regulation(None, regulation="BWBR0003045", on=T["today"], **T)):
        assert out == ("could not reach the official source, and no law store is installed: "
                       "nothing can be read now (setup_law installs the store)\n"
                       "NOT VERIFIED: the official source could not be reached and no snapshot is installed")

def test_offline_and_a_date_the_store_does_not_cover_claims_nothing(store, serving):
    serving({MANIFEST: OSError("down")})
    out = art(store, article="1", on=date(2012, 6, 1))
    assert "holds no version" in out and "2026-07-01 to open" in out and "NOT VERIFIED" in out
    assert "first version starts" not in out and "bezitten" not in out

def test_offline_and_a_date_before_an_ended_regulation_ended(store_with_ended_regulation, serving):
    serving({manifest_url("BWBR0000009"): OSError("down")})
    for on in (date(2020, 1, 1), date(2026, 6, 30)):                       # before its end, and on its last day
        out = art(store_with_ended_regulation, regulation="BWBR0000009", article="1", on=on)
        assert "holds no text" in out and "ended on 2026-06-30 at the latest" in out and "NOT VERIFIED" in out

def test_offline_and_ended_in_the_snapshot_is_still_marked(store_with_ended_regulation, serving):
    serving({manifest_url("BWBR0000009"): OSError("down")})
    out = art(store_with_ended_regulation, regulation="BWBR0000009", article="1")
    assert "according to the snapshot" in out and "ended on 2026-06-30 at the latest" in out and "NOT VERIFIED" in out

@pytest.mark.parametrize("body", [OSError("reset"), xml_2020()[:3000], b"<html>error</html>"])
def test_a_failed_or_truncated_live_text_returns_no_article(store, serving, body):
    serving({MANIFEST: manifest_for(store, older="2020-01-01_0"), VERSION_2020: body})
    out = art(store, article="1", on=date(2021, 3, 9))
    assert "could not be read" in out and "bezitten" not in out

def test_a_withdrawn_regulation_whose_last_version_is_still_open_is_not_read_as_in_force(store, serving):
    asked = serving({manifest_url("BWBR0037916"): (FIX / "manifest_withdrawn_open.xml").read_bytes()})     # the real list
    out = art(store, regulation="BWBR0037916", article="1")
    assert "BWBR0037916 was withdrawn with effect from 2020-01-01; its last day was 2019-12-31" in out and len(asked) == 1

def test_a_withdrawal_that_works_back_is_told_with_both_dates(store, serving):
    serving({manifest_url("BWBR0030852"): (FIX / "manifest_withdrawn_back.xml").read_bytes()})        # the real list
    out = art(store, regulation="BWBR0030852", article="1")
    assert "was withdrawn with effect from 2017-10-26; its last day was 2017-10-25" in out and "2025-08-11" not in out
    assert "(Withdrawn on 2025-08-12, with effect back to and including 2017-10-26.)" in out
    assert "with effect from 2017-10-26" in art(store, regulation="BWBR0030852", article="1", on=date(2020, 1, 1))

def test_a_spent_regulation_is_never_read_without_the_caution(tmp_path, serving):          # the real list and text of BWBR0042998
    st = Store(build_store(tmp_path)); listed = manifest_url("BWBR0042998"); body = o.version_url("BWBR0042998", "2020-01-01_0")
    serving({listed: (FIX / "manifest_spent.xml").read_bytes(), body: (FIX / "spent.xml").read_bytes()})
    out = art(st, regulation="BWBR0042998", article="5"); lines = out.splitlines()
    note = next(i for i, l in enumerate(lines) if l.startswith("NOTE: the official source records this regulation as materially spent (materieel uitgewerkt) since 2022-01-01:"))
    assert note < next(i for i, l in enumerate(lines) if "restitutie" in l)                # the caution stands before the text
    assert "applies 2020-01-01 to open; recorded as materially spent since 2022-01-01" in out
    assert "materially spent from 2022-01-01" in art(st, regulation="BWBR0042998", article="5", on=date(2021, 6, 1))
    whole = r.get_regulation(st, regulation="BWBR0042998", on=T["today"], **T)
    assert "NOTE: the official source records this regulation as materially spent" in whole and "It took effect on 2020-01-01." in whole
    assert "materially spent" not in art(st, article="1")                                   # Book 2 has no such date

def test_a_spent_and_withdrawn_regulation_is_told_as_both(store, serving):                 # the real list of BWBR0037538
    serving({manifest_url("BWBR0037538"): (FIX / "manifest_spent_withdrawn.xml").read_bytes()})
    out = art(store, regulation="BWBR0037538", article="1")
    assert "was withdrawn with effect from 2021-01-01; its last day was 2020-12-31" in out and "(Withdrawn on 2022-02-26, with effect back to and including 2021-01-01.)" in out
    assert "materially spent (materieel uitgewerkt) since 2018-01-13" in out and "not withdrawn" not in out

def test_a_version_without_text_still_carries_what_the_list_says_of_the_regulation(store, serving):
    serving({MANIFEST: manifest_for(store, xml=False, spent="2022-01-01")})
    for out in (art(store, article="1"), r.get_regulation(store, regulation="BWBR0003045", on=T["today"], **T)):
        assert "offers no text" in out and "materially spent (materieel uitgewerkt) since 2022-01-01" in out

def test_offline_the_snapshot_says_that_a_regulation_is_spent(tmp_path, serving):
    st = Store(build_store(tmp_path, snapshot_date="2026-12-14", spent_on={"BWBR0003045": "2022-01-01"})); serving({MANIFEST: OSError("down")})
    for out in (art(st, article="1"), r.get_regulation(st, regulation="BWBR0003045", on=T["today"], **T)):
        assert "According to the snapshot of 2026-12-14: NOTE: the official source records this regulation as materially spent" in out and "NOT VERIFIED" in out

def test_an_offset_outside_the_text_is_refused(store, serving):
    serving({MANIFEST: manifest_for(store)})
    for bad in (-75, -1, 10**9):
        out = art(store, article="1", offset=bad)
        assert out.startswith("offset must be between 0 and ") and "Artikel 1" not in out

def test_a_withdrawal_back_to_the_first_day_gives_no_last_day(store, serving):
    serving({manifest_url("BWBR0047285"): (FIX / "manifest_withdrawn_whole.xml").read_bytes(),
             manifest_url("BWBR0020756"): (FIX / "manifest_withdrawn_gap.xml").read_bytes()})          # the real lists
    out = art(store, regulation="BWBR0047285", article="1")
    assert "was withdrawn with effect from 2023-01-01; the official list holds no text of it. Nothing of it applies" in out
    assert "last day" not in out and "2022-12-31" not in out and "(Withdrawn on 2023-01-04, with effect back to and including 2023-01-01.)" in out
    out = art(store, regulation="BWBR0020756", article="1")
    assert "with effect from 2016-07-14; the last text the official list holds of it ends on 2016-07-02" in out and "2016-07-13" not in out

def test_an_end_only_the_snapshot_records_is_not_passed_over(tmp_path, serving):
    st = Store(build_store(tmp_path, ended_on={"BWBR0003045": "2026-12-19"}))     # the list of regulations announced a withdrawal on 2026-12-20
    serving({MANIFEST: manifest_for(st)})                                         # the regulation's own list still has an open end and no withdrawal
    for on in (T["today"], date(2026, 12, 21)):
        for out in (art(st, article="1", on=on), r.get_regulation(st, regulation="BWBR0003045", on=on, **T)):
            assert out.startswith("THE OFFICIAL SOURCES DIFFER: the snapshot of") and "records 2026-12-19 as this regulation's last day" in out
    serving({MANIFEST: manifest_for(st, withdrawn="2026-12-20")})                 # now its own list says the same: nothing differs
    out = art(st, article="1")
    assert "SOURCES DIFFER" not in out and "to 2026-12-19; the regulation is withdrawn with effect from 2026-12-20" in out
    assert "was withdrawn with effect from 2026-12-20; its last day was 2026-12-19" in art(st, article="1", on=date(2026, 12, 21))

def test_two_official_ends_are_both_said_after_both_have_passed(tmp_path, serving):
    st = Store(build_store(tmp_path, ended_on={"BWBR0003045": "2026-12-19"}))     # the list of regulations: withdrawn on 2026-12-20
    serving({MANIFEST: manifest_for(st, withdrawn="2026-12-31")})                 # its own list: on 2026-12-31
    for out in (art(st, article="1", on=date(2027, 1, 1)), r.get_regulation(st, regulation="BWBR0003045", on=date(2027, 1, 1), **T)):
        assert out.startswith("THE OFFICIAL SOURCES DIFFER: the snapshot of") and "records 2026-12-19 as this regulation's last day" in out
        assert "was withdrawn with effect from 2026-12-31; its own list gives 2026-12-30 as its last day" in out and "its last day was" not in out
    assert art(st, article="1", on=date(2026, 12, 25)).startswith("THE OFFICIAL SOURCES DIFFER")      # and between the two days

def test_an_end_only_its_own_list_gives_is_followed_without_a_note(store, serving):            # the other direction: the store has no end
    serving({MANIFEST: manifest_for(store, withdrawn="2026-12-20")})
    out = art(store, article="1")
    assert "SOURCES DIFFER" not in out and "to 2026-12-19; the regulation is withdrawn with effect from 2026-12-20" in out
    assert "Nothing of it applies on 2026-12-21" in art(store, article="1", on=date(2026, 12, 21))

def test_a_list_that_stops_before_the_date_is_not_called_an_end(store, serving):
    serving({MANIFEST: manifest_rows([("2001-01-01_0", "2001-01-01", "2019-12-31", "2001-01-01", "9999-12-31")], commenced="2001-01-01")})
    out = art(store, article="1")
    assert "no text of Burgerlijk Wetboek Boek 2 for 2026-12-16" in out and "cover 2001-01-01 to 2019-12-31" in out
    assert "took effect on 2001-01-01" in out and "does not say whether" in out and "ended" not in out and "withdrawn" not in out

def test_a_version_that_applies_before_the_regulation_took_effect_is_read_from_the_real_files(store, serving):
    serving({manifest_url("BWBR0031268"): (FIX / "manifest_retroactive.xml").read_bytes(),
             version_url("2012-01-01_1", bwb_id="BWBR0031268"): (FIX / "policy_rule.xml").read_bytes()})
    out = art(store, regulation="BWBR0031268", article="3.1", on=date(2012, 1, 20))     # the listed digest is of another form: read unchecked
    assert "Hierbij machtig ik" in out and "version 2012-01-01_1, applies 2012-01-01 to 2012-02-13" in out
    assert "text from the official repository" in out and "stam 11665433" in out
    today = art(store, regulation="BWBR0031268", article="3.1")       # the fixture store calls this rule open-ended; the fresh list decides
    assert "withdrawn with effect from 2014-07-04" in today and "Hierbij machtig ik" not in today

def test_two_listed_versions_for_one_date_are_named(store, serving):
    serving({MANIFEST: manifest_rows([("2019-11-12_1", "2019-11-12", "2020-06-03", "2020-06-04", "9999-12-31"),
                                      ("2019-12-11_0", "2019-12-11", "9999-12-31", "2019-12-11", "9999-12-31")]),
             version_url("2019-11-12_1"): xml_2012_excerpt(label="2019-11-12_1")})
    out = art(store, article="1", on=date(2020, 1, 15))
    assert "version 2019-11-12_1" in out and "more than one version for 2020-01-15 and does not say which one applies" in out
    assert "Also listed: 2019-12-11_0" in out and "published last" not in out

def test_every_page_of_a_quoted_provision_says_what_it_stands_inside(tmp_path, serving, monkeypatch):
    st = Store(build_store(tmp_path, nested=True)); monkeypatch.setattr(r, "MAX_TEXT_CHARS", 200)     # BWBR0000021: stam 3 stands inside stam 2
    # MANIFEST_NESTED is the address of BWBR0000021's version list, as MANIFEST_LONG is that of BWBR0000003
    for source in ({MANIFEST_NESTED: manifest_for(st, bwb_id="BWBR0000021")}, {MANIFEST_NESTED: OSError("down")}):
        serving(source); first = art(st, regulation="BWBR0000021", stam_id="3")
        offset, same = re.search(r"offset=(\d+) same=(\S+)", first).groups()
        second = art(st, regulation="BWBR0000021", stam_id="3", offset=int(offset), same=same)
        assert "[this provision stands inside another one: stam 2]" in first and "[this provision stands inside another one" not in second
        for page in (first, second):
            assert "— stam 3 — STANDS INSIDE ANOTHER PROVISION (stam 2): READ THAT ONE FIRST" in page

def test_a_listed_version_without_text(store, serving):
    serving({MANIFEST: manifest_rows([("2026-07-01_0", "2026-07-01", "9999-12-31", "2026-07-01", "9999-12-31")], xml=False)})
    assert "offers no text" in art(store, article="1")

@pytest.mark.parametrize("rows, kw, expected", [
    ([("2001-01-01_0", "2001-01-01", "9999-12-31", "2001-01-01", "9999-12-31")], dict(withdrawn="2020-01-01"), "BWBR0000007 was withdrawn with effect from 2020-01-01"),
    ([("2030-01-01_0", "2030-01-01", "9999-12-31", "2001-01-01", "9999-12-31")], {}, "no text of BWBR0000007 for 2026-12-16"),
    ([], {}, "It lists no version."),
    ([("2020-01-01_0", "2020-01-01", "9999-12-31", "2020-01-01", "9999-12-31")], dict(xml=False), "offers no text"),
])
def test_without_a_store_row_or_a_parsed_version_the_identifier_stands_in_for_the_title(store, serving, rows, kw, expected):
    serving({manifest_url("BWBR0000007"): manifest_rows(rows, bwb_id="BWBR0000007", **kw)})
    assert expected in art(store, regulation="BWBR0000007", article="1")

def test_a_regulation_that_is_not_in_the_store_is_read_live_with_its_own_title(store, serving):
    serving({manifest_url("BWBR0000007"): manifest_rows([("2020-01-01_0", "2020-01-01", "9999-12-31", "2020-01-01", "9999-12-31")], bwb_id="BWBR0000007"),
             version_url("2020-01-01_0", bwb_id="BWBR0000007"): xml_other_regulation(title="Voorbeeldwet")})
    assert art(store, regulation="BWBR0000007", article="1").startswith("Voorbeeldwet (BWBR0000007), Artikel 1")

def test_reading_by_stam_id_follows_a_renumbered_provision(store, serving):
    serving({MANIFEST: manifest_for(store, older="2012-10-01_0"), VERSION_2012: xml_2012_excerpt()})
    out = art(store, stam_id="2923013", on=date(2012, 12, 1))
    assert "Artikel 335" in out and "stam 2923013" in out

def test_same_number_another_provision_is_noted(store, serving):
    serving({MANIFEST: manifest_for(store, older="2012-10-01_0"), VERSION_2012: xml_2012_excerpt()})
    out = art(store, article="336", on=date(2012, 12, 1))
    assert "stam 2923023" in out and "in the version in force today (2026-07-01_0) is a different provision (stam 2923013)" in out

def test_the_identity_note_is_not_drawn_from_a_superseded_snapshot(store, serving):
    # the list read now names a version for today that the store does not hold
    serving({MANIFEST: manifest_for(store, older="2012-10-01_0", close_current_on="2026-12-14", newer="2026-12-15_0"),
             VERSION_2012: xml_2012_excerpt()})
    out = art(store, article="336", on=date(2012, 12, 1))
    assert "was not compared" in out and "is a different provision" not in out

def test_the_identity_note_is_not_drawn_from_a_version_that_is_a_choice(store, serving):
    # the list read now gives two versions for today: the one the store holds and a rival that covers today as well
    serving({MANIFEST: manifest_for(store, older="2012-10-01_0", rival="2026-12-01_0"), VERSION_2012: xml_2012_excerpt()})
    out = art(store, article="336", on=date(2012, 12, 1))
    assert "was not compared" in out and "is a different provision" not in out

def test_no_identity_note_when_reading_todays_version(store, serving):
    serving({MANIFEST: manifest_for(store)})
    assert "Note: article" not in art(store, article="336")

def test_a_number_used_twice_lists_candidates_and_no_text(store, serving):
    serving({MANIFEST: manifest_for(store)})
    out = art(store, article="335")            # fixture store: Titeldeel 7a article 335, and an annex article 335 added by the helper
    assert out.count("stam ") == 2 and "/Boek2/Titeldeel7a/Artikel335" in out and "version 2026-07-01_0" in out
    assert len(out) < 1200                     # candidates only, no article text

def test_status_notes(store, serving):
    serving({MANIFEST: manifest_for(store)})
    out = art(store, article="44a")
    assert "This provision is not yet in force." in out and "It starts on" not in out
    serving({MANIFEST: manifest_for(store, older="2012-10-01_0"), VERSION_2012: xml_2012_excerpt()})
    assert "This provision is not yet in force. It starts on 2013-01-01." in art(store, article="129a", on=date(2012, 11, 1))

def test_a_stated_start_that_has_come_is_said_with_the_mark_it_still_carries(tmp_path, serving):
    st = Store(build_store(tmp_path, starts_later=True)); url = manifest_url("BWBR0051873")
    for source in ({url: manifest_for(st, bwb_id="BWBR0051873")}, {url: OSError("down")}):
        serving(source)
        before = art(st, regulation="BWBR0051873", stam_id="17624293", on=date(2026, 12, 31))
        assert "This provision is not yet in force. It starts on 2027-01-01." in before and "NOTE: this text marks" not in before
        after = art(st, regulation="BWBR0051873", stam_id="17624293", on=date(2027, 1, 2))
        assert ("NOTE: this text marks the provision as not yet in force and gives 2027-01-01 as the day it starts. "
                "2027-01-02 is not before that day.") in after and "This provision is not yet in force." not in after
        out = r.get_regulation(st, regulation="BWBR0051873", on=date(2027, 1, 2), **T)
        assert "1 marked not yet in force with a start that has come by 2027-01-02" in out
        assert "marked not yet in force" not in r.get_regulation(st, regulation="BWBR0051873", on=date(2026, 12, 31), **T)
        assert "published a later text" not in after          # nothing is said about what else the source holds

def test_a_regulation_whose_only_provision_has_started_is_not_called_without_force(tmp_path, serving):
    st = Store(build_store(tmp_path, lone_start=True)); url = manifest_url("BWBR0000022")        # Task 6's lone_start
    for source in ({url: manifest_for(st, bwb_id="BWBR0000022")}, {url: OSError("down")}):
        serving(source)
        before = r.get_regulation(st, regulation="BWBR0000022", on=date(2026, 12, 31), **T)
        assert "1 provisions: 0 in force, 1 not yet in force, 0 lapsed" in before and "No provision of this version is in force." in before
        after = r.get_regulation(st, regulation="BWBR0000022", on=date(2027, 1, 1), **T)
        assert "1 provisions: 0 in force, 0 not yet in force, 0 lapsed, 1 marked not yet in force with a start that has come by 2027-01-01" in after
        assert "No provision of this version is in force." not in after

def test_a_date_before_the_first_listed_version_is_not_called_before_the_law(store, serving):
    serving({MANIFEST: (FIX / "manifest_bw2.xml").read_bytes()})          # the real list: it starts in 2002, the law in 1976
    out = art(store, article="1", on=date(1999, 1, 1))
    assert "no text of" in out and "cover 2002-04-23 to open" in out and "took effect on 1976-07-01" in out and "does not say whether" in out

def test_a_range_in_document_order(store, serving):
    serving({MANIFEST: manifest_for(store)})
    out = art(store, article="1", through="3")
    assert out.index("Artikel 1 ") < out.index("Artikel 2 ") < out.index("Artikel 3 ") and out.count("— stam ") == 3

def test_a_range_that_is_too_wide(store_with_long_regulation, serving):
    serving({MANIFEST_LONG: manifest_for(store_with_long_regulation, bwb_id="BWBR0000003")})
    assert "ask for at most 25" in art(store_with_long_regulation, regulation="BWBR0000003", article="1", through="60")

def test_a_long_text_can_be_read_whole_by_calling_again(store_with_long_regulation, serving):
    serving({MANIFEST_LONG: manifest_for(store_with_long_regulation, bwb_id="BWBR0000003")})
    pieces, offset, same = [], 0, None
    while True:
        out = art(store_with_long_regulation, regulation="BWBR0000003", article="100", offset=offset, same=same)
        pieces.append(body_of(out))
        m = re.search(r"cut at (\d+) of (\d+) characters; call again with offset=(\d+) same=(\S+)", out)
        if not m: break
        offset, same = int(m.group(3)), m.group(4)
    assert "".join(pieces) == LONG_ARTICLE_TEXT and len(pieces) == 3      # 30,000 characters

def test_a_continuation_of_a_text_that_was_published_again_is_refused(store_with_long_regulation, serving):
    st = store_with_long_regulation
    serving({MANIFEST_LONG: manifest_for(st, bwb_id="BWBR0000003")})
    first = art(st, regulation="BWBR0000003", article="100")
    offset, same = re.search(r"offset=(\d+) same=(\S+)", first).groups()
    serving({MANIFEST_LONG: manifest_for(st, bwb_id="BWBR0000003", current_entry_changed=True),
             VERSION_LONG: xml_long(insert="NIEUW LID ")})                 # same label, another text
    out = art(st, regulation="BWBR0000003", article="100", offset=int(offset), same=same)
    assert "not the text the first part came from" in out and len(out) < 600
    assert "pass the same= value" in art(st, regulation="BWBR0000003", article="100", offset=int(offset))

def test_a_store_written_by_another_parser_is_not_the_source_of_a_verified_answer(tmp_path, serving, monkeypatch):
    store = Store(build_store(tmp_path, changed="2017-10-20T10:00:00+02:00"))
    #   its list entries are of the old kind (Task 5), so a body read live is accepted unchecked; entry and fingerprint stay the same throughout
    asked = serving({MANIFEST: manifest_for(store)}); assert "text from the store" in art(store, article="1") and len(asked) == 1
    monkeypatch.setattr(bwbxml, "parser_revision", lambda: "0123456789abcdef")           # the specialist was upgraded; the store was not
    asked = serving({MANIFEST: manifest_for(store), VERSION_CURRENT: xml_new()})
    out = art(store, article="1")
    assert "NIEUWE TEKST" in out and "text from the official repository" in out and asked[-1] == VERSION_CURRENT
    serving({MANIFEST: OSError("down")}); offline = art(store, article="1")
    assert "rendered by an earlier version of the specialist" in offline and "NOT VERIFIED" in offline

def test_offline_a_version_the_snapshot_holds_without_text_is_not_read_as_an_absent_provision(tmp_path, serving):
    st = Store(build_store(tmp_path, extra_version_without_text="2027-01-01_0")); serving({MANIFEST: OSError("down")})
    #   Task 4's helper: a second version row of BWBR0003045 from that day, with an empty text_sha512 and no units
    then = date(2027, 1, 2); assert st.version_on("BWBR0003045", then).text_sha512 == ""
    for out in (art(st, article="1", on=then), art(st, stam_id="2918683", on=then), r.get_regulation(st, regulation="BWBR0003045", on=then, **T)):
        assert "without its text" in out and "NOT VERIFIED" in out and "does not exist" not in out and "no article" not in out and "provisions:" not in out

def test_a_continuation_into_the_same_text_rendered_anew_is_refused(tmp_path, serving):
    old = Store(build_long_store(tmp_path / "a")); new = Store(build_long_store(tmp_path / "b", render=lambda t: t.replace(" de ", " DE ")))
    #   helper: the store behind store_with_long_regulation, built twice from the same XML and the same list entry; the second with every
    #   unit's text passed through render, as a store written by a corrected parser would hold it. Label, fingerprint and text_sha512 are equal.
    serving({MANIFEST_LONG: manifest_for(old, bwb_id="BWBR0000003")})
    offset, same = re.search(r"offset=(\d+) same=(\S+)", art(old, regulation="BWBR0000003", article="100")).groups()
    out = art(new, regulation="BWBR0000003", article="100", offset=int(offset), same=same)
    assert "not the text the first part came from" in out and len(out) < 600
    assert "not the text" not in art(old, regulation="BWBR0000003", article="100", offset=int(offset), same=same)

def test_a_continuation_for_another_provision_or_range_is_refused(store_with_long_regulation, serving):
    st = store_with_long_regulation
    serving({MANIFEST_LONG: manifest_for(st, bwb_id="BWBR0000003")})
    offset, same = re.search(r"offset=(\d+) same=(\S+)", art(st, regulation="BWBR0000003", article="100")).groups()
    for other in (dict(article="101"), dict(article="99", through="100"), dict(article="100", through="101")):   # 101 is long too
        out = art(st, regulation="BWBR0000003", offset=int(offset), same=same, **other)
        assert "not the text the first part came from" in out and len(out) < 600

@pytest.mark.parametrize("reg", ["Burgerlijk Wetboek", "BW2", "", "BWBR0003045; DROP"])
def test_a_name_is_not_an_identifier(store, serving, reg):
    asked = serving({})
    assert "search_law" in art(store, regulation=reg, article="1") and asked == []

def test_outline_top_level_then_a_part(store, serving):
    serving({MANIFEST: manifest_for(store)})
    top = r.get_regulation(store, regulation="BWBR0003045", on=T["today"], **T)
    assert "Titel 1" in top and "Algemene bepalingen" in top and "/Boek2/Titeldeel1" in top     # its label, its heading, its official path
    assert "Artikel 1" not in top and "version 2026-07-01_0 applies on 2026-12-16" in top and "in force," in top
    assert "Artikel 1" in r.get_regulation(store, regulation="BWBR0003045", on=T["today"], part="/Boek2/Titeldeel1", **T)

def test_a_long_flat_outline_can_be_read_whole_by_calling_again(store_with_long_regulation, serving):
    serving({MANIFEST_LONG: manifest_for(store_with_long_regulation, bwb_id="BWBR0000003")})
    rows, after = [], {}
    while True:
        out = r.get_regulation(store_with_long_regulation, regulation="BWBR0000003", on=T["today"], part="/Hoofdstuk1", **after, **T)
        rows += outline_rows_of(out)
        m = re.search(r"cut after (\S+); call again with after=(\S+) same=(\S+)", out)
        if not m: break
        after = dict(after=m.group(2), same=m.group(3))
    assert rows == [f"Artikel {n}" for n in range(1, 2001)]

def test_an_outline_that_changed_between_two_parts_is_not_continued(store_with_long_regulation, serving):
    st = store_with_long_regulation; serving({MANIFEST_LONG: manifest_for(st, bwb_id="BWBR0000003")})
    first = r.get_regulation(st, regulation="BWBR0000003", on=T["today"], part="/Hoofdstuk1", **T)
    path, same = re.search(r"call again with after=(\S+) same=(\S+)", first).groups()
    serving({MANIFEST_LONG: manifest_for(st, bwb_id="BWBR0000003", current_entry_changed=True),
             VERSION_LONG: xml_long(insert_article="50a")})                 # the same label published again with an article before the cursor
    out = r.get_regulation(st, regulation="BWBR0000003", on=T["today"], part="/Hoofdstuk1", after=path, same=same, **T)
    assert "not the outline the first part came from" in out and outline_rows_of(out) == []
    assert "same=" in r.get_regulation(st, regulation="BWBR0000003", on=T["today"], part="/Hoofdstuk1", after=path, **T)    # asks for the token

def test_the_outline_of_a_date_the_list_does_not_cover_draws_no_conclusion(store, serving):
    serving({MANIFEST: (FIX / "manifest_bw2.xml").read_bytes()})          # the real list: it starts in 2002, the law in 1976
    out = r.get_regulation(store, regulation="BWBR0003045", on=date(1999, 1, 1), **T)
    assert "no text of" in out and "took effect on 1976-07-01" in out and "does not say whether" in out
    assert "not yet" not in out and "applies on" not in out and "provisions:" not in out

def test_the_outline_tool_asks_for_an_identifier_and_for_no_article(store, serving):
    asked = serving({MANIFEST: manifest_for(store)})
    assert "give the regulation's identifier" in r.get_regulation(store, regulation="BW2", on=T["today"], **T) and asked == []
    assert "applies on 2026-12-16" in r.get_regulation(store, regulation="BWBR0003045", on=T["today"], **T)

def test_a_treaty_that_is_listed_but_not_in_force_is_not_called_in_force(store, serving):       # both files real; its digest is of the old kind
    serving({manifest_url("BWBV0003023"): (FIX / "manifest_treaty_not_in_force.xml").read_bytes(),
             version_url("2008-02-05_0", bwb_id="BWBV0003023"): (FIX / "treaty_not_in_force.xml").read_bytes()})
    out = r.get_regulation(store, regulation="BWBV0003023", on=T["today"], **T)
    assert "version 2008-02-05_0 applies on 2026-12-16" in out and "27 provisions: 0 in force, 27 not yet in force, 0 lapsed" in out
    assert "No provision of this version is in force." in out and "in force on" not in out
    one = art(store, regulation="BWBV0003023", stam_id="10003294453")
    assert "For the purpose of this Agreement" in one and "This provision is not yet in force." in one

def test_an_open_ended_version_is_not_shown_past_a_known_withdrawal(store, serving):          # both files real; the digest is checked
    serving({manifest_url("BWBR0049677"): (FIX / "manifest_withdrawal_coming.xml").read_bytes(),
             version_url("2024-05-08_0", bwb_id="BWBR0049677"): (FIX / "withdrawal_coming.xml").read_bytes()})
    out = art(store, regulation="BWBR0049677", article="1")
    assert "De vijf tijdvakken centrale examinering" in out and "to open" not in out
    assert "version 2024-05-08_0, applies 2024-05-08 to 2026-12-30; the regulation is withdrawn with effect from 2026-12-31" in out
    top = r.get_regulation(store, regulation="BWBR0049677", on=T["today"], **T)
    assert "applies 2024-05-08 to 2026-12-30; the regulation is withdrawn with effect from 2026-12-31" in top and "to open" not in top
    assert "withdrawn with effect from 2026-12-31; its last day was 2026-12-30" in art(store, regulation="BWBR0049677", article="1", on=date(2026, 12, 31))

def test_offline_the_store_does_not_show_a_version_past_the_regulations_last_day(tmp_path, serving):
    st = Store(build_store(tmp_path, ended_on={"BWBR0003045": "2026-12-31"})); serving({MANIFEST: OSError("down")})
    out = art(st, article="1")
    assert "applies 2026-07-01 to 2026-12-31; the regulation's last day according to the snapshot" in out and "NOT VERIFIED" in out and "to open" not in out

def test_a_provision_with_an_image_says_first_that_it_is_incomplete(store, serving):
    serving({manifest_url("BWBR0047048"): manifest_rows([("2023-01-01_0", "2023-01-01", "9999-12-31", "2023-01-01", "9999-12-31")], bwb_id="BWBR0047048"),
             version_url("2023-01-01_0", bwb_id="BWBR0047048"): (FIX / "formula_image.xml").read_bytes()})     # an entry of manifest_rows is read unchecked
    out = art(store, regulation="BWBR0047048", article="4")
    assert "contains 1 image" in out and "the text below is incomplete" in out and "https://wetten.overheid.nl/BWBR0047048/2023-01-01/0" in out
    assert out.index("the text below is incomplete") < out.index("[afbeelding 268888.png]")
    assert "image" not in art(store, article="1")


def test_unknown_manifest_encoding_falls_back_to_the_snapshot(store, serving):
    manifest = (FIX / "manifest_bw2.xml").read_bytes()
    serving({MANIFEST: manifest.replace(b'encoding="utf-8"', b'encoding="unknown"', 1)})
    article = art(store, article="1")
    regulation = r.get_regulation(store, regulation="BWBR0003045", on=T["today"], **T)
    assert "bezitten rechtspersoonlijkheid" in article and "Algemene bepalingen" in regulation
    for out in (article, regulation):
        assert out.endswith("NOT VERIFIED since the snapshot of 2026-12-14: the official source could not be reached")


def test_historical_range_compares_each_article_number(store, serving):
    serving({MANIFEST: manifest_for(store, older="2012-10-01_0"), VERSION_2012: xml_2012_excerpt()})
    out = art(store, article="335", through="336", on=date(2012, 12, 1))
    assert "whether article 335 today is this provision was not compared" in out
    assert "article 336 in the version in force today (2026-07-01_0) is a different provision (stam 2923013)" in out


@pytest.mark.parametrize("on, xml, outcome", [
    (date(2024, 5, 7), True, "has no text of"),
    (T["today"], True, "could not be read"),
    (T["today"], False, "offers no text"),
    (date(2026, 12, 31), True, "was withdrawn"),
])
def test_version_dates_without_requested_text(store, serving, on, xml, outcome):
    rows = [("2024-05-08_0", "2024-05-08", "2026-12-19", "2024-05-08", "9999-12-31"),
            ("2026-12-20_0", "2026-12-20", "9999-12-31", "2026-12-01", "9999-12-31")]
    serving({MANIFEST: manifest_rows(rows, xml=xml, withdrawn="2026-12-31"),
             version_url("2024-05-08_0"): OSError("down")})
    out = r.get_regulation(store, regulation="BWBR0003045", on=on, **T)
    assert outcome in out and "provisions:" not in out
    assert "2024-05-08_0: 2024-05-08 to 2026-12-19" in out
    assert "2026-12-20_0: 2026-12-20 to 2026-12-30" in out


def test_same_day_other_version_is_refused(store, serving):
    serving({MANIFEST: manifest_rows([("2011-07-01_1", "2011-07-01", "2011-12-31", "2012-01-01", "9999-12-31")]),
             version_url("2011-07-01_1"): xml_2012_excerpt(label="2011-07-01_0")})
    out = art(store, article="1", on=date(2011, 8, 1))
    assert "the version of 2011-07-01_1 could not be read from the official source: another document" in out
    assert "bezitten rechtspersoonlijkheid" not in out and "Artikel 1" not in out


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_range_pages_preserve_the_separator(store, serving, monkeypatch, delta):
    serving({MANIFEST: manifest_for(store)})
    first, second = (art(store, article=n) for n in ("1", "2"))
    headers = [out.split("\n", 1)[0] for out in (first, second)]
    text = body_of(first) + "\n" + body_of(second)
    limit = len(body_of(first)) + delta
    monkeypatch.setattr(r, "MAX_TEXT_CHARS", limit)
    pieces, offset, same = [], 0, None
    while True:
        out = art(store, article="1", through="2", offset=offset, same=same)
        page = out.split("\ncut at ", 1)[0].split("\nversion ", 1)[0]
        left, right = page.removeprefix(headers[0]).split("\n" + headers[1])
        pieces.append(left.removeprefix("\n") + right.removeprefix("\n"))
        assert pieces[-1] == text[offset:offset + limit]
        cut = re.search(r"offset=(\d+) same=(\S+)", out)
        if not cut:
            break
        offset, same = int(cut.group(1)), cut.group(2)
    assert "".join(pieces) == text
