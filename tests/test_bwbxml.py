from datetime import date
# tests/test_bwbxml.py
from pathlib import Path
import xml.etree.ElementTree as ET
import dataclasses, hashlib, re, pytest
from lawcore import bwbxml as x
from helpers import keeps, misread, unaccounted, with_marks
FIX = Path(__file__).parent / "fixtures"
def parsed(name): return x.parse_toestand((FIX / name).read_bytes())
BW2, BW2_2012 = parsed("bw2_2026_excerpt.xml"), parsed("bw2_2012_excerpt.xml")
RULE, ENIG, TREATY, SMALL = parsed("policy_rule.xml"), parsed("enig_artikel.xml"), parsed("treaty_notes.xml"), parsed("modern_small.xml")
FORMULA, MAP = parsed("formula_image.xml"), parsed("map_annex.xml")
MERGED, SUBTITLE, DIVISIONS = parsed("merged_cells_excerpt.xml"), parsed("subtitle_excerpt.xml"), parsed("annex_divisions.xml")
REAL = ["policy_rule.xml", "enig_artikel.xml", "treaty_notes.xml", "modern_small.xml", "bw2_2026_excerpt.xml", "bw2_2012_excerpt.xml",
        "formula_image.xml", "map_annex.xml", "treaty_not_in_force.xml", "withdrawal_coming.xml", "merged_cells_excerpt.xml",
        "subtitle_excerpt.xml", "annex_divisions.xml", "starts_later.xml"]
def doc(body):                                   # one article around the given content
    return ('<toestand bwb-id="BWBR0000001" inwerkingtreding="2020-01-01"><wetgeving stam-id="1"><regeling><regeling-tekst>'
            '<artikel stam-id="2" bwb-ng-variabel-deel="/Artikel1" status="goed"><kop><label>Artikel</label><nr>1</nr></kop>'
            + body + '</artikel></regeling-tekst></regeling></wetgeving></toestand>').encode()
def only(body):
    (u,) = x.parse_toestand(doc(body)).units; return u.text

def unit(p, **kw):
    (u,) = [u for u in p.units if all(getattr(u, k) == val for k, val in kw.items())]
    return u

def test_header():
    assert (BW2.bwb_id, BW2.version_date, BW2.title) == ("BWBR0003045", "2026-07-01", "Burgerlijk Wetboek Boek 2")
    assert SMALL.title == "Besluit vaststelling subsidieplafond Subsidieregeling VeiligheidNL 2022"

def test_article_one_text_and_identity():
    u = unit(BW2, path="/Boek2/Titeldeel1/Artikel1")
    assert (u.stam_id, u.kind, u.label, u.number, u.heading, u.status, u.in_force_from) == ("2918683", "artikel", "Artikel 1", "1", "", "goed", "1992-01-01")
    assert u.text.splitlines()[0] == ("1. De Staat, de provincies, de gemeenten, de waterschappen, alsmede alle "
        "lichamen waaraan krachtens de Grondwet verordenende bevoegdheid is verleend, bezitten rechtspersoonlijkheid.")
    assert "jci1.3" not in u.text and "  " not in u.text

def test_a_renumbered_provision_keeps_its_stam_id_across_two_real_versions():
    old = unit(BW2_2012, path="/Boek2/Titeldeel8/Afdeling1/Artikel335")
    new = unit(BW2, path="/Boek2/Titeldeel8/Afdeling1/Artikel336")
    assert old.stam_id == new.stam_id == "2923013" and (old.number, new.number) == ("335", "336")

def test_a_reused_number_is_another_provision():
    assert unit(BW2, path="/Boek2/Titeldeel7a/Artikel335").stam_id == "16819063"
    assert unit(BW2_2012, path="/Boek2/Titeldeel8/Afdeling1/Artikel336").stam_id == "2923023"

def test_a_not_yet_effective_article_with_and_without_a_start_date():
    u = unit(BW2, path="/Boek2/Titeldeel2/Artikel44a"); assert (u.status, u.in_force_from) == ("nogniet", "")
    u = unit(BW2_2012, path="/Boek2/Titeldeel4/Afdeling5/Artikel129a"); assert (u.status, u.in_force_from) == ("nogniet", "2013-01-01")

def test_statuses_are_kept_and_a_lapsed_article_without_a_number_element_still_has_its_number():
    assert {u.status for u in BW2.units} == {"goed", "vervallen", "nogniet"}
    u = unit(BW2_2012, path="/Boek2/Titeldeel4/Afdeling7/Artikel166")
    assert (u.label, u.number, u.status) == ("Artikel 166", "166", "vervallen")

def test_a_policy_rule_is_read_through_its_text_elements():
    assert len(RULE.units) == 20 and not any(u.kind == "artikel" for u in RULE.units)
    u = unit(RULE, path="/Circulaire.divisie3/Circulaire.divisie3.1/Tekst")
    assert (u.stam_id, u.kind, u.label, u.number, u.heading) == ("11665433", "tekst", "3.1", "3.1",
        "Elektronische aanlevering in het kader van de universele uitvoeringsvoorschriften")
    inner = unit(RULE, path="/Circulaire.divisie3/Circulaire.divisie3.1/Circulaire.divisie/Tekst")
    assert (inner.stam_id, inner.label, inner.number, inner.heading) == ("11665443", "tekst", "", "Bijzondere regeling")
    assert inner.text and inner.text not in u.text
    assert (unit(RULE, path="/Tekst").label, unit(RULE, path="/Aanhef").kind) == ("tekst", "circulaire.aanhef")
    assert (unit(RULE, stam_id="11665393").number, unit(RULE, stam_id="11665393").heading) == ("1", "Inleiding")

def test_a_decree_of_one_article_and_a_treaty_without_articles():
    assert [(u.kind, u.path, u.stam_id, u.label) for u in ENIG.units] == [
        ("aanhef", "/Aanhef", "4095143", "aanhef"), ("enig-artikel", "/Enig-artikel", "4095153", "enig-artikel"),
        ("regeling-sluiting", "/SlotformulierEnOndertekening", "4095163", "regeling-sluiting")]
    assert [(u.kind, u.path, u.stam_id, u.label, u.number) for u in TREATY.units] == [
        ("tekst", "/Verdrag/VerdragtekstI/Tekst", "10004802493", "Nr. I", "I"),
        ("tekst", "/Verdrag/VerdragtekstII/Tekst", "10004802513", "Nr. II", "II")]
    a = unit(SMALL, path="/ArtikelEnig"); assert (a.stam_id, a.label, a.number) == ("16437223", "Enig artikel", "Enig")

def test_a_superscript_a_subscript_and_a_footnote_do_not_change_what_the_sentence_says():
    assert only("<al>groter is dan 10<sup>5</sup> en CO<inf>2</inf>-opslag</al>") == "groter is dan 10^{5} en CO_{2}-opslag"
    assert only("<al>een bedrag van € 100<noot><noot.nr>1</noot.nr><noot.al>Zie artikel 2.</noot.al></noot> per jaar</al>") == \
        "een bedrag van € 100 [noot 1: Zie artikel 2.] per jaar"
    assert only("<al>tekst <omissie/> vervolg</al>") == "tekst [...] vervolg"
    note = unit(RULE, stam_id="11665523").text                                # the policy rule's one real footnote
    assert "(deelgerechtigden). [noot 1: Besluit van 19 maart 1997, nr. IFZ97/204M.] In dit onderdeel" in note

def test_running_text_is_written_through_and_everything_else_separates():
    assert only("<al>be<nadruk>lang</nadruk>rijk, zie <intref>artikel 2</intref>.</al>") == "belangrijk, zie artikel 2."
    assert only("<onbekend><x>100</x><y>200</y></onbekend>") == "100 200"                     # names this parser has never seen
    table = ("<table><tgroup cols='2'><tbody><row><entry><al>tot 10</al></entry><entry><al>5%</al></entry></row>"
             "<row><entry><al>vanaf 10</al></entry><entry><al>7%</al></entry></row></tbody></tgroup></table>")
    assert only(table).splitlines() == ["tot 10 | 5%", "vanaf 10 | 7%"]
    lids = "<lid><lidnr>1</lidnr><al>Eerste.</al></lid><lid><lidnr>2.</lidnr><al>Tweede:</al><lijst><li><li.nr>a.</li.nr><al>een;</al></li></lijst></lid>"
    assert only(lids).splitlines() == ["1. Eerste.", "2. Tweede:", "a. een;"]

TABLE = ('<table><tgroup cols="3"><colspec colname="c1"/><colspec colname="c2"/><colspec colname="c3"/>'
         '<thead><row><entry colname="c1">Verplichting</entry><entry namest="c2" nameend="c3">Gevolg</entry></row></thead>'
         '<tbody><row><entry colname="c1" morerows="1"><al>Melden</al></entry><entry colname="c2"><al>7 dagen</al></entry><entry colname="c3"><al>1% korting</al></entry></row>'
         '<row><entry colname="c2"><al>1 dag</al></entry><entry colname="c3"></entry></row></tbody></tgroup></table>')

MIDDLE = ('<table><tgroup cols="3"><colspec colname="c1"/><colspec colname="c2"/><colspec colname="c3"/>'      # a cell in the middle column covers two rows
          '<tbody><row><entry colname="c1"><al>2a</al></entry><entry colname="c2" morerows="1"><al>Artikel 2.15</al></entry><entry colname="c3"><al>2%</al></entry></row>'
          '<row><entry colname="c1"><al>2b</al></entry><entry colname="c3"><al>25–50%</al></entry></row></tbody></tgroup></table>')

def test_a_table_keeps_every_value_under_its_own_column():
    assert only(TABLE).splitlines() == ["Verplichting | Gevolg | (as left)", "Melden | 7 dagen | 1% korting", "(as above) | 1 dag |"]
    assert only(MIDDLE).splitlines() == ["2a | Artikel 2.15 | 2%", "2b | (as above) | 25–50%"]      # the percentage stays in the third column
    rows = unit(MERGED, stam_id="16610743").text.splitlines()                  # the real annex: its first column covers five rows
    assert any(r.startswith("| Verplichting | Korting met 1% per werkdag") and "overschreden: | Geen jaarbetaling" in r for r in rows)   # its first heading cell is empty
    assert ("(as above) | • periode verlengen (=verlengen rustperiode of inundatieperiode) | 7 kalenderdagen vóór de oorspronkelijke einddatum"
            " | Daags voor de oorspronkelijke einddatum") in rows                # the 7 days under the 1% reduction, the one day under the loss of the payment
    table_rows = [r for r in rows if "|" in r]; assert len(table_rows) == 13 and {r.count("|") for r in table_rows} == {3}

def test_a_column_without_a_number_follows_the_one_before_it():
    t = ('<table><tgroup cols="3"><colspec colnum="2" colname="b"/><colspec colname="c"/>'
         '<tbody><row><entry colname="c">3</entry></row><row><entry colname="b">2</entry></row></tbody></tgroup></table>')
    assert only(t).splitlines() == ["| | 3", "| 2 |"]

def test_a_provision_inside_a_provision_leaves_a_line_where_it_stands():
    inner = ('<al>De regeling luidt:</al><binnenwet><artikel stam-id="3" bwb-ng-variabel-deel="/Artikel1/ArtikelA" status="goed">'
             '<kop><label>Artikel</label><nr>A</nr></kop><al>Alleen voor minderjarigen.</al></artikel></binnenwet><al>Dit geldt vanaf mei.</al>')
    outer, nested = x.parse_toestand(doc(inner)).units
    assert outer.text.splitlines() == ["De regeling luidt:", "[a provision of its own stands here: stam 3]", "Dit geldt vanaf mei."]
    assert (nested.stam_id, nested.number, nested.inside, outer.inside) == ("3", "A", "2", "")
    assert nested.text.splitlines() == ["[this provision stands inside another one: stam 2]", "Alleen voor minderjarigen."]
    for name in REAL:                                                   # a chapter is not a provision holding others: no real text has either line
        assert all("provision of its own" not in u.text and "stands inside another" not in u.text and u.inside == "" for u in parsed(name).units)

def test_a_quoted_chapter_is_passed_through_to_its_articles():
    quoted = ('<lid><lidnr>1</lidnr><al>Luidt:</al><wetcitaat><hoofdstuk stam-id="7" bwb-ng-variabel-deel="/Artikel1/Hoofdstuk9" status="goed"><kop><label>Hoofdstuk</label><nr>9</nr></kop>'
              '<artikel stam-id="8" bwb-ng-variabel-deel="/Artikel1/Hoofdstuk9/Artikel44" status="goed"><kop><label>Artikel</label><nr>44</nr></kop><al>Tekst.</al></artikel></hoofdstuk></wetcitaat></lid>')
    outer, nested = x.parse_toestand(doc(quoted)).units                 # the quoted chapter has no text of its own: it is not a unit
    assert outer.text.splitlines() == ["1. Luidt:", "[a provision of its own stands here: stam 8]"]
    assert (nested.stam_id, nested.number, nested.text.splitlines()[0]) == ("8", "44", "[this provision stands inside another one: stam 2]")

def test_an_article_that_is_only_a_quoted_article_is_still_a_provision():
    only_quote = doc('<binnenwet><artikel stam-id="3" bwb-ng-variabel-deel="/Artikel1/Artikel1" status="goed">'
                     '<kop><label>Artikel</label><nr>1</nr></kop><al>Het bedrag is 500 euro.</al></artikel></binnenwet>')
    outer, nested = x.parse_toestand(only_quote.replace(b"<nr>1</nr></kop><binnenwet>", b"<nr>1</nr><titel>Uitsluitend voor minderjarigen</titel></kop><binnenwet>")).units
    assert (outer.stam_id, outer.number, outer.heading, outer.text) == ("2", "1", "Uitsluitend voor minderjarigen", "[a provision of its own stands here: stam 3]")
    assert (nested.stam_id, nested.number) == ("3", "1")          # two provisions go by this number: the reader lists both (Task 7, step 6)
    assert nested.text.splitlines() == ["[this provision stands inside another one: stam 2]", "Het bedrag is 500 euro."]

def test_a_provision_that_is_only_an_omission_mark_is_still_a_provision():
    assert only("<al><omissie/></al>") == "[...]"               # `only` fails when the document does not give exactly one unit

def test_what_a_provision_is_on_a_date_is_decided_in_one_place():
    u = unit(parsed("starts_later.xml"), stam_id="17624293"); assert (u.label, u.status, u.in_force_from) == ("Artikel Ia", "nogniet", "2027-01-01")
    days = (date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 2))
    assert [x.standing(u.status, u.in_force_from, d) for d in days] == ["nogniet", "started", "started"]
    assert x.standing("nogniet", "", days[2]) == "nogniet"                     # no start given: nothing says it has started
    assert x.standing("goed", "1992-01-01", days[0]) == "goed" and x.standing("vervallen", "1992-01-01", days[0]) == "vervallen"

def test_identity_comes_whole_or_the_text_is_refused():
    whole = doc("<al>Tekst.</al>"); assert [u.status for u in x.parse_toestand(whole).units] == ["goed"]
    for cut, message in ((b' bwb-ng-variabel-deel="/Artikel1"', "without a path"), (b' status="goed"', "without a status")):
        with pytest.raises(x.ParseError, match=message):               # the schema's default differs per element, so none is assumed
            x.parse_toestand(whole.replace(cut, b""))
    folded = doc('<divisie bwb-ng-variabel-deel="/Artikel1/Divisie1" status="nogniet"><kop><nr>1</nr></kop>'
                 '<al>Nog niet in werking.</al></divisie>')            # without a stam-id its text would become part of article 1, which is in force
    with pytest.raises(x.ParseError, match="status without an identity"):
        x.parse_toestand(folded)
    def chapter(outer, inner):
        return ('<toestand bwb-id="BWBR0000001" inwerkingtreding="2020-01-01"><wetgeving stam-id="1"><regeling><regeling-tekst>'
                f'<hoofdstuk stam-id="2" bwb-ng-variabel-deel="/Hoofdstuk1" status="{outer}"><kop><label>Hoofdstuk</label><nr>1</nr></kop>'
                f'<artikel stam-id="3" bwb-ng-variabel-deel="/Hoofdstuk1/Artikel1" status="{inner}"><kop><label>Artikel</label><nr>1</nr></kop>'
                '<al>Tekst.</al></artikel></hoofdstuk></regeling-tekst></regeling></wetgeving></toestand>').encode()
    bare = chapter("goed", "goed").replace(b'<artikel stam-id="3" bwb-ng-variabel-deel="/Hoofdstuk1/Artikel1" status="goed">',
                                           b'<artikel bwb-ng-variabel-deel="/Hoofdstuk1/Artikel1">')
    (owner,) = x.parse_toestand(bare).units
    assert owner.kind == "hoofdstuk" and "Tekst." in owner.text
    assert "artikel" in x.ALWAYS_IDENTIFIED and len(x.ALWAYS_IDENTIFIED) == 22 and not {"divisie", "tekst"} & x.ALWAYS_IDENTIFIED
    for outer, inner in (("nogniet", "goed"), ("vervallen", "goed"), ("nogniet", "vervallen")):
        p = x.parse_toestand(chapter(outer, inner))
        assert [u.status for u in p.units] == [inner] and p.status_conflicts == 1
    for outer, inner in (("goed", "nogniet"), ("goed", "vervallen"), ("nogniet", "nogniet")):       # all three occur in the real texts
        p = x.parse_toestand(chapter(outer, inner))
        assert [u.status for u in p.units] == [inner] and p.status_conflicts == 0

def test_waterschapswet_articles_keep_their_own_status():
    p = parsed("waterschapswet_excerpt.xml")
    a = unit(p, kind="artikel", number="84")
    assert a.status == "goed"
    assert "Het dagelijks bestuur is belast met de dagelijkse aangelegenheden van het waterschap." in a.text
    assert x.standing(a.status, a.in_force_from, date.today()) == "goed"
    assert unit(p, number="87").status == "vervallen"
    assert p.status_conflicts == 5

def test_withdrawn_article_keeps_its_notice():
    p = parsed("wpo_excerpt.xml")
    a = unit(p, kind="artikel", number="38c")
    assert a.status == "goed"
    assert a.text == "Dit artikel treedt niet meer in werking. Het artikel is ingetrokken door Stb. 2022/86."

def test_structuurtekst_needs_an_identified_owner_below_the_law():
    data = (FIX / "bw1_excerpt.xml").read_bytes()
    (owner,) = x.parse_toestand(data).units
    assert (owner.kind, owner.stam_id, owner.status) == ("afdeling", "12633113", "nogniet")
    assert owner.text == "Dit onderdeel is nog niet inwerking getreden"

    # Invent the refusal by removing the identified parents from a copy of the real excerpt.
    root = ET.fromstring(data)
    law = root.find("wetgeving")
    note = law.find(".//structuurtekst")
    law[:] = [note]
    with pytest.raises(x.ParseError, match="provision without an identity"):
        x.parse_toestand(ET.tostring(root))

def test_awb_articles_in_two_divisions_belong_to_the_annex_in_order():
    (annex,) = parsed("awb_excerpt.xml").units
    assert (annex.kind, annex.stam_id, annex.status) == ("bijlage", "12023653", "goed")
    passages = [
        "kan geen beroep worden ingesteld.",
        "kan beroep worden ingesteld bij de Afdeling bestuursrechtspraak van de Raad van State.",
        "kan beroep worden ingesteld bij de Centrale Raad van Beroep.",
        "kan beroep worden ingesteld bij het College van Beroep voor het bedrijfsleven.",
        "kan beroep worden ingesteld bij een gerechtshof.",
    ]
    positions = [annex.text.index(sentence) for sentence in passages]
    assert positions == sorted(positions)

def test_a_footnote_on_a_number_does_not_change_what_the_provision_is_looked_up_by():
    noted = doc("<al>x</al>").replace(b"<nr>1</nr>", b"<nr>4<noot><noot.nr>1</noot.nr><noot.al>Zie overgangsrecht.</noot.al></noot></nr>")
    (u,) = x.parse_toestand(noted).units
    assert u.number == "4" and u.label == "Artikel 4 [noot 1: Zie overgangsrecht.]"

def test_a_table_that_cannot_be_placed_says_so():
    broken = '<table><tgroup cols="2"><tbody><row><entry colname="zz">a</entry><entry>b</entry></row></tbody></tgroup></table>'
    assert only(broken).splitlines() == ["[table: the positions of its cells could not be determined; they are listed row by row]", "a | b"]

def test_a_table_inside_a_cell_is_not_passed_off_as_placed():
    def nested(low, high):
        return ('<table><tgroup cols="2"><tbody><row><entry>Tarief</entry><entry><lijst><li><li.nr>a.</li.nr><table><tgroup cols="2">'
                '<colspec colname="laag"/><colspec colname="hoog"/><thead><row><entry>Laag</entry><entry>Hoog</entry></row></thead>'
                f'<tbody><row>{low}{high}</row></tbody></tgroup></table></li></lijst></entry></row></tbody></tgroup></table>')
    for inner in (nested('<entry colname="laag">25%</entry>', ""), nested("", '<entry colname="hoog">25%</entry>')):
        lines = only(inner).splitlines()            # which inner column holds 25% is not kept, so the reader is told
        assert lines[0] == "[table: the positions of its cells could not be determined; they are listed row by row]" and "25%" in lines[1]

def test_a_heading_inside_a_provision_stays_in_its_text():
    models = ("<model><kop><titel>Alleen voor minderjarigen</titel></kop><al>€ 100</al></model>"
              "<model><kop><label>Model</label><nr>B</nr><titel>Vanaf 18 jaar</titel></kop><al>€ 200</al></model>")
    assert only(models).splitlines() == ["Alleen voor minderjarigen", "€ 100", "Model B Vanaf 18 jaar", "€ 200"]
    annex = unit(DIVISIONS, stam_id="10394073"); lines = annex.text.splitlines()          # the real annex: /Bijlage with seven divisions
    first = lines.index("1 Totaal aantal klachten dat bij de gemeentelijke antidiscriminatievoorziening is gemeld")
    assert lines[first + 1].startswith("| Klacht van ingezetene van deze gemeente") and "3 Maatschappelijk terrein" in lines[first:]
    assert any(l.startswith("2a Wettelijke discriminatiegronden [noot 1: Niet-wettelijke gronden: zie tabel 2c.") for l in lines)
    for start in ("2b Specifieke subcategorieën [noot 2: Tabel 2b bevat", "2c Niet-wettelijke gronden [noot 3: Het totaal van de klachten",
                  "4 Aard [noot 4: Een klacht kan betrekking hebben", "5 Klachtbehandeling [noot 5: Per klacht kunnen"):
        assert any(l.startswith(start) for l in lines)                                      # all five footnoted headings keep their footnote
    row = next(r for r in DIVISIONS.outline if r.path == "/Bijlage/Divisie1")               # and it is a row of the outline too
    assert (row.label, row.heading, row.stam_id) == ("1", "Totaal aantal klachten dat bij de gemeentelijke antidiscriminatievoorziening is gemeld", None)

def test_a_heading_keeps_its_subtitle():
    four = unit(SUBTITLE, stam_id="10003837483")                           # a tekst: its heading is the annex's
    assert (four.path, four.label, four.number) == ("/Verdrag/VerdragtekstIV/Tekst", "BIJLAGE IV", "IV")
    assert four.heading.startswith("LIJSTEN VAN GOEDEREN EN PRODUKTEN — die vallen onder de bepalingen van hoofdstuk IX")
    assert "versterkingsfactor groter is dan 10^{5} en" in four.text      # a threshold of 100,000, not 105
    assert next(r for r in SUBTITLE.outline if r.path == "/Verdrag/VerdragtekstII").heading == "TAKKEN VAN INDUSTRIE — bedoeld in artikel 41 van het Verdrag"

def test_an_image_is_named_where_it_stands_and_an_annex_that_is_only_a_map_is_still_a_provision():
    a = unit(FORMULA, path="/Artikel4"); lines = a.text.splitlines()
    assert (a.stam_id, a.images) == ("16455833", ("268888.png",)) and lines[0].endswith("mits deze berekening een positief bedrag oplevert:")
    assert lines[1] == "[afbeelding 268888.png]" and lines[2].startswith("2. Bij de toepassing van de formule")
    m = unit(MAP, path="/Bijlage"); assert (m.stam_id, m.kind, m.text, m.images) == ("8569173", "bijlage", "[afbeelding 240498.png]", ("240498.png",))
    assert unit(BW2, path="/Boek2/Titeldeel1/Artikel1").images == () and only('<al>zie:</al><plaatje><illustratie naam="1.png" alt="De formule"/></plaatje><al>waarin</al>').splitlines() == ["zie:", "[afbeelding 1.png: De formule]", "waarin"]

# tests/test_bwbxml.py
@pytest.mark.parametrize("name", REAL)
def test_every_real_fixture_is_read_as_written(name):
    p = parsed(name)                     # no list of signs worth keeping: a full stop in "artikel 3.19", a slash, a "≤" all count,
                                         # and so does the space between "1 januari 2014" and "55 jaar"
    assert misread(p, FIX / name) == []  # the text of every provision, every heading, every number a provision is looked up by, every image
    assert len({u.stam_id for u in p.units}) == len(p.units) == len({u.path for u in p.units})

def test_the_accounting_notices_one_changed_character(tmp_path):
    data = (FIX / "formula_image.xml").read_bytes(); p = parsed("formula_image.xml"); changed = tmp_path / "changed.xml"
    for old, new, stam in (("artikel 3.19", "artikel 319", "16455833"), ("1/9e", "19e", "16455803"), ("4.222.000,", "4.222.000", "16455813"),
                           ("artikel 3.19", "artikel 3. 19", "16455833")):       # the source keeps apart what the rendering has as one
        assert data.count(old.encode()) == 1
        changed.write_bytes(data.replace(old.encode(), new.encode())); assert unaccounted(p, changed) == [stam]
    bar = doc("<al>Zie: Do what we do best | Policy note | Government.nl</al>")          # a "|" of the text itself, as in BWBR0048868
    changed.write_bytes(bar); assert unaccounted(x.parse_toestand(bar), changed) == []
    changed.write_bytes(bar.replace(b"best | Policy", b"best Policy")); assert unaccounted(x.parse_toestand(bar), changed) == ["2"]

def test_the_second_reading_notices_a_changed_heading_number_or_image(tmp_path):
    changed = tmp_path / "changed.xml"
    def after(name, old, new):
        data = (FIX / name).read_bytes(); assert data.count(old) == 1
        changed.write_bytes(data.replace(old, new)); return misread(parsed(name), changed)
    assert after("merged_cells_excerpt.xml", "artikelen 2.4, tweede lid".encode(), "artikelen 24, tweede lid".encode()) == [("heading", "/Bijlage2"), ("heading", "16610743")]
    assert after("formula_image.xml", b'naam="268888.png"', b'naam="268889.png"') == [("images", "16455833")]
    one = doc("<al>Tekst.</al>"); changed.write_bytes(one.replace(b"<nr>1</nr>", b"<nr>1.1</nr>"))          # article 1 against a source that says 1.1
    assert misread(x.parse_toestand(one), changed) == [("heading", "/Artikel1"), ("heading", "2"), ("number", "2")]
    with_units = lambda p, change: dataclasses.replace(p, units=type(p.units)(change(u) for u in p.units))      # a change in the units only; the outline stays right
    annex = lambda u: dataclasses.replace(u, heading=u.heading.replace("artikelen 2.4", "artikelen 24"))
    assert misread(with_units(MERGED, annex), FIX / "merged_cells_excerpt.xml") == [("heading", "16610743")]
    inherited = lambda u: dataclasses.replace(u, number=u.number.replace(".", ""), label=u.label.replace(".", ""))
    wrong = misread(with_units(RULE, inherited), FIX / "policy_rule.xml")       # a policy rule's texts take label and number from the division around them
    assert wrong and {what for what, _ in wrong} == {"heading", "number"} and all(k in {u.stam_id for u in RULE.units} for _, k in wrong)
    moved = lambda u: dataclasses.replace(u, text=u.text.replace("2b | (as above) | 25–50%", "2b | 25–50% | (as above)"))     # every character still there
    late = lambda u: dataclasses.replace(u, status="goed") if u.stam_id == "17624293" else u                 # article Ia starts on 2027-01-01
    assert misread(with_units(parsed("starts_later.xml"), late), FIX / "starts_later.xml") == [("identity", "17624293")]
    turned = dataclasses.replace(RULE, units=RULE.units[::-1])
    assert misread(turned, FIX / "policy_rule.xml") == [("order", "")]
    twice = MIDDLE.replace("<tbody>", "<tbody>" + MIDDLE[MIDDLE.index("<row>", MIDDLE.index("<tbody>")):MIDDLE.index("</tbody>")])     # the same two rows twice
    two = doc(twice); changed.write_bytes(two); first = lambda u: dataclasses.replace(u, text=u.text.replace("2b | (as above) | 25–50%", "2b | 25–50% | (as above)", 1))
    assert misread(x.parse_toestand(two), changed) == [] and misread(with_units(x.parse_toestand(two), first), changed) == [("table", "2")]
    wide = doc(TABLE); changed.write_bytes(wide)          # its heading "Gevolg" names the second and third column
    upward = lambda u: dataclasses.replace(u, text=u.text.replace("Verplichting | Gevolg | (as left)", "Verplichting | Gevolg | (as above)"))
    assert misread(x.parse_toestand(wide), changed) == [] and misread(with_units(x.parse_toestand(wide), upward), changed) == [("table", "2")]
    empty = lambda u: dataclasses.replace(u, text=u.text.replace("(as above) | 1 dag |", "(as above) | 1 dag | (as above)"))      # a cell the source leaves empty
    assert ("table", "2") in misread(with_units(x.parse_toestand(wide), empty), changed)
    plain = doc('<table><tgroup cols="3"><colspec colname="c1"/><colspec colname="c2"/><colspec colname="c3"/><tbody><row><entry>Commissie</entry>'
                '<entry>1991</entry><entry></entry></row></tbody></tgroup></table>'); changed.write_bytes(plain)                   # no entry names its column
    shifted = lambda u: dataclasses.replace(u, text=u.text.replace("Commissie | 1991 |", "Commissie | (as above) | 1991 |"))      # the year would stand under the third heading
    assert misread(x.parse_toestand(plain), changed) == [] and misread(with_units(x.parse_toestand(plain), shifted), changed) == [("table", "2")]
    middle = doc(MIDDLE); changed.write_bytes(middle)
    assert misread(x.parse_toestand(middle), changed) == [] and misread(with_units(x.parse_toestand(middle), moved), changed) == [("table", "2")]
    sideways = lambda u: dataclasses.replace(u, text=u.text.replace("2b | (as above) | 25–50%", "2b | (as left) | 25–50%"))      # the article would be read as "2b"
    assert misread(with_units(x.parse_toestand(middle), sideways), changed) == [("table", "2")]
    assert not keeps("Artikel 11", "Artikel 1.1") and not keeps("op 1 januari 201455 jaar", "op 1 januari 2014 55 jaar") and keeps("a\nb | c", "a b|c")

def test_numbers_and_signs_stay_as_written_in_the_provision_that_states_them():
    p = parsed("formula_image.xml")                      # article 2 states what is owed for each licence; article 1 is the definitions
    assert re.search(r"€\s?4\.222\.000,", unit(p, stam_id="16455813").text) and "4.222.000" not in unit(p, stam_id="16455803").text
    assert "1/9e deel" in unit(p, stam_id="16455803").text          # a ninth of the capacity, not "19e"
    assert "op grond van artikel 3.19, eerste lid" in unit(p, stam_id="16455833").text
    assert "de onder paragraaf 3.1 geschetste" in unit(parsed("policy_rule.xml"), stam_id="11665473").text
    assert only("<al>Indien 10 ≤ p &lt; 20 en q ≥ √2, geldt 0,11%.</al>") == "Indien 10 ≤ p < 20 en q ≥ √2, geldt 0,11%."

@pytest.mark.parametrize("name", REAL)
def test_no_element_boundary_joins_two_words(name):
    data = (FIX / name).read_bytes(); inside = {u.stam_id for u in x.parse_toestand(data).units}
    marked = x.parse_toestand(with_marks(data, inside))
    #   helper in tests/helpers.py: the same document with the character U+241F put first and last in the content of every element that
    #   is, or lies inside, an element whose stam-id is in `inside` (so no mark lands outside a provision, where the parser refuses
    #   content), except the fifteen of bwbxml.THROUGH. It knows nothing else about the renderer.
    assert {u.stam_id for u in marked.units} == inside
    for u in marked.units:
        assert not re.search("[^\\W_]\u241f+[^\\W_]", u.text), (name, u.stam_id)

def test_only_the_heading_may_stand_outside_the_circulars_provisions():
    data = (FIX / "circular_excerpt.xml").read_bytes()
    units = x.parse_toestand(data).units
    assert [(u.stam_id, u.kind, u.heading) for u in units] == [
        ("6442333", "circulaire.aanhef", ""), ("6442343", "tekst", "")]
    assert units[0].text.endswith("Geacht college")
    assert units[1].text.startswith("Deze circulaire heeft in aanvulling")
    assert units[1].text.endswith("Andere verzoeken zullen niet worden gehonoreerd.")
    assert all("Inleiding" not in u.text for u in units)

    # Altered excerpt with a loose paragraph next to the heading.
    altered = data.replace(b"</kop>", b"</kop><al>Losse tekst.</al>", 1)
    with pytest.raises(x.ParseError, match="text outside any provision"):
        x.parse_toestand(altered)

@pytest.mark.parametrize("extra", [
    b'<noot><noot.nr>1</noot.nr><al>Voorbehoud.</al></noot>',
    b'<table><tgroup cols="1"><tbody><row><entry>Voorbehoud.</entry></row></tbody></tgroup></table>',
    b'Losse tekst.',
    b'<al>Losse tekst.</al>',
    b'<titel><noot><al>Voorbehoud.</al></noot></titel>',
])
def test_non_bare_heading_outside_a_provision_is_refused(extra):
    data = (FIX / "circular_excerpt.xml").read_bytes()
    altered = data.replace(b'<kop><titel>Inleiding</titel></kop>',
                           b'<kop><titel>Inleiding</titel>' + extra + b'</kop>', 1)
    assert altered != data
    with pytest.raises(x.ParseError, match="text outside any provision"):
        x.parse_toestand(altered)

def test_text_outside_any_provision_is_refused():
    doc = (b'<toestand bwb-id="BWBR0000001" inwerkingtreding="2020-01-01"><wetgeving><regeling><regeling-tekst>'
           b'<tekst><al>los</al></tekst></regeling-tekst></regeling></wetgeving></toestand>')
    with pytest.raises(x.ParseError, match="outside any provision"):
        x.parse_toestand(doc)

def test_a_document_without_text_has_no_units():
    doc = b'<toestand bwb-id="BWBR0000001" inwerkingtreding="2020-01-01"><wetgeving stam-id="1"><intitule stam-id="2" bwb-ng-variabel-deel="/Intitule" status="goed">Titel</intitule></wetgeving></toestand>'
    p = x.parse_toestand(doc); assert (p.units, p.outline, p.title) == ([], [], "Titel")

def test_the_document_must_be_the_one_asked_for():
    data = (FIX / "modern_small.xml").read_bytes()
    assert x.parse_toestand(data, bwb_id="BWBR0046971", version_date="2022-07-27").bwb_id == "BWBR0046971"
    for other in (dict(bwb_id="BWBR0003045", version_date="2022-07-27"), dict(bwb_id="BWBR0046971", version_date="2022-07-28")):
        with pytest.raises(x.ParseError, match="another document"):
            x.parse_toestand(data, **other)
    assert x.parse_toestand(data, bwb_id="BWBR0046971", label="2022-07-27_0").units
    rule = (FIX / "policy_rule.xml").read_bytes()                      # BWBR0031268, 2012-01-01_1
    assert x.parse_toestand(rule, bwb_id="BWBR0031268", version_date="2012-01-01", label="2012-01-01_1").units
    for sibling in ("2012-01-01_0", "2012-01-01_11", "2012-01-02_1", "2012-01-01", "2012-01-01_x"):   # the same day's other version; not a label
        with pytest.raises(x.ParseError, match="another document"):
            x.parse_toestand(rule, bwb_id="BWBR0031268", version_date="2012-01-01", label=sibling)
    with pytest.raises(x.ParseError, match="another document"):       # a root that does not say which version it is cannot be checked
        x.parse_toestand(rule.replace(b"/id/BWBR0031268/2012-01-01/1", b"/id/BWBR0031268"), bwb_id="BWBR0031268", label="2012-01-01_1")

def test_outline_is_in_document_order_with_depth():
    paths = [r.path for r in BW2.outline]
    assert paths.index("/Boek2/Titeldeel1") < paths.index("/Boek2/Titeldeel1/Artikel1")
    row = next(r for r in BW2.outline if r.path == "/Boek2/Titeldeel1/Artikel1"); assert (row.stam_id, row.depth) == ("2918683", 2)
    part = next(r for r in BW2.outline if r.path == "/Boek2/Titeldeel1"); assert (part.label, part.heading, part.stam_id) == ("Titel 1", "Algemene bepalingen", None)
    assert [r.path for r in TREATY.outline][-1] == "/Verdrag/VerdragtekstII/Tekst" and ENIG.outline      # never empty when there are units

def test_the_parser_revision_follows_the_source_file():
    assert x.parser_revision() == hashlib.sha256(Path(x.__file__).read_bytes()).hexdigest()[:16]

@pytest.mark.parametrize("data", [b"", b"<html><body>Service unavailable</body></html>",
                                  (FIX / "bw2_2026_excerpt.xml").read_bytes()[:4000], b"<toestand/>",
                                  b'<toestand bwb-id="BWBR0000001" inwerkingtreding="2020-01-01"/>'])
def test_incomplete_or_foreign_documents_are_refused(data):
    with pytest.raises(x.ParseError):
        x.parse_toestand(data)


@pytest.mark.parametrize("start", ["2027-01-01Z", "2027-01-01+01:00"])
def test_a_zoned_start_keeps_its_spelling_and_starts_on_its_calendar_day(start):
    data = (FIX / "starts_later.xml").read_bytes()
    changed = data.replace(b'inwerking="2027-01-01"', f'inwerking="{start}"'.encode())
    u = unit(x.parse_toestand(changed), stam_id="17624293")
    assert u.in_force_from == start
    assert x.standing(u.status, u.in_force_from, date(2026, 12, 31)) == "nogniet"
    assert x.standing(u.status, u.in_force_from, date(2027, 1, 1)) == "started"


def test_an_invalid_start_is_a_document_error():
    data = (FIX / "starts_later.xml").read_bytes()
    changed = data.replace(b'inwerking="2027-01-01"', b'inwerking="2027-02-29Z"')
    with pytest.raises(x.ParseError):
        x.parse_toestand(changed)


def test_a_number_alone_does_not_join_the_next_paragraph(tmp_path):
    data = (FIX / "bw2_2026_excerpt.xml").read_bytes()
    end = data.index(b"</lidnr>") + len(b"</lidnr>")
    changed = data[:end] + data[data.index(b"</lid>", end):]
    path = tmp_path / "changed.xml"
    path.write_bytes(changed)
    p = x.parse_toestand(changed)
    first = unit(p, stam_id="2918683")
    joined = dataclasses.replace(first, text=first.text.replace("1.\n2.", "1. 2.", 1))
    broken = dataclasses.replace(p, units=[joined if u is first else u for u in p.units])
    assert ("text", first.stam_id) in misread(broken, path)
    assert first.text.startswith("1.\n2. Andere lichamen")
    assert misread(p, path) == []


@pytest.mark.parametrize(("label", "heading"), [("Artikel 3 Het examen", ""), ("", "Artikel 3 Het examen")])
def test_the_second_reading_separates_label_and_heading(tmp_path, label, heading):
    data = (FIX / "bw2_2026_excerpt.xml").read_bytes()
    nr = b'<nr status="officieel">3</nr>'
    changed = data.replace(nr, nr + b"<titel>Het examen</titel>", 1)
    path = tmp_path / "changed.xml"
    path.write_bytes(changed)
    p = x.parse_toestand(changed)
    article = unit(p, path="/Boek2/Titeldeel1/Artikel3")
    assert (article.label, article.heading) == ("Artikel 3", "Het examen")
    assert misread(p, path) == []
    moved = dataclasses.replace(article, label=label, heading=heading)
    broken = dataclasses.replace(p, units=[moved if u is article else u for u in p.units])
    assert misread(broken, path) == [("heading", article.stam_id)]


@pytest.mark.parametrize("start", ["2027-01-01bogus", "2027-01-01+15:00"])
def test_a_start_with_an_invalid_suffix_is_a_document_error(start):
    data = (FIX / "starts_later.xml").read_bytes()
    changed = data.replace(b'inwerking="2027-01-01"', f'inwerking="{start}"'.encode())
    with pytest.raises(x.ParseError):
        x.parse_toestand(changed)


@pytest.mark.parametrize("start", ["2027-01-01Z", "2027-01-01+01:00", "2027-01-01-11:00", "2027-01-01+14:00"])
def test_a_start_with_a_valid_suffix_keeps_its_spelling(start):
    data = (FIX / "starts_later.xml").read_bytes()
    changed = data.replace(b'inwerking="2027-01-01"', f'inwerking="{start}"'.encode())
    u = unit(x.parse_toestand(changed), stam_id="17624293")
    assert u.in_force_from == start
    assert x.standing(u.status, u.in_force_from, date(2026, 12, 31)) == "nogniet"
    assert x.standing(u.status, u.in_force_from, date(2027, 1, 1)) == "started"
