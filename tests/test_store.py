from datetime import date
import re
import sqlite3

import pytest
import store as store_mod
from store import Store
from lawcore import schema
from helpers import BW2, a_version, build_store, replace_store


@pytest.fixture
def store(tmp_path):
    return Store(build_store(tmp_path))


def word_only_in(parsed, *, path):
    target = next(u for u in parsed.units if u.path == path)
    others = set(re.findall(r"\w+", " ".join(u.text for u in parsed.units if u is not target).lower()))
    return next(w for w in re.findall(r"\w+", target.text.lower()) if len(w) > 4 and w not in others)


ON = date(2026, 12, 16)
def test_search_finds_an_article_and_says_which_version(store):
    (h, *_) = store.search("rechtspersoonlijkheid", on=ON)
    assert (h.bwb_id, h.unit_label, h.label, h.valid_to, h.status) == ("BWBR0003045", "Artikel 1", "2026-07-01_0", date(9999, 12, 31), "goed")
    assert h.stam_id == "2918683" and "rechtspersoonlijkheid" in h.snippet.lower()

def test_search_finds_a_policy_rule_division(store):
    assert any(h.bwb_id == "BWBR0031268" for h in store.search("dividendbelasting", on=ON))

def test_filters(store):
    rules, statutes = store.search("de", on=ON, kind="beleidsregel"), store.search("de", on=ON, kind="wet")
    assert rules and {h.bwb_id for h in rules} == {"BWBR0031268"}
    assert statutes and {h.bwb_id for h in statutes} == {"BWBR0003045"}
    assert store.search("de", on=ON, kind="wet", authority="geen ministerie") == []

def test_only_articles_in_force_are_ordinary_hits(store):
    word = word_only_in(BW2, path="/Boek2/Titeldeel2/Artikel44a")          # helper: a term that occurs in that unit alone
    assert store.search(word, on=ON) == []
    (h,) = store.search(word, on=ON, upcoming=True)
    assert (h.unit_label, h.status) == ("Artikel 44a", "nogniet")
    assert all(h.status != "vervallen" for h in store.search("vervallen", on=ON) + store.search("vervallen", on=ON, upcoming=True))

def test_upcoming_versions_are_separate(tmp_path):
    st = Store(build_store(tmp_path, extra_future_version="2027-01-01_0"))
    assert {h.label for h in st.search("rechtspersoonlijkheid", on=ON)} == {"2026-07-01_0"}
    assert {h.label for h in st.search("rechtspersoonlijkheid", on=ON, upcoming=True)} == {"2027-01-01_0"}
    assert {h.label for h in st.search("rechtspersoonlijkheid", on=date(2027, 2, 1))} == {"2027-01-01_0"}

@pytest.mark.parametrize("query", ['"', 'NEAR(', 'a OR', '*', '', 'art. 2:216 "BW"', "col:x", "ré-sumé"])
def test_odd_queries_never_raise(store, query):
    assert isinstance(store.search(query, on=ON), list)

def test_a_broken_index_is_an_error_and_not_an_empty_result(tmp_path):
    path = build_store(tmp_path); assert Store(path).search("rechtspersoonlijkheid", on=ON)
    conn = sqlite3.connect(path); conn.execute("DELETE FROM unit_fts_data"); conn.commit(); conn.close()   # the index's own pages, gone
    with pytest.raises(schema.StoreError):  # met when the index is asked or already when the store is opened, depending on the SQLite at hand
        Store(path).search("rechtspersoonlijkheid", on=ON)
    with pytest.raises(schema.StoreError):
        Store(path).find_regulations("Burgerlijk Wetboek")

def test_find_regulation_by_title_or_abbreviation(store):
    assert store.find_regulations("BW2")[0].bwb_id == "BWBR0003045"
    assert store.find_regulations("Burgerlijk Wetboek")[0].bwb_id == "BWBR0003045"
    assert store.find_regulations("Nieuw Burgerlijk Wetboek")[0].bwb_id == "BWBR0003045"       # another title it goes by

def test_the_name_lookup_filters_before_it_limits(tmp_path):
    alike = [("BWBR000001%d" % n, "Regeling voorbeeld %d" % n, "ministeriele-regeling") for n in range(1, 6)]
    st = Store(build_store(tmp_path, alike=alike + [("BWBR0000016", "Regeling voorbeeld 6", "beleidsregel")]))
    assert len(st.find_regulations("Regeling voorbeeld")) == 5
    assert [r.bwb_id for r in st.find_regulations("Regeling voorbeeld", kind="beleidsregel")] == ["BWBR0000016"]
    assert st.find_regulations("Regeling voorbeeld", kind="beleidsregel", authority="geen ministerie") == []

def test_units_by_number_by_stam_id_and_between(store):
    assert [u.label for u in store.units("BWBR0003045", "2026-07-01_0", number="1")] == ["Artikel 1"]
    assert store.units("BWBR0003045", "2026-07-01_0", stam_id="2918683")[0].number == "1"
    a, c = (store.units("BWBR0003045", "2026-07-01_0", number=n)[0].stam_id for n in ("1", "3"))
    assert [u.number for u in store.units_between("BWBR0003045", "2026-07-01_0", a, c)] == ["1", "2", "3"]

def test_version_on(store):
    assert store.version_on("BWBR0003045", ON).label == "2026-07-01_0"
    assert store.version_on("BWBR0003045", date(2012, 6, 1)) is None

def test_the_store_gives_out_the_days_it_was_given_and_chooses_nothing(tmp_path):
    two = [a_version("2026-01-01_0", valid_to=date(2027, 1, 31)), a_version("2027-02-01_0", valid_to=date(2027, 2, 28))]
    st = Store(build_store(tmp_path, own_versions=two))                   # written for BWBR0003045 in place of its own version
    assert [(x.label, x.valid_from, x.valid_to) for x in st.versions("BWBR0003045")] == [
        ("2026-01-01_0", date(2026, 1, 1), date(2027, 1, 31)), ("2027-02-01_0", date(2027, 2, 1), date(2027, 2, 28))]
    assert st.version_on("BWBR0003045", ON).label == "2026-01-01_0" and st.version_on("BWBR0003045", date(2027, 2, 10)).label == "2027-02-01_0"
    coming = {(h.label, h.valid_from, h.valid_to) for h in st.search("rechtspersoonlijkheid", on=ON, upcoming=True)}
    assert ("2027-02-01_0", date(2027, 2, 1), date(2027, 2, 28)) in coming
    assert st.version_on("BWBR0003045", date(2027, 3, 10)) is None and st.search("rechtspersoonlijkheid", on=date(2027, 3, 10)) == []    # no row covers March

def test_a_store_of_a_later_schema_is_not_opened(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path)); build_store(tmp_path, schema_version=2); store_mod.reset()
    with pytest.raises(schema.StoreNewer):
        store_mod.current()

def test_nothing_is_in_force_after_a_withdrawal_that_is_still_to_come(tmp_path):
    st = Store(build_store(tmp_path, ended_on={"BWBR0003045": "2026-12-31"}))      # its stored version is open-ended
    assert st.search("rechtspersoonlijkheid", on=ON) and st.version_on("BWBR0003045", ON).label == "2026-07-01_0"
    later = date(2027, 1, 1)
    assert st.search("rechtspersoonlijkheid", on=later) == [] and st.version_on("BWBR0003045", later) is None
    assert st.regulation("BWBR0003045").ended_on == date(2026, 12, 31)
    assert st.version_on("BWBR0003045", ON).valid_to == date(2026, 12, 31) == st.search("rechtspersoonlijkheid", on=ON)[0].valid_to
    assert st.versions("BWBR0003045")[-1].valid_to == date(2026, 12, 31)       # listed as open-ended

def test_a_version_that_starts_after_the_recorded_end_is_given_out_by_nothing(tmp_path):
    st = Store(build_store(tmp_path, extra_future_version="2027-01-10_0", ended_on={"BWBR0003045": "2026-12-31"}))
    assert all(h.bwb_id != "BWBR0003045" for h in st.search("rechtspersoonlijkheid", on=ON, upcoming=True))
    assert [v.label for v in st.versions("BWBR0003045")] == ["2026-07-01_0"] and st.version_on("BWBR0003045", date(2027, 1, 10)) is None
    (tmp_path / "plain").mkdir()
    plain = Store(build_store(tmp_path / "plain", extra_future_version="2027-01-10_0"))          # without a recorded end it is a coming version
    assert any(h.bwb_id == "BWBR0003045" for h in plain.search("rechtspersoonlijkheid", on=ON, upcoming=True))

def test_a_text_with_no_provision_in_force_is_flagged_and_not_found_as_law_in_force(tmp_path):
    st = Store(build_store(tmp_path, treaty=True))        # adds BWBV0003023 from treaty_not_in_force.xml: 27 provisions, all nogniet
    assert st.nothing_in_force("BWBV0003023", ON) is True and st.nothing_in_force("BWBR0003045", ON) is False
    assert st.nothing_in_force("BWBV0003023", date(2008, 2, 4)) is False       # no version for that date: nothing is claimed
    assert [h for h in st.search("Agreement", on=ON) if h.bwb_id == "BWBV0003023"] == []
    assert any(h.bwb_id == "BWBV0003023" and h.status == "nogniet" for h in st.search("Agreement", on=ON, upcoming=True))
    later = Store(build_store(tmp_path / "b", treaty=True, treaty_takes_effect="2027-01-01"))
    #   the same treaty with a second stored version from that day, its provisions goed, and the first one ending the day before
    assert (later.nothing_in_force("BWBV0003023", ON), later.nothing_in_force("BWBV0003023", date(2027, 1, 1))) == (True, False)

def test_a_provision_whose_stated_start_has_come_is_found_and_keeps_both_facts(tmp_path):
    st = Store(build_store(tmp_path, starts_later=True))  # adds BWBR0051873 from starts_later.xml: article Ia is nogniet and starts on 2027-01-01
    def found(on, **kw): return [h for h in st.search("klachten", on=on, **kw) if h.stam_id == "17624293"]
    assert found(ON) == [] and found(date(2026, 12, 31)) == []
    (coming,) = found(ON, upcoming=True); assert (coming.status, coming.in_force_from) == ("nogniet", "2027-01-01")
    for on in (date(2027, 1, 1), date(2027, 6, 1)):
        (h,) = found(on); assert (h.status, h.in_force_from, h.label) == ("nogniet", "2027-01-01", "2026-01-01_0")
        assert found(on, upcoming=True) == []
    assert st.nothing_in_force("BWBR0051873", ON) is False                      # its other provisions are in force
    (tmp_path / "lone").mkdir()
    lone = Store(build_store(tmp_path / "lone", lone_start=True))               # BWBR0000022: nothing but one provision that starts on 2027-01-01
    assert [lone.nothing_in_force("BWBR0000022", d) for d in (date(2026, 12, 31), date(2027, 1, 1))] == [True, False]
    assert lone.search("begint", on=date(2026, 12, 31)) == [] and [h.stam_id for h in lone.search("begint", on=date(2027, 1, 1))] == ["2"]

def test_a_hit_knows_that_its_provision_has_an_image(tmp_path):
    st = Store(build_store(tmp_path, formula=True))       # adds BWBR0047048 from formula_image.xml
    (h,) = [h for h in st.search("vergunninghouder", on=ON) if h.stam_id == "16455833"]
    assert h.images == 1 and "afbeelding" not in h.snippet                      # the match is away from the image
    assert all(h.images == 0 for h in st.search("rechtspersoonlijkheid", on=ON))

def test_a_hit_and_a_regulation_row_know_that_the_regulation_is_spent(tmp_path):
    st = Store(build_store(tmp_path, spent_on={"BWBR0003045": "2022-01-01"}))
    assert st.regulation("BWBR0003045").spent_on == date(2022, 1, 1) and st.regulation("BWBR0031268").spent_on is None
    hits = st.search("rechtspersoonlijkheid", on=ON)                                       # spent is not ended: its provisions are still hits
    assert hits and all(h.spent_on == date(2022, 1, 1) for h in hits) and st.find_regulations("BW2")[0].spent_on == date(2022, 1, 1)
    assert all(h.spent_on is None for h in st.search("dividendbelasting", on=ON) if h.bwb_id == "BWBR0031268")

def test_a_hit_knows_that_its_provision_stands_inside_another(tmp_path):
    st = Store(build_store(tmp_path, nested=True))        # adds BWBR0000021: article 1 holds a quoted article 1 of four paragraphs
    (h,) = [h for h in st.search("vrijstelling", on=ON) if h.bwb_id == "BWBR0000021"]     # the match is in the last paragraph, far from the unit's opening line
    assert h.inside == "2" and "stands inside" not in h.snippet
    assert all(h.inside == "" for h in st.search("rechtspersoonlijkheid", on=ON))

def test_a_store_replaced_by_another_process_is_picked_up_at_the_next_call(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path)); build_store(tmp_path, snapshot_date="2026-12-07")
    store_mod.reset(); held = store_mod.current(); assert held.info.snapshot_date == "2026-12-07"
    assert store_mod.current() is held                                   # unchanged file: the same open store
    replace_store(tmp_path, snapshot_date="2026-12-14")                 # helper: builds elsewhere, then os.replace; no reset
    assert store_mod.current().info.snapshot_date == "2026-12-14"
    assert held.info.snapshot_date == "2026-12-07" and held.search("rechtspersoonlijkheid", on=ON)   # a call in flight ends on its own file

def test_a_removed_store_is_reported_as_not_installed(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path)); build_store(tmp_path)
    store_mod.reset(); assert store_mod.current() is not None
    (tmp_path / "law.sqlite").unlink()
    assert store_mod.current() is None


def test_replacement_during_validation_is_checked_before_use(tmp_path, monkeypatch):
    monkeypatch.setenv('CLAUDE_PLUGIN_DATA', str(tmp_path))
    build_store(tmp_path, snapshot_date='2026-12-07')
    check = schema.check_store
    calls = []
    def replace_after_check(path):
        info = check(path)
        calls.append(1)
        if len(calls) == 1:
            replace_store(tmp_path, snapshot_date='2026-12-14')
        return info
    monkeypatch.setattr(schema, 'check_store', replace_after_check)
    store_mod.reset()
    assert store_mod.current().info.snapshot_date == '2026-12-14'
    assert len(calls) == 2


def test_excluded_version_has_no_units_or_outline(tmp_path):
    st = Store(build_store(tmp_path, extra_future_version='2027-01-10_0', ended_on={'BWBR0003045': '2026-12-31'}))
    bwb_id, label = 'BWBR0003045', '2027-01-10_0'
    assert st.units(bwb_id, label) == []
    assert st.units_between(bwb_id, label, '2918683', '2918683') == []
    assert st.outline(bwb_id, label) == []
    assert st.units(bwb_id, '2026-07-01_0') and st.outline(bwb_id, '2026-07-01_0')


@pytest.mark.parametrize('method, query', [('search', 'rechtspersoonlijkheid\x00x'), ('find_regulations', 'BW2\x00x')])
def test_embedded_nul_is_safe_in_both_searches(store, method, query):
    lookup = getattr(store, method)
    assert isinstance(lookup(query, on=ON) if method == 'search' else lookup(query), list)


def test_version_on_includes_stored_and_withdrawal_end_days(tmp_path):
    stored = Store(build_store(tmp_path, own_versions=[a_version('2026-01-01_0', valid_to=date(2026, 12, 31))]))
    assert stored.version_on('BWBR0003045', date(2026, 12, 31)).label == '2026-01-01_0'
    capped = Store(build_store(tmp_path / 'capped', ended_on={'BWBR0003045': '2026-12-31'}))
    assert capped.version_on('BWBR0003045', date(2026, 12, 31)).label == '2026-07-01_0'


def test_retry_caches_the_identity_of_the_opened_store(tmp_path, monkeypatch):
    monkeypatch.setenv('CLAUDE_PLUGIN_DATA', str(tmp_path))
    build_store(tmp_path, snapshot_date='2026-12-07')
    check = schema.check_store
    init = Store.__init__
    checks = []
    constructions = []

    def replace_after_check(path):
        info = check(path)
        checks.append(1)
        if len(checks) == 1:
            replace_store(tmp_path, snapshot_date='2026-12-14')
        return info

    def counted_init(self, path):
        constructions.append(1)
        init(self, path)

    monkeypatch.setattr(schema, 'check_store', replace_after_check)
    monkeypatch.setattr(Store, '__init__', counted_init)
    store_mod.reset()
    opened = store_mod.current()
    assert opened.info.snapshot_date == '2026-12-14'
    assert store_mod.current() is opened
    assert len(constructions) == 1
