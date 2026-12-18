import os, re, pytest
from pathlib import Path
from lawcore import bwbxml as x
from helpers import misread, with_marks

def unit(p, **kw):
    (u,) = [u for u in p.units if all(getattr(u, k) == val for k, val in kw.items())]
    return u

# tests/test_bwbxml_sample.py   (skipped unless CASA_LAW_SAMPLE names a folder of real texts; never run in CI)
SAMPLE = os.environ.get("CASA_LAW_SAMPLE")
@pytest.mark.skipif(not SAMPLE, reason="set CASA_LAW_SAMPLE to a folder of real version texts")
def test_every_sampled_real_text_parses_whole():
    files = sorted(Path(SAMPLE).glob("*.xml")); assert len(files) >= 200
    for f in files:
        bwb_id, label = f.stem.split("_", 1)
        p = x.parse_toestand(f.read_bytes(), bwb_id=bwb_id, version_date=label[:10], label=label)
        assert p.units and len({u.stam_id for u in p.units}) == len(p.units), f.name
        assert all(u.number for u in p.units if u.kind == "artikel"), f.name
        for u in x.parse_toestand(with_marks(f.read_bytes(), {u.stam_id for u in p.units})).units:
            assert not re.search("[^\\W_]\u241f+[^\\W_]", u.text), (f.name, u.stam_id)
        assert "[table:" not in "".join(u.text for u in p.units), f.name            # every sampled table can be placed
        assert misread(p, f) == [], f.name                                          # Task 3's second reading, over every sampled text
        if bwb_id == "BWBV0002811":         # articles 1 to 10 follow each other: nothing sorts "10" before "2"
            assert [u.number for u in p.units if u.kind == "artikel"][:10] == [str(n) for n in range(1, 11)]
        if bwb_id == "BWBR0014168":         # article 126a starts on 2027-01-01 inside a paragraph that is in force
            a = unit(p, stam_id="17960823"); assert (a.status, a.in_force_from) == ("nogniet", "2027-01-01")
        if bwb_id == "BWBR0034083":         # the annex of fines: a description over four columns says so three times, and takes no amount from the row above
            assert sum(r.endswith("(as left) | (as left) | (as left)") for r in unit(p, stam_id="12409063").text.splitlines()) == 7
            assert ("(as above) | (as above) | (as above) | (as above) | (as above) | Tot 14 uur tekort | (as above) | € 400 1)"
                    in unit(p, stam_id="12409063").text.splitlines())        # who is liable for the 400 euro stands three rows up, not to the left
        if bwb_id == "BWBR0022767":         # an annex whose cells name no column: the year of founding stays under its own heading
            rows = unit(p, stam_id="9266853").text.splitlines()
            assert "Naam commissie | Jaar oprichting | Jaar opheffing | Bijzonderheden" in rows and "Adviescommissie herziening | 12-3-1991 | Onbekend |" in rows
        if bwb_id == "BWBR0043061":         # a text four divisions deep takes its number from the division around it
            assert unit(p, stam_id="15319213").number == "3.5.3.1" and unit(p, stam_id="15319213").heading == "Modulaire zorg"
        if bwb_id == "BWBR0048099":         # article 3: two cells from above, then the two corrections, each in its own column
            assert "(as above) | (as above) | Niet-netlevering: 0,247 | Niet-netlevering: 0,000" in unit(p, stam_id="16732243").text.splitlines()
        if bwb_id == "BWBR0046986":
            assert unit(p, stam_id="16439753").images == ("268818.png",)               # article 5: a formula inside a list item
        if bwb_id == "BWBR0047683":         # annex 4: the cell with the legal basis covers rows 2a and 2b, so 2b's sanction stays in the third column
            a = unit(p, stam_id="16610283"); assert (a.label, a.number) == ("Artikel 1.1", "1.1")       # not article 11
            assert ("2b | Niet naleven meldingsplicht (RUS1) | 25–50% over de vastgestelde subsidie | (as above) | G&f & bijenteelt: n.v.t"
                    in unit(p, stam_id="16610763").text.splitlines())
        if bwb_id == "BWBR0048327":
            assert "10 ≤ p < 20 | 0,11%" in unit(p, stam_id="16785573").text        # the bracket a percentage falls in
        if bwb_id == "BWBV0004033":
            assert "versterkingsfactor groter is dan 10^{5} en" in unit(p, stam_id="10003837483").text      # a threshold of 100,000, not 105

REFUSED = os.environ.get("CASA_LAW_REFUSED")
@pytest.mark.skipif(not REFUSED or not Path(REFUSED).is_dir(), reason="set CASA_LAW_REFUSED to the first trial's refused texts")
def test_every_text_refused_in_the_first_trial_parses():
    files = sorted(Path(REFUSED).glob("*.xml"))
    assert len(files) == 13
    for f in files:
        bwb_id, label = f.stem.split("_", 1)
        p = x.parse_toestand(f.read_bytes(), bwb_id=bwb_id, version_date=label[:10], label=label)
        assert p.units, f.name

FULL_REFUSED = Path.home() / "Scratch/casa-law-data/2026-12-18-full-snapshot/refused"
@pytest.mark.skipif(not FULL_REFUSED.is_dir(), reason="full snapshot's refused texts unavailable")
def test_every_circular_refused_in_the_full_snapshot_parses():
    files = sorted(FULL_REFUSED.glob("*.xml"))
    assert len(files) == 5
    for f in files:
        bwb_id, label = f.stem.split("_", 1)
        p = x.parse_toestand(f.read_bytes(), bwb_id=bwb_id, version_date=label[:10], label=label)
        assert p.units, f.name
