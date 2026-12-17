from datetime import date
from pathlib import Path
import dataclasses, pytest
from lawcore import versions as v
FIX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 16)
def real(name): return v.parse_manifest((FIX / name).read_bytes())

def manifest(rows, xml=True, commenced="2001-01-01", withdrawn=None, changed="2024-01-01T00:00:00+01:00"):
    man = ('<manifestation label="xml"><metadata><hashcode>' + "ab" * 64 + '</hashcode><size>10</size></metadata>'
           '<item label="X.xml" _deleted="{dl}" /></manifestation>') if xml else ""
    body = "".join(
        f'<expression label="{l}"><metadata><datum_inwerkingtreding>{a}</datum_inwerkingtreding>'
        f'<einddatum>{b}</einddatum><zichtdatum_start>{c}</zichtdatum_start><zichtdatum_eind>{d}</zichtdatum_eind>'
        f'<tijdstip_laatste_wijziging>{changed}</tijdstip_laatste_wijziging></metadata>{man.format(dl=dl)}</expression>'
        for l, a, b, c, d, dl in rows)
    w = f"<datum_intrekking>{withdrawn}</datum_intrekking>" if withdrawn else ""
    return (f'<work label="BWBR0000001"><metadata><datum_inwerkingtreding>{commenced}</datum_inwerkingtreding>{w}</metadata>'
            f'{body}</work>').encode()

def test_real_list_parses():
    work, vs = real("manifest_bw2.xml")
    assert (work.bwb_id, work.commenced, work.withdrawn) == ("BWBR0003045", date(1976, 7, 1), None)
    last = max(vs, key=lambda x: x.valid_from)
    assert (last.label, len(last.listed_sha512), last.listed_size, last.has_xml) == ("2026-07-01_0", 128, 3627252, True)
    assert (last.changed[:10], last.digest_usable) == ("2026-09-05", True)

def test_picks_the_version_covering_the_date():
    work, vs = real("manifest_bw2.xml")
    assert v.select(work, vs, date(2025, 3, 1), TODAY).version.label == "2025-01-01_0"
    assert v.select(work, vs, TODAY, TODAY).version.label == "2026-07-01_0"
    assert v.select(work, vs, date(2012, 12, 1), TODAY).version.label == "2012-10-01_0"
    assert [x.label for x in v.current_and_future(work, vs, TODAY)] == ["2026-07-01_0"]

def test_the_list_starts_long_after_the_law_did():
    work, vs = real("manifest_bw2.xml")
    s = v.select(work, vs, date(1999, 1, 1), TODAY)
    assert (s.status, s.first_from, s.last_to, work.commenced) == ("no_text", date(2002, 4, 23), v.OPEN_END, date(1976, 7, 1))

def test_withdrawn_although_its_last_version_is_open_ended():
    work, vs = real("manifest_withdrawn_open.xml")
    assert work.withdrawn == date(2020, 1, 1) and max(x.valid_to for x in vs) == v.OPEN_END
    s = v.select(work, vs, TODAY, TODAY)
    assert (s.status, s.version, s.last_day) == ("withdrawn", None, date(2019, 12, 31))
    assert v.select(work, vs, date(2020, 1, 1), TODAY).status == "withdrawn"
    assert v.select(work, vs, date(2019, 12, 31), TODAY).version.label == "2016-07-09_0"
    assert v.current_and_future(work, vs, TODAY) == []

def test_a_version_can_apply_before_the_regulation_took_effect():
    work, vs = real("manifest_retroactive.xml")
    assert (work.commenced, work.withdrawn) == (date(2012, 2, 14), date(2014, 7, 4))
    assert v.select(work, vs, date(2012, 1, 20), TODAY).version.label == "2012-01-01_1"
    assert v.select(work, vs, date(2014, 7, 3), TODAY).version.label == "2012-02-14_0"
    assert v.select(work, vs, date(2014, 7, 4), TODAY).status == "withdrawn"
    s = v.select(work, vs, date(2011, 6, 1), TODAY)
    assert (s.status, s.first_from, s.last_to) == ("no_text", date(2012, 1, 1), date(2014, 7, 3))
    assert not any(x.digest_usable for x in vs)                 # entries last changed in 2016

def test_a_deleted_version_that_would_overlap_is_ignored():
    work, vs = real("manifest_deleted.xml")
    assert [x.label for x in vs if x.deleted] == ["2019-12-11_0"]
    now, then = v.select(work, vs, TODAY, TODAY), v.select(work, vs, date(2020, 1, 15), TODAY)
    assert (now.version.label, now.others, then.version.label, then.others) == ("2020-06-04_0", (), "2019-11-12_1", ())
    assert [x.label for x in v.current_and_future(work, vs, TODAY)] == ["2020-06-04_0"]

def test_two_versions_for_one_date_take_the_text_published_last_and_name_the_other():
    work, vs = v.parse_manifest(manifest([
        ("2019-11-12_1", "2019-11-12", "2020-06-03", "2020-06-04", "9999-12-31", "false"),
        ("2019-12-11_0", "2019-12-11", "9999-12-31", "2019-12-11", "9999-12-31", "false")]))
    s = v.select(work, vs, date(2020, 1, 15), TODAY)
    assert (s.version.label, [o.label for o in s.others]) == ("2019-11-12_1", ["2019-12-11_0"])

def test_a_version_is_shown_only_as_long_as_it_is_the_one_read():
    a = ("2027-01-01_0", "2027-01-01", "9999-12-31", "2026-11-01", "9999-12-31", "false")       # open-ended, published first
    work, vs = v.parse_manifest(manifest([a, ("2027-02-01_0", "2027-02-01", "9999-12-31", "2026-12-01", "9999-12-31", "false")]))
    jan = v.select(work, vs, date(2027, 1, 15), TODAY)
    assert (jan.version.label, jan.since, jan.until, jan.others) == ("2027-01-01_0", date(2027, 1, 1), date(2027, 1, 31), ())
    feb = v.select(work, vs, date(2027, 2, 1), TODAY); assert (feb.version.label, feb.until) == ("2027-02-01_0", v.OPEN_END)
    work, vs = v.parse_manifest(manifest([a, ("2027-02-01_0", "2027-02-01", "2027-02-28", "2026-12-01", "9999-12-31", "false")]))
    assert v.select(work, vs, date(2027, 1, 15), TODAY).until == date(2027, 1, 31)              # the other one takes over for a month
    back = v.select(work, vs, date(2027, 3, 10), TODAY)                                         # and then it is read again, from March
    assert (back.version.label, back.since, back.until) == ("2027-01-01_0", date(2027, 3, 1), v.OPEN_END)
    feb = v.select(work, vs, date(2027, 2, 10), TODAY); assert (feb.version.label, feb.since, feb.until) == ("2027-02-01_0", date(2027, 2, 1), date(2027, 2, 28))
    work, vs = v.parse_manifest(manifest([("2027-01-01_0", "2027-01-01", "9999-12-31", "2026-12-01", "9999-12-31", "false"),
                                          ("2027-02-01_0", "2027-02-01", "2027-02-28", "2026-11-01", "9999-12-31", "false")]))
    jan = v.select(work, vs, date(2027, 1, 15), TODAY)                                          # pick would keep January's in February, but not alone
    assert (jan.version.label, jan.until, jan.others) == ("2027-01-01_0", date(2027, 1, 31), ())
    feb = v.select(work, vs, date(2027, 2, 10), TODAY)
    assert (feb.version.label, feb.since, feb.until, [o.label for o in feb.others]) == ("2027-01-01_0", date(2027, 2, 1), date(2027, 2, 28), ["2027-02-01_0"])

def test_the_store_holds_a_version_only_for_days_no_other_version_covers():
    a = ("2026-01-01_0", "2026-01-01", "9999-12-31", "2025-11-01", "9999-12-31", "false")       # open-ended
    d = ("2027-02-01_0", "2027-02-01", "2027-02-28", "2026-12-01", "9999-12-31", "false")       # one month, still to come
    work, vs = v.parse_manifest(manifest([a, d])); by = {x.label: x for x in vs}
    assert v.stored_span(by["2026-01-01_0"], vs, TODAY) == (date(2026, 1, 1), date(2027, 1, 31))    # up to the day before the two compete
    assert v.stored_span(by["2027-02-01_0"], vs, TODAY) is None                                 # each of its days is also a's
    assert v.stored_span(by["2026-01-01_0"], vs, date(2027, 2, 10)) == (date(2027, 3, 1), v.OPEN_END)
    b = ("2026-02-01_0", "2026-02-01", "2026-03-31", "2025-12-01", "9999-12-31", "false")       # two months, past on TODAY
    work, vs = v.parse_manifest(manifest([a, b])); by = {x.label: x for x in vs}
    assert v.stored_span(by["2026-01-01_0"], vs, TODAY) == (date(2026, 4, 1), v.OPEN_END)       # not from January: a past version covered February and March too
    c = ("2026-01-10_0", "2026-01-10", "9999-12-31", "2025-10-01", "9999-12-31", "false")       # a second open-ended one
    work, vs = v.parse_manifest(manifest([a, c])); by = {x.label: x for x in vs}
    assert v.stored_span(by["2026-01-01_0"], vs, TODAY) is None and v.stored_span(by["2026-01-10_0"], vs, TODAY) is None
    plain = [("2025-01-01_0", "2025-01-01", "2026-12-31", "2024-11-01", "9999-12-31", "false"),
             ("2027-01-01_0", "2027-01-01", "9999-12-31", "2026-11-01", "9999-12-31", "false")]
    work, vs = v.parse_manifest(manifest(plain))                                                # no overlap: the listed dates
    assert [v.stored_span(x, vs, TODAY) for x in vs] == [(date(2025, 1, 1), date(2026, 12, 31)), (date(2027, 1, 1), v.OPEN_END)]

def test_two_labels_one_start_date_takes_the_view_valid_today():
    work, vs = v.parse_manifest(manifest([
        ("2011-07-01_0", "2011-07-01", "2011-12-31", "2011-07-01", "2011-12-31", "false"),
        ("2011-07-01_1", "2011-07-01", "2011-12-31", "2012-01-01", "9999-12-31", "false")]))
    s = v.select(work, vs, date(2011, 8, 1), TODAY)
    assert (s.version.label, s.others) == ("2011-07-01_1", ())

def test_no_text_gives_the_span_the_list_covers():
    work, vs = v.parse_manifest(manifest([("2001-01-01_0", "2001-01-01", "2019-12-31", "2001-01-01", "9999-12-31", "false")]))
    s = v.select(work, vs, TODAY, TODAY)
    assert (s.status, s.first_from, s.last_to) == ("no_text", date(2001, 1, 1), date(2019, 12, 31))
    empty = v.select(*v.parse_manifest(manifest([])), TODAY, TODAY)
    assert (empty.status, empty.first_from, empty.last_to) == ("no_text", None, None)

def test_a_withdrawal_that_works_back_ends_the_regulation_on_the_earlier_day():       # the real list of BWBR0030852
    work, vs = real("manifest_withdrawn_back.xml")
    assert (work.withdrawn, work.works_back_to, work.ends) == (date(2025, 8, 12), date(2017, 10, 26), date(2017, 10, 26))
    now = v.select(work, vs, TODAY, TODAY); assert (now.status, now.last_day) == ("withdrawn", date(2017, 10, 25))      # not 2025-08-11
    assert v.select(work, vs, date(2020, 1, 1), TODAY).status == "withdrawn"            # inside the years the withdrawal took back
    last = v.select(work, vs, date(2017, 10, 25), TODAY); assert (last.status, last.version.label, last.until) == ("in_force", "2011-12-01_0", date(2017, 10, 25))
    plain, _ = real("manifest_withdrawn_open.xml"); assert (plain.works_back_to, plain.ends) == (None, date(2020, 1, 1))

def test_every_date_the_list_gives_about_the_regulation_is_read_and_said():    # four real lists
    spent, vs = real("manifest_spent.xml")                                      # BWBR0042998
    assert (spent.commenced, spent.spent, spent.withdrawn, spent.ends) == (date(2020, 1, 1), date(2022, 1, 1), None, None)
    assert spent.fields == ("datum_inwerkingtreding", "datum_materiele_uitwerking", "tijdstip_laatste_wijziging_wti", "tijdstip_wti_toegevoegd", "wti_locatie")
    assert v.select(spent, vs, TODAY, TODAY).status == "in_force"               # spent is not ended: the text is still the current one
    (c,) = v.cautions(spent, TODAY)
    assert c == "NOTE: the official source records this regulation as materially spent (materieel uitgewerkt) since 2022-01-01: according to the source it has no effect left from that day."
    assert v.cautions(spent, date(2021, 6, 1)) == ["The official source records this regulation as materially spent from 2022-01-01."]
    assert v.facts(spent, TODAY) == [c, "It took effect on 2020-01-01."]
    back, _ = real("manifest_retroactive.xml")                                  # BWBR0031268: its commencement works back
    assert (back.commenced, back.commenced_back_to) == (date(2012, 2, 14), date(2012, 1, 1))
    assert v.cautions(back, TODAY) == [] and v.facts(back, TODAY) == ["It took effect on 2012-02-14, with effect back to and including 2012-01-01."]
    treaty, _ = real("manifest_provisional.xml")                                # BWBV0003661
    assert (treaty.commenced, treaty.provisional_from) == (None, date(1978, 3, 31))
    assert v.facts(treaty, TODAY) == ["It is applied provisionally from 1978-03-31."]
    gone, _ = real("manifest_withdrawn_back.xml")                               # BWBR0030852
    assert v.facts(gone, TODAY)[-1] == "(Withdrawn on 2025-08-12, with effect back to and including 2017-10-26.)"
    plain, _ = real("manifest_bw2.xml"); assert v.cautions(plain, TODAY) == [] and v.facts(plain, TODAY) == ["It took effect on 1976-07-01."]

def test_a_date_that_works_back_is_said_with_its_scope():                       # the real list of BWBR0035751: "tot", not "tot-en-met"
    work, vs = real("manifest_back_exclusive.xml")
    assert (work.commenced, work.commenced_back_to, work.commenced_back_scope) == (date(2014, 11, 15), date(2007, 7, 1), "tot")
    assert v.facts(work, TODAY) == ["It took effect on 2014-11-15, with effect back to but not including 2007-07-01."]
    assert v.select(work, vs, date(2007, 7, 1), TODAY).status == "no_text"      # the day named is not covered
    assert v.select(work, vs, date(2007, 7, 2), TODAY).version.label == "2007-07-02_1"
    back, _ = real("manifest_retroactive.xml"); assert back.commenced_back_scope == "tot-en-met"
    gone, _ = real("manifest_withdrawn_back.xml"); assert (gone.works_back_scope, gone.ends) == ("tot-en-met", date(2017, 10, 26))
    assert dataclasses.replace(gone, works_back_scope="tot").ends == date(2017, 10, 27)
    assert dataclasses.replace(work, commenced_back_scope="anders").commenced_back_scope == "anders" and \
        v.facts(dataclasses.replace(work, commenced_back_scope="anders"), TODAY) == ["It took effect on 2014-11-15, with effect back to 2007-07-01 (scope as the list gives it: anders)."]

def test_spent_and_withdrawn_are_said_side_by_side():                           # the real list of BWBR0037538: every date at once
    work, vs = real("manifest_spent_withdrawn.xml")
    assert (work.spent, work.withdrawn, work.works_back_to, work.ends) == (date(2018, 1, 13), date(2022, 2, 26), date(2021, 1, 1), date(2021, 1, 1))
    now = v.select(work, vs, TODAY, TODAY); assert (now.status, now.last_day) == ("withdrawn", date(2020, 12, 31))
    assert v.facts(work, TODAY) == [v.cautions(work, TODAY)[0], "It took effect on 2016-01-13, with effect back to and including 2015-01-01.",
                                    "(Withdrawn on 2022-02-26, with effect back to and including 2021-01-01.)"]
    assert "withdrawn" not in v.cautions(work, TODAY)[0] and "since 2018-01-13" in v.cautions(work, TODAY)[0]
    spent_then = v.select(work, vs, date(2019, 6, 1), TODAY); assert (spent_then.status, spent_then.until) == ("in_force", date(2020, 12, 31))
    assert v.cautions(work, date(2017, 1, 1)) == ["The official source records this regulation as materially spent from 2018-01-13."]

def test_no_last_day_is_made_up_when_no_text_supports_it():                    # two real lists
    work, vs = real("manifest_withdrawn_whole.xml")                             # BWBR0047285: withdrawn back to the day it took effect
    assert (work.commenced, work.ends) == (date(2023, 1, 1), date(2023, 1, 1))
    sel = v.select(work, vs, TODAY, TODAY); assert (sel.status, sel.last_day, sel.first_from, sel.last_to) == ("withdrawn", None, None, None)
    work, vs = real("manifest_withdrawn_gap.xml")                               # BWBR0020756: the text ends before the withdrawal
    sel = v.select(work, vs, TODAY, TODAY); assert (sel.status, sel.last_day, sel.last_to) == ("withdrawn", None, date(2016, 7, 2))

def test_a_known_withdrawal_ends_an_open_ended_version():       # the real list of BWBR0049677
    work, vs = real("manifest_withdrawal_coming.xml")
    s = v.select(work, vs, TODAY, TODAY)
    assert (s.status, s.version.label, s.version.valid_to, s.until) == ("in_force", "2024-05-08_0", v.OPEN_END, date(2026, 12, 30))
    assert v.select(work, vs, date(2026, 12, 30), TODAY).status == "in_force"
    gone = v.select(work, vs, date(2026, 12, 31), TODAY); assert (gone.status, gone.last_day, gone.until) == ("withdrawn", date(2026, 12, 30), None)
    bw2, bvs = real("manifest_bw2.xml"); assert v.select(bw2, bvs, TODAY, TODAY).until == v.OPEN_END
    rule, rvs = real("manifest_retroactive.xml"); assert v.select(rule, rvs, date(2012, 1, 20), TODAY).until == date(2012, 2, 13)

def test_the_stamp_of_the_general_facts_is_read_and_pick_returns_what_it_was_given():
    assert real("manifest_bw2.xml")[0].wti_changed == "2026-12-15T04:58:47+01:00"
    @dataclasses.dataclass
    class Row: label: str; valid_from: date; seen_from: date
    older, newer = Row("2019-12-11_0", date(2019, 12, 11), date(2019, 12, 11)), Row("2019-11-12_1", date(2019, 11, 12), date(2020, 6, 4))
    assert v.pick([older, newer]) is newer
    tied = [Row("2023-01-01_1", date(2023, 1, 1), date(2023, 12, 20)), Row("2023-12-20_0", date(2023, 12, 20), date(2023, 12, 20))]
    assert v.pick(tied) is tied[1]                  # visible from the same day, as in BWBR0047683: the later start decides, by rule

def test_a_treaty_that_never_took_effect_still_has_a_text_for_today():       # the real list of BWBV0003023
    work, vs = real("manifest_treaty_not_in_force.xml")
    s = v.select(work, vs, TODAY, TODAY)
    assert (work.commenced, work.withdrawn, s.status, s.version.label, s.version.digest_usable) == (None, None, "in_force", "2008-02-05_0", False)

def test_a_withdrawal_still_to_come_leaves_today_in_force():
    work, vs = v.parse_manifest(manifest([("2001-01-01_0", "2001-01-01", "9999-12-31", "2001-01-01", "9999-12-31", "false")], withdrawn="2027-01-01"))
    assert v.select(work, vs, TODAY, TODAY).status == "in_force" and v.select(work, vs, date(2027, 1, 1), TODAY).status == "withdrawn"
    assert [x.label for x in v.current_and_future(work, vs, TODAY)] == ["2001-01-01_0"]
    assert v.current_and_future(work, vs, date(2027, 1, 1)) == []

def test_a_version_without_xml_is_kept_and_still_in_force():
    work, vs = v.parse_manifest(manifest([("2001-01-01_0", "2001-01-01", "9999-12-31", "2001-01-01", "9999-12-31", "false")], xml=False))
    s = v.select(work, vs, TODAY, TODAY)
    assert s.status == "in_force" and s.version.has_xml is False and (s.version.listed_sha512, s.version.listed_size) == ("", 0)

def test_current_and_future():
    work, vs = v.parse_manifest(manifest([
        ("2020-01-01_0", "2020-01-01", "2026-12-31", "2020-01-01", "9999-12-31", "false"),
        ("2027-01-01_0", "2027-01-01", "9999-12-31", "2026-11-01", "9999-12-31", "false"),
        ("2010-01-01_0", "2010-01-01", "2019-12-31", "2010-01-01", "9999-12-31", "false")]))
    assert [x.label for x in v.current_and_future(work, vs, TODAY)] == ["2020-01-01_0", "2027-01-01_0"]

def test_the_fingerprint_follows_the_list_entry_and_nothing_else():
    _, (a,) = v.parse_manifest(manifest([("2001-01-01_0", "2001-01-01", "9999-12-31", "2001-01-01", "9999-12-31", "false")]))
    assert len(a.fingerprint) == 32 and a.fingerprint == dataclasses.replace(a, valid_to=date(2026, 12, 31)).fingerprint
    others = [dataclasses.replace(a, listed_sha512="cd" * 64), dataclasses.replace(a, listed_size=11),
              dataclasses.replace(a, changed="2024-01-02T00:00:00+01:00"),
              dataclasses.replace(a, has_xml=not a.has_xml)]     # a text that appears or goes is another entry, whatever else stays
    assert len({a.fingerprint, *(o.fingerprint for o in others)}) == 5

@pytest.mark.parametrize("stamp", [
    b" 2022-07-28T06:18:42+02:00", b"2022-07-28T06:18:42+02:00 ", b"",
    b"2022-02-30T06:18:42+02:00", b"2022-07-28T24:18:42+02:00",
    b"2022-07-28", b"2022-07-28T06:18:42", b"2022-07-28T06:18:42Z",
    b"2022-07-28T06:18:42+0200", b"2022-07-28T06:18:42+02:60",
    b"2022-07-28T06:18:42.123+02:00",
])
def test_invalid_modification_timestamp_breaks_the_list(stamp):
    data = (FIX / "manifest_modern_small.xml").read_bytes()
    with pytest.raises(v.ManifestError):
        v.parse_manifest(data.replace(b"2022-07-28T06:18:42+02:00", stamp))

def test_which_entries_carry_a_usable_digest():
    _, (a,) = v.parse_manifest(manifest([("2001-01-01_0", "2001-01-01", "9999-12-31", "2001-01-01", "9999-12-31", "false")]))
    usable = lambda stamp: dataclasses.replace(a, changed=stamp).digest_usable
    assert (usable("2020-07-01T00:00:00+02:00"), usable("2020-06-30T23:59:59+02:00"), usable("2017-10-20T10:00:00+02:00"), usable("")) == (True, False, False, False)

@pytest.mark.parametrize("data", [b"", b"<html>503</html>", b"<work label='BWBR0000001'><expression label='x'/>", b"<work/>",
                                  b"<work label='BWBR0000001'><metadata><datum_intrekking>soon</datum_intrekking></metadata></work>"])
def test_anything_else_is_a_manifest_error(data):
    with pytest.raises(v.ManifestError):
        v.parse_manifest(data)

def test_empty_withdrawal_date_is_a_manifest_error():
    data = (FIX / "manifest_withdrawn_open.xml").read_bytes()
    data = data.replace(b"<datum_intrekking>2020-01-01</datum_intrekking>", b"<datum_intrekking></datum_intrekking>")
    with pytest.raises(v.ManifestError):
        v.parse_manifest(data)


def test_empty_spent_date_is_a_manifest_error():
    data = (FIX / "manifest_spent.xml").read_bytes()
    data = data.replace(b"<datum_materiele_uitwerking>2022-01-01</datum_materiele_uitwerking>", b"<datum_materiele_uitwerking></datum_materiele_uitwerking>")
    with pytest.raises(v.ManifestError):
        v.parse_manifest(data)


@pytest.mark.parametrize("fixture, field, day", [
    ("manifest_spent_withdrawn.xml", "datum_inwerkingtreding", "2016-01-13"),
    ("manifest_spent_withdrawn.xml", "datum_terugwerking_iwt", "2015-01-01"),
    ("manifest_spent_withdrawn.xml", "datum_terugwerking_int", "2021-01-01"),
    ("manifest_provisional.xml", "datum_voorlopige_toepassing", "1978-03-31"),
])
def test_other_empty_work_dates_are_manifest_errors(fixture, field, day):
    data = (FIX / fixture).read_bytes()
    original = f"<{field}>{day}</{field}>".encode()
    empty = f"<{field}></{field}>".encode()
    assert original in data
    data = data.replace(original, empty, 1)
    with pytest.raises(v.ManifestError):
        v.parse_manifest(data)
