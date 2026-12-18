# Law Store and Tools Implementation Plan (plan 1 of 2)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A law plugin that searches current Dutch legislation in a local store, reads any article in the version that applied on a given date with a fresh check against the official source, and keeps the store updated from weekly snapshots that a second repository builds and publishes.

**Architecture:** Two repositories. `casa-specialist-law` holds the bundled plugin `plugins/law/` (an MCP server over stdio, Python standard library only) whose package `lawcore` owns what reader and builder must agree on: version selection, XML parsing, the store's schema and the reader of the official repository. `casa-law-data` holds the weekly build, which imports `lawcore` from a pinned commit of the first repository, publishes each snapshot as a release, and commits its manifest. The installed store is one file and carries its own identity, so installing it is one rename. The specialist herself (role, doctrine, skills, persona) is plan 2, written after this plan is built and the five own-chat checks of the design's section 10 have run.

**Tech Stack:** Python 3.11-compatible, standard library only at runtime (`sqlite3` with FTS5, `xml.etree.ElementTree`, `urllib`, `lzma`, `hashlib`, `fcntl`). pytest for tests. GitHub Actions for CI and the weekly build.

**Spec:** The law specialist design of 2026-12-16 (sections 7.2 to 7.5, 9, 12 and the law items of section 10). Task 1 copies it and this plan into the repository under `docs/superpowers/`.

## Global Constraints

- Runtime code imports nothing outside the Python standard library and runs on CPython 3.11.
- A request to an official service is built only from a regulation's public identifier and the label of one of its published versions, both checked for form. Neither free text nor the date asked about leaves the box.
- Only `lawcore/official.py` (reads) and `install.py` (snapshot download) open a network connection. The search path opens none.
- On every read the list of versions is fetched fresh; nothing is reused from an earlier read.
- When the official list cannot be reached, a read returns the store's text marked `NOT VERIFIED since the snapshot of <date>`, and every other outcome of that read carries the same mark.
- Every tool result ends with a source line read from the same opened store file as the result's data.
- "In force" is worked out against the date asked about when a query runs, never fixed at build time.
- The store holds versions applying on the snapshot date and versions already published that apply later; past versions are fetched live.
- The build fails closed and keeps no "changed since" bookkeeping: every week it takes the official list of all regulations and asks each regulation in force for its own official version list. A list or a text that cannot be fetched, a digest that should match and does not, a document that is not whole, or a store that does not reconcile: nothing is published. What the official data itself lacks (a version the source offers no text for, a regulation without a listed version) is stored as that and listed in the manifest, never guessed around.
- Whole-file snapshots, no deltas. A snapshot that fails a check is discarded and the installed store stays.
- Size gate: if a compressed snapshot is over 1.5 GB, or the store over 4 GB, stop and report the numbers to the operator with what dropping each kind of regulation would save.
- Both repositories carry the note that this is not a substitute for a real lawyer; the data repository names its source and the CC0 licence.
- Nothing from a user's documents goes into a repository, an issue, a fixture or a request to an outside service. Fixtures are excerpts of published law (CC0) or invented.
- Reviews: Codex Astra and Terra on each code batch; a design-attack round on the install mechanism (Task 9) and on the weekly reconciliation (Task 11) before either is written.
- Facts about the official files this plan relies on, measured on 2026-12-16 on Civil Code Book 2, on one tax policy rule, and on a random sample of 400 version lists with the 200 current texts of the regulations in force among them. The sampled files, the counting scripts and the counts are kept outside the repository. A fact checked on fewer files says so.
  - **Version list.** `https://repository.officiele-overheidspublicaties.nl/bwb/<id>/manifest.xml`: root `work` with `label` (the identifier) and a `metadata` holding `datum_inwerkingtreding` (when the regulation took effect; missing in 6 of 400) and, once a withdrawal is known, `datum_intrekking`. Each version is an `expression` with `label` (`YYYY-MM-DD_N`), `datum_inwerkingtreding`, `einddatum` (`9999-12-31` when open), `zichtdatum_start`, `zichtdatum_eind`, `tijdstip_laatste_wijziging`, and a `manifestation label="xml"` with `hashcode` (sha512 hex), `size` and one `item` carrying `_deleted`. In the 1,054 expressions of the sample: all had the `xml` manifestation with one item, every label's date was its start date, and among the versions of one regulation that are visible today (view period contains today) and not deleted, none overlapped and none left a gap. Deleted items exist: `BWBR0042754` lists `2019-12-11_0`, deleted, which would otherwise overlap two others. Several labels can share a start date (`_0`, `_1`); the one to use has a view period that includes today.
  - **Withdrawal is a date of the regulation, not of its last version.** `datum_intrekking` is the day of the withdrawal, the first day the regulation no longer applies unless the withdrawal works back (below), and in all 400 lists it equals the `VervalDatum` of the list of regulations (both empty, or the same day). Of the 226 withdrawn regulations in the sample the last visible version ended the day before in 188, earlier in 21, and was still open-ended in 12 (`BWBR0037916`: withdrawn 2020-01-01, last version `2016-07-09_0` open; 8 of the 12 are withdrawals still to come, such as `BWBR0049677`: one version, open-ended, and a withdrawal on 2026-12-31). None ended on the withdrawal day or after it with an end date; 5 had no visible version at all. All 174 regulations not withdrawn had an open-ended last version. **A withdrawal can work back.** 25 of the 226 lists also give `datum_terugwerking_int` (always with `scope_terugwerking_int` `tot-en-met`), a day earlier than `datum_intrekking`: the withdrawal takes effect from that day. In all 20 of them that have a visible version, the last visible version ends the day before it (`BWBR0030852`: `datum_intrekking` 2025-08-12, `datum_terugwerking_int` 2017-10-26; the version that ran from 2017-10-26 to 2025-08-11 is no longer in view, and the visible text ends on 2017-10-25). The list of regulations carries only the first of the two dates, so for a regulation that has ended it says by when it ended at the latest, not its last day. **The day before the end is not always a day the regulation applied.** In 220 of the 226 a visible version applies on that day. In 5 the withdrawal works back to the regulation's start or before it and no version is visible at all (`BWBR0047285`: took effect 2023-01-01, withdrawn 2023-01-04 with effect back to 2023-01-01). In 1 the visible text ends earlier (`BWBR0020756`: withdrawn 2016-07-14, its last version ends 2016-07-02).
  - **The version list's fields, all of them.** Four rounds of review each found another date of a regulation that the plan did not know, so every field name was counted over all 542 lists on disk (the 418 sampled, the 120 of `survey/manifests-nested/`, the four fixtures), and each one is now either read or left out on purpose (the table in Task 2). About the regulation: `datum_inwerkingtreding` (534 lists), `datum_terugwerking_iwt` with `scope_terugwerking_iwt` (77: the commencement works back to an earlier day, which is why a version can start before the commencement date), `datum_intrekking` (228), `datum_terugwerking_int` with `scope_terugwerking_int` (25), `datum_materiele_uitwerking` (65), `datum_totstandkoming` (34, treaties), `datum_voorlopige_toepassing` (3, treaties), `tijdstip_wti_toegevoegd`, `tijdstip_laatste_wijziging_wti` and `wti_locatie` (all 542). About a version: `datum_inwerkingtreding`, `einddatum`, `zichtdatum_start`, `zichtdatum_eind`, `tijdstip_toegevoegd`, `tijdstip_laatste_wijziging` (all 1,490 versions), and of its XML `hashcode` and `size` (all 1,490). Nothing else occurs.
  - **A regulation can be spent without being withdrawn.** `datum_materiele_uitwerking` is the day from which a regulation has no effect left (a tariff decision for one year, a one-off scheme). It is not a withdrawal: of the 65 lists that give it, 56 have no withdrawal and keep an open-ended current version, and for 54 the day is past. The official site keeps such a text as current and warns above it: for `BWBR0042998` (spent since 2022-01-01) it reads "Let op: Deze regeling is materieel uitgewerkt. [Regeling materieel uitgewerkt per 01-01-2022.]" beside "Geldend van 01-01-2020 t/m heden". 24 of the 200 sampled current texts are of such a regulation. The list of regulations does not carry this date. A treaty can be applied provisionally without a commencement date (`BWBV0003661`: `datum_voorlopige_toepassing` 1978-03-31, no commencement, withdrawn 2020-06-29).
  - **A date that works back comes with a scope, and the scope moves it by a day.** `scope_terugwerking_iwt` is `tot-en-met` in 70 of the 77 lists and `tot` in 7; `scope_terugwerking_int` is `tot-en-met` in all 25. Where the versions follow the date, a `tot-en-met` date is the first day of the first version (54 of 54), and a `tot` date is the day before it (3 of 3: `BWBR0035751`, date 2007-07-01, first version from 2007-07-02). So `tot-en-met` includes the day named and `tot` does not.
  - **A list need not start at commencement.** The first visible version started after the regulation took effect in 37 of 400 (Book 2: in force since 1976, first listed version 2002-04-23) and before it in 46 (retroactive effect: `BWBR0031268` took effect on 2012-02-14 and has a version valid from 2012-01-01).
  - **The listed digest describes the served file only for recently processed versions.** Of the 200 current texts, all 78 whose entry has a `tijdstip_laatste_wijziging` on or after 2020-04-02 hashed to the listed `hashcode`; none of the 122 last changed on or before 2020-02-18 did, and their listed `size` differs too (`BWBR0031268` `2012-01-01_1`: listed 10,090 bytes, served 106,500). So `hashcode`, `size` and `tijdstip_laatste_wijziging` together are a token for "this entry changed", and the digest is a check on the bytes only for entries changed on or after `2020-07-01`. When a regulation is processed again its entries are stamped again (every entry of Book 2 carries a stamp of 2024 or 2026).
  - **Text.** A version's text is at `.../bwb/<id>/<label>/xml/<id>_<label>.xml`: root `toestand` whose `bwb-id` is the identifier and whose `inwerkingtreding` is the label's date (all 200), with a `wetgeving` child that holds `intitule`, `citeertitel` and one of `wet-besluit`, `regeling`, `verdrag`, `circulaire`. Elements that matter carry `stam-id`, `bwb-ng-variabel-deel` (a path) and `status`; the only status values on 5,734 such elements were `goed`, `vervallen` and `nogniet`. 20 of the 200 texts have no `artikel` at all. Text sits in `artikel`, in `tekst` (under a `circulaire.divisie` or a `verdragtekst`), `bijlage`, `divisie`, `enig-artikel`, `structuurtekst`, `verdragtekst`, and in preambles and closings (`aanhef`, `wetsluiting`, `regeling-sluiting`, `circulaire.aanhef`, `circulaire-sluiting`). Giving every piece of text to its nearest enclosing element with a `stam-id` (prototype `proto.py` in the samples folder) left no text over in any of 203 texts, gave each at least one unit and no unit inside another, with `stam-id` and path unique within a version. A unit without a `kop` of its own (every `tekst`, 629 of them) takes its number and title from the nearest `kop` around it; 10 of the 629 have none around them either (a policy text that begins without any heading, `BWBR0042888`) and go by their kind. Taking label and number from the `kop` gave every one of 4,699 articles a number.
  - **Running text, from the official schema.** Of the 323 texts, 322 name the schema `https://repository.officiele-overheidspublicaties.nl/Schema/BWB-toestand/2016-1/xsd/toestand_2016-1.xsd`; one, the policy rule of 2012 that is a fixture (`BWBR0031268` at `2012-01-01_1`), names the earlier `toestand_2015-2.xsd`, which was not read. What follows about what the schema allows is said of 2016-1; the older text is held to the same rules by its own rendering tests and by the accounting tests that run over every fixture. The 2016-1 schema builds on `toestand_base_2016-1.xsd` (both kept outside the repository, with the script that lists what follows). The schema allows exactly twenty elements inside a sentence: `nadruk`, `ovl`, `unl`, `sup`, `inf`, `omissie` (its group `tekst.minimaal`); `aanhaling`, `noot`, `nootref` (`tekst.algemeen`); `afk`, `cit`, `dfn`, `dossierref`, `extref`, `extref-groep`, `indexterm`, `intref`, `intref-groep` (`tekst.maximaal`); `redactie`, `tekstcorrectie`. Everything else is structure. Three of the twenty change what a sentence says when their text is simply joined to it: `sup` and `inf` (`10<sup>5</sup>` is a threshold of 100,000 in the treaty `BWBV0004033`; 93 and 200 uses in the sample) and `noot`, a footnote standing in the middle of a sentence (193 uses). The sample holds 115 different element names under `wetgeving`, the schema 198: a rule that depends on having seen every name is not safe.
  - **Content that is not text.** An `illustratie` is an image file named by its `naam`; the sample has 154 of them in 17 of the 200 texts. They carry formulas, tables and maps: article 4 of `BWBR0047048` gives its restitution formula only as `268888.png`, and the annex of `BWBR0020054` is one map and nothing else (5 provisions of the sample are images only). The page `https://wetten.overheid.nl/<id>/<date>/<n>` of a version labelled `<date>_<n>` shows them (checked on `BWBR0047048/2023-01-01/0`).
  - **Tables and headings.** A table is a `tgroup` with `cols` columns, named by `colspec`; an `entry` says where it stands by `colname`, or by `namest` and `nameend` when it covers several columns, and covers `morerows` further rows. In the sample's 182 tables with 3,043 rows, 256 rows hold fewer entries than the table has columns, 115 entries cover more than one row and 186 more than one column: listing a row's entries one after another puts a value under the wrong column (in annex 2 of `BWBR0047683`, a deadline under the wrong sanction). Placing every entry by those attributes filled every position of every row in all 182 tables, with no position claimed twice. The schema also allows `spanname` (through `spanspec`) and a nested `entrytbl`; the sample has neither. A `kop` holds `label`, `nr`, `titel` and `subtitel` and nothing else (schema); 4 headings of the sample have a `subtitel`, each a qualification of the title ("bedoeld in artikel 4 van het Verdrag"). Every one of the 6,972 `kop` elements of the sample belongs to an element with a path, but not every one to an element with a `stam-id`: 817 are headings of a `divisie` inside an annex (`BWBR0027116`: "1 Totaal aantal klachten ..." above a table), and the schema also allows a `kop` in a `model` and in a quoted article (`citaat-artikel`), which have neither path nor `stam-id`. Such a heading says what the text under it is about, inside one provision. A `kop` can itself hold a footnote. In the sample the parts of a `kop` that hold other elements are `titel` and `subtitel` (references, emphasis, six footnotes); no `nr` does, though the schema allows it. **A provision inside a provision is allowed by the schema and was not found.** The schema lets an element with a `stam-id` stand in another one in three ways (`samples/schema/nesting.py` derives this from the two schema files): as a direct child (a chapter's articles, an annex's divisions); through `wettekst` or `vrije-tekst`, the two structure wrappers of a treaty text; and inside quoted or amending law (`binnenwet`, `wetcitaat`, `wijziging`, `wijzig-lid`, `wijzig-lid-groep`), which can stand in an `artikel`, `enig-artikel`, `lid`, `bijlage`, `divisie` or `tekst`. None of 323 real texts has the third kind, or any of those five elements at all: the 203 sampled texts, and 120 current texts of amending and introducing laws chosen by title for this question (`survey/texts-nested/`, fetched by `survey/nested.py`). In the same 323 texts no element with content of its own holds a provision in any of the three ways. **Identity comes whole, or the text is refused.** The schema makes `stam-id`, `bwb-ng-variabel-deel` and `status` each optional, and gives `status` the default `goed` for some elements (`artikel`, `bijlage`, `verdrag`, the closing formulas) and none for others (`aanhef`, `hoofdstuk`, `circulaire.divisie`, `structuurtekst` and more; `toestand_base_2016-1.xsd`); a parser that does not read the schema sees only what is written. The official texts write the three together. In the 323 texts every element with a `stam-id` except the root also has a path (9,587 of 9,587); every one of them states its status, `goed`, `nogniet` or `vervallen` (9,264), except the `citeertitel`, which is the title (323); and no element without a `stam-id` states one of those three. Which kinds of element carry identity is as regular: 22 kinds carry a `stam-id` every time they occur (9,263 elements: `artikel`, `enig-artikel`, `aanhef`, `intitule`, `citeertitel`, `boek`, `deel`, `titeldeel`, `hoofdstuk`, `afdeling`, `paragraaf`, `sub-paragraaf`, `structuurtekst`, `bijlage`, `verdrag`, `verdragtekst`, `wetsluiting`, `regeling-sluiting`, `circulaire.aanhef`, `circulaire.divisie`, `circulaire-sluiting` and the root), while `divisie` and `tekst` occur with one (12 and 635) and without (850 and 1), and without one their text belongs to the provision around them, which is the unit rule at work. And a part that is not in force holds nothing that is: of the 713 identified elements whose nearest identified ancestor states `nogniet` or `vervallen`, every one states the same status as that ancestor (684 and 29), while a part that is `goed` holds provisions of all three kinds. So the parser refuses a text in which an element other than the root has a `stam-id` and no path, a unit states no status, an element without a `stam-id` states one of the three, an element of one of the 22 kinds has no `stam-id`, or an identified element states another status than a nearest identified ancestor that is `nogniet` or `vervallen`. Reading on would lose a heading that has no row to stand in, guess a status, fold a provision that is not yet in force into the text of one that is, serve an article as text of its chapter and deny that the article exists, or show as in force an article of a chapter that is not. The 22 names are a list for refusing, kept in `bwbxml.ALWAYS_IDENTIFIED`; what is a unit is still decided without one. The first full build shows whether a real text does any of it (Task 13). Five images carry a description in `alt`.
  - **The file of a regulation's general facts has its own stamp.** Every one of the 418 version lists gives `tijdstip_laatste_wijziging_wti`, the last change of the `.WTI` file; in 51 lists of regulations not withdrawn it is later than the last change of any version, so the issuing body can change while no text does.
  - **A text can be listed while nothing of it is in force.** Only a `verdrag` carries a `status` of its own. In 5 of the 27 sampled treaties it is `nogniet`; every provision in those texts is `nogniet` too and the version list gives the regulation no `datum_inwerkingtreding`, although its one version is listed as valid from the day the treaty was concluded, with an open end (`BWBV0003023`). So a version that covers a date says that there is a text for that date, not that the regulation is in force.
  - **Articles** (checked on Book 2). An `artikel` carries `stam-id`, `versie-id`, `bwb-ng-variabel-deel`, `label`, `status`, and usually `inwerking`; an article with status `nogniet` may carry one (article 129a in the version of 2012-10-01: `2013-01-01`) or none (article 44a in the version of 2026-07-01). `stam-id` follows a provision when it is renumbered: article 335 of 2012 (`stam-id` 2923013) is article 336 in 2026 with the same `stam-id`, while "Artikel 335" in 2026 is another provision (`stam-id` 16819063). The number is in `kop/nr`; a lapsed article can have only `kop/label` ("Artikel 166"); 69 articles of the sample have no `label` attribute, and a `label` attribute can carry editorial marks (`Nr. I[J1]`).
  - **The list of regulations.** `https://zoekservice.overheid.nl/BWBIdService/BWBIdList.xml.zip` is one file (3.8 MB; inside it `BWBIdList.xml`, 48 MB) that names every regulation. Its root `BWBIdServiceResultaat` (namespace `http://schemas.overheid.nl/bwbidservice`) holds `GegenereerdOp` (the day it was generated; on 2026-12-16 it was that day's, made at 06:05) and one `RegelingInfo` per regulation with `BWBId`, `DatumLaatsteWijziging`, `VervalDatum` (empty while the regulation has no end), `OfficieleTitel`, `CiteertitelLijst/Citeertitel` (`titel`, `status`, `InwerkingtredingsDatum`; 730 regulations have more than one), `NietOfficieleTitelLijst/NietOfficieleTitel`, `AfkortingLijst/Afkorting`, `RegelingSoort`. On 2026-12-16: 47,170 regulations, all identifiers different; 25,444 with a `VervalDatum` before that day, 21,726 with none or one from that day on. `VervalDatum` is the first day a regulation no longer applies: the same day as `datum_intrekking` above. Four identifiers have fewer than seven digits (`BWBW5113`).
  - `<id>.WTI` starts with `algemene-informatie`, which holds the issuing body (`eerstverantwoordelijke`) and the legal areas (`rechtsgebieden/rechtsgebied/hoofdgebied`); the file can be 13 MB, the part needed is at its start. The list above does not carry either.
  - The search service (`zoekservice.overheid.nl/sru/Search`) returns its results in pages; this plan does not use it.
  - GitHub Actions: a workflow-level `concurrency` group lets one run of the group be in progress and one wait; a scheduled workflow in a public repository is disabled after 60 days without repository activity.
  - SQLite's `INSERT INTO t(t, rank) VALUES('integrity-check', 1)` on an FTS5 table with external content raises when an indexed row is missing, a content row is not indexed, or an indexed row's text differs from its content row. It needs a connection opened for writing (on a read-only one it fails with "attempt to write a readonly database") and leaves the file's bytes unchanged. `PRAGMA integrity_check` reports none of the three, and a row count of the FTS table does not either; the row count of the index's `<name>_docsize` table, readable on a read-only connection, shows the first two. All tried on SQLite 3.46.1.

## Review Focus

1. A regulation without articles (a policy rule, a treaty, a decree of one article): it must still be found by search and read by `get_article`. Tests in Task 3, on three real texts, and in Task 7.
2. An article number that occurs more than once in a regulation (annexes, "Artikel I" of an amending act): `get_article` lists the candidates and never returns the first one silently. Test in Task 7.
3. An article, a range or an outline longer than the output bound: cut cleanly, and everything can be read by calling again. Tests in Task 7.
4. The official source answers slowly, with an error page, or with a truncated file: a read returns the store's text marked not verified, or a clear error, within its timeout, and never a partial article. Tests in Tasks 5 and 7.
5. The disk fills up, the download breaks, or two updates run at once: the installed store is untouched or newer, never older or half-written. Tests in Task 9.

---

## File structure

`casa-specialist-law` (this plan creates only what the plugin needs):

| Path | Responsibility |
|---|---|
| `plugins/law/.claude-plugin/plugin.json`, `plugins/law/.mcp.json` | Plugin manifest (tools, result contract, setup tool) and server launch |
| `plugins/law/server/law_server.py` | JSON-RPC loop, tool table, bounds, source line |
| `plugins/law/server/lawcore/versions.py` | Parse a version list; choose the version for a date |
| `plugins/law/server/lawcore/bwbxml.py` | Turn a version's XML into units of text and an outline |
| `plugins/law/server/lawcore/schema.py` | The store's tables; write a store; check a store |
| `plugins/law/server/lawcore/official.py` | The only code that reads from the official repository |
| `plugins/law/server/store.py` | Read-only queries on the installed store |
| `plugins/law/server/read.py` | `get_article` and `get_regulation`: fresh version check, store or live text, provision identity |
| `plugins/law/server/install.py` | `setup_law` and `update_law`: download, verify, one rename |
| `tests/` | pytest; `tests/conftest.py` puts `plugins/law/server` on `sys.path`; modules import each other by bare name (`import store`, `from lawcore import versions`), as the server does when started as a script |
| `tests/fixtures/` | Official files (CC0), whole or cut down: two excerpts of Civil Code Book 2, four small real texts, five real version lists |

`casa-law-data`:

| Path | Responsibility |
|---|---|
| `build/inventory.py` | Read the official list of all regulations |
| `build/fetch.py` | Polite fetching with retry; an optional cache of version texts, under their list entry |
| `build/assemble.py` | Bring every regulation in the store up to date; reconcile |
| `build/publish.py` | Compress, write `manifest.json`, run the publication checks |
| `build/__main__.py` | `python -m build snapshot` |
| `.github/workflows/weekly.yml`, `tests.yml` | The scheduled build; CI |
| `manifests/` | One manifest per snapshot, committed by each run |

---

### Task 1: Create the two repositories with their guards

**Files:**
- Create in the repository `casa-specialist-law`: `README.md`, `LICENSE` (copy of `casa-specialist-mtg/LICENSE`), `.gitignore`, `tests/conftest.py`, `tests/requirements.txt` (`pytest`), `.github/workflows/tests.yml`, `.githooks/pre-commit`, `.githooks/pre-push`, `scripts/setup-dev.sh`, `scripts/deny-sweep.sh`, `.gitleaks.toml`, `scripts/run-gitleaks.sh`, `docs/superpowers/specs/2026-12-16-law-specialist-design.md`, `docs/superpowers/plans/2026-12-16-law-store-and-tools.md`
- Create in the repository `casa-law-data`: `README.md`, `LICENSE`, `.gitignore`, `tests/requirements.txt`, `.github/workflows/tests.yml`
- Test: `tests/test_guards.py` (specialist repository)

**Interfaces:**
- Produces: both repositories on GitHub under the operator's account, public, default branch `main`, the standard label set (`gh label clone bonzanni/ha-casa-app -R <repo>`); `scripts/deny-sweep.sh <staged|tree|range>` exits non-zero on a hit.

The deny-list of private names is not in the repository. `scripts/deny-sweep.sh` reads patterns from the file named by `CASA_LAW_DENYLIST`, default `.config/casa-law/denylist.txt` under the home directory, one extended regular expression per line; a missing file is an error in the hooks and a skip in CI (CI runs gitleaks only). Copy the structure of `casa-specialist-finance/scripts/deny-sweep.sh`, `run-gitleaks.sh` and `.githooks/`, without its account-number scanner.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_guards.py
import os, subprocess, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]

def run(tmp_path, text, patterns):
    deny = tmp_path / "deny.txt"; deny.write_text(patterns)
    work = tmp_path / "tree"; work.mkdir(); (work / "a.md").write_text(text)
    return subprocess.run([str(ROOT / "scripts/deny-sweep.sh"), "tree", str(work)],
                          env={**os.environ, "CASA_LAW_DENYLIST": str(deny)}, capture_output=True, text=True)

def test_sweep_refuses_a_listed_name(tmp_path):
    r = run(tmp_path, "the deed of Voorbeeld Holding B.V.\n", "Voorbeeld Holding\n")
    assert r.returncode != 0 and "a.md" in r.stdout + r.stderr

def test_sweep_passes_clean_text(tmp_path):
    assert run(tmp_path, "artikel 2:216 BW\n", "Voorbeeld Holding\n").returncode == 0

def test_sweep_fails_without_a_list(tmp_path):
    r = subprocess.run([str(ROOT / "scripts/deny-sweep.sh"), "tree", str(tmp_path)],
                       env={**os.environ, "CASA_LAW_DENYLIST": str(tmp_path / "missing")}, capture_output=True)
    assert r.returncode != 0
```

- [ ] **Step 2: Run it** — `python3 -m pytest tests/test_guards.py -q` — expected: FAIL, script missing.
- [ ] **Step 3: Write the guards and the scaffolding.** README of each repository opens with what it is, then the paragraph "This is not a substitute for a real lawyer. It reads published law and your own documents and says what it rests on; for a decision that matters, ask one." The data repository's README adds the source (the Dutch government's Basiswettenbestand) and its CC0 licence. `tests.yml` in both: Python 3.11 and 3.12, `pip install -r tests/requirements.txt`, `python3 -m pytest tests/ -q`, then `scripts/run-gitleaks.sh tree` (specialist repository only).
- [ ] **Step 4: Run it** — expected: 3 passed.
- [ ] **Step 5: Create the remote repositories and push.** Creating public repositories is the operator's decision: this step runs only after the operator has confirmed it for both names. In the specialist repository: `git init -b main`, `scripts/setup-dev.sh` (sets `core.hooksPath`), first commit, `gh repo create bonzanni/casa-specialist-law --public --source . --push`. In the data repository, which has no hooks and no such script (it holds public law and build code only): `git init -b main`, first commit, `gh repo create bonzanni/casa-law-data --public --source . --push`. Then the label clone for both. Both are git repositories, so nothing is added to the local `projects-sidecars` configuration.
- [ ] **Step 6: Verify** — `gh run list -R bonzanni/casa-specialist-law -L 1` shows the `tests` workflow green.

### Task 2: Choosing the version for a date (`lawcore/versions.py`)

**Files:**
- Create: `plugins/law/server/lawcore/__init__.py` (empty), `plugins/law/server/lawcore/versions.py`
- Create, each the complete real version list as fetched on 2026-12-16: `tests/fixtures/manifest_bw2.xml` (`BWBR0003045`), `manifest_withdrawn_open.xml` (`BWBR0037916`: withdrawn on 2020-01-01, last version open-ended), `manifest_deleted.xml` (`BWBR0042754`: a deleted version that would overlap two others), `manifest_retroactive.xml` (`BWBR0031268`: took effect 2012-02-14, a version valid from 2012-01-01, withdrawn 2014-07-04), `manifest_withdrawn_back.xml` (`BWBR0030852`: withdrawn on 2025-08-12 with effect back to 2017-10-26), `manifest_withdrawn_whole.xml` (`BWBR0047285`: withdrawn back to its first day, no visible version), `manifest_withdrawn_gap.xml` (`BWBR0020756`: its last version ends twelve days before the withdrawal), `manifest_spent.xml` (`BWBR0042998`: took effect 2020-01-01, materially spent since 2022-01-01, not withdrawn, one open-ended version), `manifest_spent_withdrawn.xml` (`BWBR0037538`: took effect 2016-01-13 with effect back to 2015-01-01, spent since 2018-01-13, withdrawn on 2022-02-26 with effect back to 2021-01-01), `manifest_back_exclusive.xml` (`BWBR0035751`: took effect 2014-11-15 with effect back to, not including, 2007-07-01; its first version starts 2007-07-02), `manifest_provisional.xml` (`BWBV0003661`: a treaty applied provisionally from 1978-03-31, no commencement date, withdrawn 2020-06-29), `manifest_withdrawal_coming.xml` (`BWBR0049677`: one open-ended version, withdrawal on 2026-12-31), `manifest_treaty_not_in_force.xml` (`BWBV0003023`: no commencement date, one open-ended version; used in Tasks 6 and 7), `manifest_modern_small.xml` (`BWBR0046971`: one version, `2022-07-27_0`). All fourteen are kept in the official sample of 2026-12-16, kept outside the repository, as `<id>-manifest-<date>.xml` (the last ten as `survey/manifests/<id>.xml`).
- Test: `tests/test_versions.py`

**Interfaces:**
- Produces:

```python
OPEN_END = date(9999, 12, 31)
DIGESTS_FROM = "2020-07-01"     # entries the source last changed from this day on carry a digest of the served file
class ManifestError(Exception): ...
@dataclass(frozen=True)
class Work:
    bwb_id: str
    commenced: date | None      # datum_inwerkingtreding of the regulation as a whole
    withdrawn: date | None      # datum_intrekking: the day of the withdrawal; None while no withdrawal is known
    works_back_to: date | None  # datum_terugwerking_int: the earlier day a withdrawal takes effect from, when it works back
    #   property ends: date | None = the earlier of withdrawn and the first day the withdrawal works back to (works_back_to, or the day
    #   after it when works_back_scope is "tot"), of those given: the first day the regulation no longer applies
    wti_changed: str = ""       # tijdstip_laatste_wijziging_wti as given: when the regulation's general facts last changed
    commenced_back_to: date | None = None   # datum_terugwerking_iwt: the earlier day the commencement works back to
    commenced_back_scope: str = ""          # scope_terugwerking_iwt as given: "tot-en-met" (that day included) or "tot" (not included)
    works_back_scope: str = ""              # scope_terugwerking_int, likewise
    spent: date | None = None               # datum_materiele_uitwerking: from this day it has no effect left, though it is not withdrawn
    provisional_from: date | None = None    # datum_voorlopige_toepassing: a treaty applied provisionally from this day
    fields: tuple[str, ...] = ()            # the names of the fields the list gives about the regulation, as found, sorted
def cautions(work: Work, on: date) -> list[str]      # what must stand before any text of the regulation read for `on`
def facts(work: Work, on: date) -> list[str]         # cautions, then the rest of what the list says about the regulation as a whole
@dataclass(frozen=True)
class Version:
    label: str; valid_from: date; valid_to: date; seen_from: date; seen_to: date
    listed_sha512: str; listed_size: int   # what the list says of the XML; "" and 0 when it lists none
    changed: str                           # tijdstip_laatste_wijziging as given; "" when absent
    has_xml: bool; deleted: bool
    @property
    def fingerprint(self) -> str           # first 32 hex of sha256("<label>|<listed_sha512>|<listed_size>|<changed>|<xml or none>")
    @property
    def digest_usable(self) -> bool        # changed[:10] >= DIGESTS_FROM
@dataclass(frozen=True)
class Selection:
    status: str                    # "in_force" | "withdrawn" | "no_text"; in_force means only: the list has a text for that date
    version: Version | None        # the text to read, when in_force
    since: date | None             # when in_force: the first day of the run of days, around `on`, on which the list gives the same versions as on `on`
    until: date | None             # when in_force: the last day of that run, and never later than the day before work.ends (see the rules)
    others: tuple[Version, ...]    # other versions the list also gives for that date, when in_force
    last_day: date | None          # when withdrawn: the day before work.ends, when a visible version applies on that day; else None
    first_from: date | None; last_to: date | None   # when no_text or withdrawn: the span the visible versions cover, None when there are none
def parse_manifest(data: bytes) -> tuple[Work, list[Version]]
def select(work: Work, versions: list[Version], on: date, today: date) -> Selection
def current_and_future(work: Work, versions: list[Version], today: date) -> list[Version]
def pick(candidates: list[T]) -> T     # the one rule for several versions covering one date. T is anything with seen_from,
#   valid_from and label; it gets back what it gave
def read_span(versions: Iterable[Version], on: date) -> tuple[date, date]   # the first and last day of the longest unbroken run of days
#   around `on` on each of which the versions covering the day are the same ones as on `on`. It is given the visible versions and
#   does not use pick: with the same candidates, pick gives the same one.
def stored_span(v: Version, versions: list[Version], today: date) -> tuple[date, date] | None   # the days the store holds v for (Task 11):
#   read_span around today when v is the only visible version covering today; otherwise read_span around the first day after today
#   that v alone covers; None when there is no such day from today on. Like select it is given the list as parsed and looks at
#   every visible version, the past ones too.
```

Rules, each of which a real list in the fixtures needs:

- Only versions that are not deleted and whose view period contains `today` are considered ("visible").
- **Withdrawal is read from the regulation, not from its last version.** When `work.ends` is set and `on` is on or after it, the status is `withdrawn`, whatever the versions say: a withdrawn regulation's last version can be open-ended. `work.ends` is the day the withdrawal takes effect from, which is earlier than the day of the withdrawal when it works back; everything below that speaks of the end of a regulation uses `work.ends`.
- **The regulation's own dates are read in one place and said in one place.** `parse_manifest` reads every field of the table below; `cautions` and `facts` are the only code that turns them into sentences, and every result about a regulation carries them (Tasks 7 and 8 say where). No other code words a date of the regulation, except the three sentences about its end that depend on the versions (`withdrawn`, `no_text` and the "applies" line of Task 7).

  | Field of the list | Read as | Said by |
  |---|---|---|
  | `datum_inwerkingtreding` | `commenced` | `facts`: "It took effect on <commenced>." |
  | `datum_terugwerking_iwt` | `commenced_back_to` | `facts`, in the same sentence: "It took effect on <commenced>, with effect back to and including <commenced_back_to>." |
  | `datum_materiele_uitwerking` | `spent` | `cautions`: on or after that day, "NOTE: the official source records this regulation as materially spent (materieel uitgewerkt) since <spent>: according to the source it has no effect left from that day." The sentence says nothing else: whether the regulation is also withdrawn is said by the sentences about its end; before it, "The official source records this regulation as materially spent from <spent>." |
  | `datum_voorlopige_toepassing` | `provisional_from` | `facts`: "It is applied provisionally from <provisional_from>." |
  | `datum_intrekking` | `withdrawn` | the sentences about its end (Task 7), through `ends` |
  | `datum_terugwerking_int` | `works_back_to` | `facts`: "(Withdrawn on <withdrawn>, with effect back to and including <works_back_to>.)", and through `ends` |
  | `tijdstip_laatste_wijziging_wti` | `wti_changed` | not said; the build uses it (Task 11) |
  | `scope_terugwerking_iwt`, `scope_terugwerking_int` | `commenced_back_scope`, `works_back_scope` | the sentence of the date beside it: "back to and including <date>" for `tot-en-met`, "back to but not including <date>" for `tot`, and for any other value "back to <date> (scope as the list gives it: <value>)"; `ends` counts a `tot` date from the day after |
  | `datum_totstandkoming` | not read | the day a treaty was concluded: it says nothing about when it applies |
  | `tijdstip_wti_toegevoegd`, `wti_locatie` | not read | bookkeeping of the source; the address of the general facts is built from the identifier (Task 10) |

  `fields` keeps the names found, so that the first build over every regulation can show a name this table does not have (Task 13). A spent regulation is not ended: `select` is unchanged by `spent`, the text stays readable, and the caution travels with it. The two can both hold: 9 of the 65 spent regulations sampled are withdrawn as well, 8 of them later than the day they were spent.
- **A last day is stated only when a text supports it.** `last_day` is the day before `work.ends` when a visible version's validity contains that day, and `None` otherwise: a withdrawal that works back to the regulation's first day leaves no day on which it applied, and the day before is then a day before it existed.
- **The end shown is never later than a known withdrawal.** `since` and `until` are `read_span(visible versions, on)`, with `until` moved to the day before `work.ends` when that is earlier (`OPEN_END` when neither gives an end). `read_span` is the one place that knows for which days an answer holds when the list gives versions that overlap: the run of days around `on` on which the list gives the same versions as on `on`. What is said about `on` (this version, alone or chosen among others) is then true of every day of the span and is claimed for no other day. So a version with an open end is not shown as applying "to open" when another one also covers next month, whichever of the two `pick` would take then, and one that stands alone again afterwards is shown from that day, not from its listed start. Whoever prints when a version applies prints `since` and `until`, never the listed dates. No sampled list has overlapping visible versions (0 of 542), so this rule, like `pick`, is written without a real case; the first build counts them (Task 13). Whoever prints when a version applies prints `until`, never `valid_to`: an open-ended version of a regulation that is withdrawn next month does not apply "to open".
- Otherwise the visible versions whose validity contains `on` are the candidates. None: `no_text`. One: `in_force`. Several: `in_force` with `pick(candidates)` and the rest in `others`. `pick` takes the latest `seen_from`, then the latest `valid_from`, then the highest label. That is a fixed order, not a fact about which text applies: the list does not say, and two versions can become visible on the same day (`BWBR0047683` has two such, which do not overlap). No sampled list needed `pick`; it exists so that a list that does is read the same way every time, and the reader says that it chose and by what (Task 7).
- `no_text` says only that the list holds no text for that date. It is not "not in force": a list can start long after the regulation did, and a version can start before the regulation's commencement date. What the caller may add is the list's own facts (`work.commenced`, `work.withdrawn`, the span covered).
- `current_and_future` returns the visible versions with `valid_to >= today`, in order of `valid_from` then label; none when `work.ends` is set and not after `today`.
- `stored_span` gives the store its dates: a version is held for the days on which the list gives that version and no other. On a day that two versions cover, which one is read is a choice (`pick`), and the reader says so when it makes it (Task 7); a row in the store could not say so, and a store that keeps current and coming versions only could not even make the choice, since a version that is past can decide it. So the store holds no text for such a day: a read of it goes to the official source, or says the store has none. The days are worked out here, from the whole list, and the store keeps them and chooses nothing (Tasks 6 and 11).
- `fingerprint` says whether the list's entry for a version is the one seen before. It is the only thing compared between a stored version and a fresh list, and it includes whether the entry offers a text, so a text that appears or is taken away is never reused as unchanged (in the 1,379 sampled entries every one offers a text, with a digest and a size). `listed_sha512` is trusted as a digest of the served file only when `digest_usable` (Task 5).
- An expression without an `xml` manifestation is kept, with `has_xml` false.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_versions.py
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

def test_which_entries_carry_a_usable_digest():
    _, (a,) = v.parse_manifest(manifest([("2001-01-01_0", "2001-01-01", "9999-12-31", "2001-01-01", "9999-12-31", "false")]))
    usable = lambda stamp: dataclasses.replace(a, changed=stamp).digest_usable
    assert (usable("2020-07-01T00:00:00+02:00"), usable("2020-06-30T23:59:59+02:00"), usable("2017-10-20T10:00:00+02:00"), usable("")) == (True, False, False, False)

@pytest.mark.parametrize("data", [b"", b"<html>503</html>", b"<work label='BWBR0000001'><expression label='x'/>", b"<work/>",
                                  b"<work label='BWBR0000001'><metadata><datum_intrekking>soon</datum_intrekking></metadata></work>"])
def test_anything_else_is_a_manifest_error(data):
    with pytest.raises(v.ManifestError):
        v.parse_manifest(data)
```

- [ ] **Step 2: Run** — `python3 -m pytest tests/test_versions.py -q` — expected: FAIL, module missing.
- [ ] **Step 3: Implement `versions.py`.** A list with no `label` on its root, an expression without all four dates, or a date that does not parse raises `ManifestError`. A list without a work-level `datum_inwerkingtreding` gives `commenced=None`.
- [ ] **Step 4: Run** — expected: all pass.
- [ ] **Step 5: Commit** — `git commit -m "lawcore: version list parsing and selection"`.

### Task 3: Turning a version's XML into units (`lawcore/bwbxml.py`)

**Files:**
- Create: `plugins/law/server/lawcore/bwbxml.py`
- Create: `tests/fixtures/bw2_2026_excerpt.xml` (the real `toestand` of `BWBR0003045` at `2026-07-01_0`, cut down to Titeldeel 1 articles 1 to 3, one `vervallen` article, the `nogniet` article 44a, Titeldeel 7a article 335 and Titeldeel 8 article 336), `tests/fixtures/bw2_2012_excerpt.xml` (the same regulation at `2012-10-01_0`: Titeldeel 1 articles 1 to 3, Titeldeel 4 articles 129a and 166, Titeldeel 8 articles 335 and 336)
- Create, each a complete real text (in the official sample of 2026-12-16, kept outside the repository, under `survey/texts/`; the policy rule and the two whole texts of Book 2 that the excerpts are cut from are one folder up, as `<id>_<label>.xml`): `tests/fixtures/policy_rule.xml` (`BWBR0031268` at `2012-01-01_1`, 106,500 bytes), `enig_artikel.xml` (`BWBR0013300` at `2002-03-01_0`: a decree of one `enig-artikel`), `treaty_notes.xml` (`BWBV0005653` at `1959-12-15_0`: a treaty without articles), `modern_small.xml` (`BWBR0046971` at `2022-07-27_0`: its listed digest matches, Task 5), `formula_image.xml` (`BWBR0047048` at `2023-01-01_0`, 33,504 bytes: article 4 has its formula as an image), `starts_later.xml` (`BWBR0051873` at `2026-01-01_0`, 24,913 bytes, kept in `survey/texts-nested/` and not in `survey/texts/`; the only version, with an open end: of its eight provisions seven are `goed` and article Ia, stam 17624293, is `nogniet` and starts on 2027-01-01), `map_annex.xml` (`BWBR0020054` at `2006-09-01_0`, 32,280 bytes: an annex that is one image), `merged_cells_excerpt.xml` (`BWBR0047683` at `2026-01-01_0`, cut down to its annex 2, stam 16610743, whose table has cells covering several rows), `annex_divisions.xml` (`BWBR0027116` at `2016-11-02_0`, 69,215 bytes: an annex of seven headed divisions; the headings of five of them, 2a, 2b, 2c, 4 and 5, carry a footnote, numbered 1 to 5), `subtitle_excerpt.xml` (`BWBV0004033` at `2013-07-01_0`, cut down to its annexes II and IV, `/Verdrag/VerdragtekstII` and `/Verdrag/VerdragtekstIV`, whose headings have a subtitle; annex IV also holds the threshold written with a superscript), `treaty_not_in_force.xml` (`BWBV0003023` at `2008-02-05_0`, 110,337 bytes: 27 provisions, all `nogniet`; used in Tasks 6 and 7), `withdrawal_coming.xml` (`BWBR0049677` at `2024-05-08_0`, 32,111 bytes, its listed digest matches; used in Task 7), `spent.xml` (`BWBR0042998` at `2020-01-01_0`, 36,096 bytes, a regulation spent since 2022-01-01 whose article 5, stam 15301113, has status `goed`; its list entry is of the old kind, so its digest is not checked; used in Task 7)
- Test: `tests/test_bwbxml.py`, `tests/test_bwbxml_sample.py`

**Interfaces:**
- Produces:

```python
class ParseError(Exception): ...
ALWAYS_IDENTIFIED: frozenset[str]      # the 22 element names of Global Constraints ("Identity comes whole"); an element of one of them without a stam-id is refused
def standing(status: str, in_force_from: str, on: date) -> str     # what a provision is on a date, decided here and nowhere else:
#   "goed", "vervallen", "nogniet", or "started": the text marks it nogniet and gives a start (in_force_from) that is not after `on`
@dataclass(frozen=True)
class Unit:
    stam_id: str; path: str; kind: str      # kind: the element's name ("artikel", "tekst", "bijlage", "enig-artikel", "aanhef", ...)
    label: str; number: str; heading: str   # "Artikel 216", "216", "" ; for a policy rule's text: "3.1", "3.1", the division's title
    status: str; in_force_from: str         # as the file gives them; in_force_from is "" when it gives none; a unit whose element
    #                                         states no status is refused (ParseError), never given one
    text: str
    images: tuple[str, ...] = ()            # the file names of the images the provision contains, in order
    inside: str = ""                        # the stam_id of the unit it stands inside (rule 3 below); "" for all but quoted provisions
@dataclass(frozen=True)
class OutlineRow:
    path: str; depth: int; label: str; heading: str; stam_id: str | None   # stam_id set when the row is a unit
@dataclass(frozen=True)
class Parsed:
    bwb_id: str; version_date: str; title: str     # title: the citeertitel's text without its meta-data, else the intitule's, else ""
    units: list[Unit]; outline: list[OutlineRow]   # both in document order
def parse_toestand(data: bytes, *, bwb_id: str | None = None, version_date: str | None = None, label: str | None = None) -> Parsed
#   label (`YYYY-MM-DD_N`), when given: the root's own identifier `bwb-ng-vast-deel` must end in `/<bwb-id>/<YYYY-MM-DD>/<N>` for the
#   document's `bwb-id` and that label, else ParseError("another document"). All 320 sampled texts carry it in that form
#   (`http://wetten.overheid.nl/id/BWBR0031268/2012-01-01/1`). The date alone cannot tell two versions of one day apart, and 26 of 418
#   version lists have such a pair; whoever reads a text for a label passes the label.
def parser_revision() -> str                       # first 16 hex of the sha256 of this module's source file
```

**One rule for units, and no list of element names.** Content is whatever the rendering rule below writes something for: text, an image (`illustratie`), and the empty elements it writes a mark for (`omissie`, `nootref`). So an article whose whole body is an omission mark is a unit, with the text `[...]`; no sampled text has an `omissie` at all (0 in 323 texts). Every piece of content under `wetgeving` belongs to its nearest enclosing element that carries a `stam-id`. An element with a `stam-id` that ends up with content of its own is a unit, and its text is that content only: what sits in a nested element with a `stam-id` belongs to that one. So an annex that is one map is a unit. Left out of every unit: the `kop` of an element that has a `stam-id` (it is that element's heading), `meta-data`, and `intitule` and `citeertitel` (they are the title). Any other `kop` is content of the unit it stands in. **A provision inside a provision says so on both sides**; the rule is general because no real case was found to shape it on (Global Constraints). (1) Each element with a `stam-id` is looked at with its nearest ancestor that has one, the root aside, and with no other ancestor. It is a *part* of that ancestor when it is its direct child, or lies under the ancestor's `wettekst` or `vrije-tekst` child; otherwise it is *quoted* in it. An element with a `stam-id` is also a unit, without content of its own, when something quoted in it is a unit or has a unit below it (a quoted chapter is passed through to its articles). Book 2 is therefore no holder of article 1: the article's nearest such ancestor is its title, of which it is a part, and the title is a part of the book. So an article that consists of a quoted article keeps its own number, heading and place, and a chapter does not become a unit by having articles. (2) The outer unit's text carries, in place, one line for each unit whose nearest enclosing unit it is: `[a provision of its own stands here: stam <id>]`, so that what stood before and after is never read as one run. (3) Every unit that has an enclosing unit begins with the line `[this provision stands inside another one: stam <id>]`, so that a quoted article read by its number is never taken for the regulation's own. Both lines are part of the unit's text wherever it is shown, and `Unit.inside` carries the enclosing unit's `stam-id` for a search hit, which shows only a few words. The root `wetgeving` is no candidate in any of this: it has a `stam-id`, and it is never a unit, a holder or an enclosing unit, so the articles of an ordinary regulation, which lie under it through `regeling`, `wet-besluit` or `circulaire`, stand inside nothing (176 of the 203 sampled texts have that shape). Content with no enclosing `stam-id` is a `ParseError` ("text outside any provision"): the parser accounts for all of it or refuses the document. A document with no content gives no units, which is allowed.

Label, number and heading come from the unit's *heading element*: the unit itself when it has a `kop`, otherwise the nearest enclosing element that has one. `label` is that `kop`'s `label` and `nr` in document order ("Artikel 1", "Enig artikel", "Nr. I", "3.1"), else the heading element's `label` attribute, else the unit's kind. `number` is what a provision is looked up by: the text of `kop/nr` without any footnote (`noot`, `nootref`) inside it, else the label so found without its first word ("Artikel 166" gives "166"), else "". The label still shows the footnote. `heading` is the `kop`'s `titel` followed by each `subtitel`, joined with " — ", else "": nothing a `kop` holds is dropped. Label, number and heading are rendered by the rules for running text below (a footnote in a heading is written `[noot 1: ...]` there too). With no heading element they are the kind, "" and "". Whitespace is collapsed in all three.

Text rendering has one default and four exceptions, taken from the schema's split between running text and structure (Global Constraints).

- **Default: an element boundary separates.** Where any element starts or ends there is at least a space. Two pieces of text the file keeps apart are therefore never joined, whatever the element is called and whether or not this parser has seen its name before.
- Written through as they stand, with nothing added, because the schema makes them part of a sentence: `nadruk`, `ovl`, `unl`, `aanhaling`, `afk`, `cit`, `dfn`, `dossierref`, `extref`, `extref-groep`, `intref`, `intref-groep`, `indexterm`, `redactie`, `tekstcorrectie` (`THROUGH`, fifteen names).
- `sup` is written `^{...}` and `inf` `_{...}`: "10^{5}", "CO_{2}".
- A `noot` is written where it stands as `[noot <noot.nr>: <its text>]`, a `nootref` as `[noot <refid>]`, an `omissie` as `[...]`, each with a space on both sides.
- An `illustratie` is written as `[afbeelding <naam>]`, or `[afbeelding <naam>: <alt>]` when it has a description, on a line of its own, and its `naam` is added to the unit's `images`.
- **A heading inside a provision stays in its text.** The `kop` of an element without a `stam-id` (a division of an annex, a `model`, a quoted article) is written where it stands as a line of its own: its `label`, `nr`, `titel` and each `subtitel`, separated by spaces. When that element has a path it is a row of the outline as well.
- **A table keeps its columns.** Every row of a `tgroup` is written as exactly `cols` cells joined with ` | `. An `entry` stands in the column its `colname` names, or from `namest` to `nameend` (a `spanname` is looked up in the `spanspec`), or, when it names none, in the next free column; a `colspec` without a `colnum` has the number after the `colspec` before it (the first one is 1); with `morerows` it also covers that many rows below. The cell's text is written in its first position; a position it covers to the right is written `(as left)`, one it covers below `(as above)`; a position no entry covers is left empty. `thead`, `tbody` and `tfoot` are placed separately, in that order. When a table cannot be placed so (a column name that is not declared, two entries for one position, an entry outside the columns, a row span that runs past its section, an `entrytbl`, a `table` anywhere inside an `entry`), the unit says so in a line of its own, `[table: the positions of its cells could not be determined; they are listed row by row]`, and each row follows as its entries joined with ` | `. A table inside a cell is written into that cell's text like any other content, without lines or columns of its own, which is why the outer table then carries the warning: its inner columns are not kept. No sampled text has one (0 of 12,614 cells in 323 texts, and no `entrytbl`).

Lines: each `lid` starts a line with its `lidnr` and a full stop (none added when it ends in one); each `li` starts a line with its `li.nr`; each `al`, `tussenkop` and table row is a line. A `lidnr` or `li.nr` stays on the line of the text it numbers. Inside a table cell and inside a `noot` nothing starts a line. Runs of whitespace collapse to one space, empty lines are dropped, lines are joined with `\n`. A prototype of these rules (kept outside the repository) rendered the 203 real texts with no text lost, nothing joined across an element boundary, every one of their 182 tables placed and every one of the 817 inner headings in its provision's text. It is evidence that the rules fit the real texts, not their definition: it leaves out what no real text needed (`spanname`, the warning for an `entrytbl` or a table inside a cell, the refusals), and where it and this task differ, this task is what gets built.

The outline lists, in document order, every element with a `bwb-ng-variabel-deel` that has a `kop` or is a unit; `depth` is its nesting among such elements; label and heading by the rule above, applied to the row's own element.

**What a provision is on a date.** A text can mark a provision `nogniet`, give the day it starts (`inwerking`), and remain the text in force past that day until the official source publishes the next one: in five of the sampled current texts, 31 identified elements start on 2027-01-01 or 2027-01-11 in a version with an open end: 27 provisions, and 4 `paragraaf` headings that have no text of their own and so are no units. Asked about a day on or after that start, such a provision is not "not yet in force", and the text does not show it as in force either. `standing` gives it a fourth value, `started`, and everything that selects or words by status does so through `standing` for the date asked: the store's search and `nothing_in_force` (Task 6), the reader's note and counts (Task 7), the marks on a hit (Task 8). A `started` provision is found by ordinary search and is always shown with both facts, the mark and the start, never with a conclusion drawn from them.

`parse_toestand` raises `ParseError` for: identity that does not come whole (Global Constraints), which is an element under `wetgeving` with a `stam-id` and no `bwb-ng-variabel-deel` ("provision without a path"), a unit whose element has no `status` attribute ("provision without a status"), an element without a `stam-id` whose `status` is `goed`, `nogniet` or `vervallen` ("status without an identity"), an element without a `stam-id` whose name is in `ALWAYS_IDENTIFIED` ("provision without an identity", looked at before the status), or an element with a `stam-id` whose status differs from that of its nearest ancestor with a `stam-id` when that ancestor's is `nogniet` or `vervallen` ("status contradicts the part it stands in"); bytes that are not well-formed XML to their end; a root that is not `toestand`; a missing `bwb-id` or `inwerkingtreding`; no `wetgeving` child; and, when the caller says what it asked for, a `bwb-id` or an `inwerkingtreding` that is not that ("another document"). `version_date` is the date in the version's label.

As decided by the operator on 2026-12-18 after the first trial over every law, an identified provision keeps its own status and each such contradiction increments `Parsed.status_conflicts`, because the Waterschapswet places working articles in a `vervallen` paragraph.
As decided by the operator on 2026-12-18 after the first trial over every law, an `ALWAYS_IDENTIFIED` element without a `stam-id` contributes its text in document order to its nearest identified ancestor below `wetgeving` and is still refused without one, because BW Boek 1 includes an unnumbered note in an afdeling and the Awb includes articles without identities in an annex.
As decided by the operator on 2026-12-18 after the full build refused five circulars, a `kop` on an unidentified part outside any provision counts as no text of its own and passes no heading to the units below it, while any other loose text is still refused.

`parser_revision()` changes whenever this file changes. A store records which parser wrote it (Task 4), and a build made with another one reads every text again (Tasks 11 and 12), so there is no number to remember to raise.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_bwbxml.py
from pathlib import Path
import dataclasses, hashlib, re, pytest
from lawcore import bwbxml as x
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
    with pytest.raises(x.ParseError, match="provision without an identity"):       # it would be served as text of the chapter, and "article 1" not found
        x.parse_toestand(bare)
    assert "artikel" in x.ALWAYS_IDENTIFIED and len(x.ALWAYS_IDENTIFIED) == 22 and not {"divisie", "tekst"} & x.ALWAYS_IDENTIFIED
    for outer, inner in (("nogniet", "goed"), ("vervallen", "goed"), ("nogniet", "vervallen")):
        with pytest.raises(x.ParseError, match="contradicts the part it stands in"):
            x.parse_toestand(chapter(outer, inner))
    for outer, inner in (("goed", "nogniet"), ("goed", "vervallen"), ("nogniet", "nogniet")):       # all three occur in the real texts
        assert [u.status for u in x.parse_toestand(chapter(outer, inner)).units] == [inner]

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

# tests/helpers.py   (written without bwbxml: it is the second reading the accounting compares with)
FILLER = r"\(as (?:above|left)\)"       # the cell the renderer writes where a cell above or to the left reaches; it goes with one separator
ADDED = (r"\[afbeelding [^\]]+\]|\[table: [^\]]+\]|" + FILLER + r"[^\S\n]*\|[^\S\n]*|[^\S\n]*\|[^\S\n]*" + FILLER + "|" + FILLER +
         r"|\[a provision of its own stands here: stam \d+\]|\[this provision stands inside another one: stam \d+\]")      # what the renderer writes on its own
def squeezed(s):
    """s without its whitespace, and the places in it where whitespace stood."""
    out, cuts, k = [], set(), 0
    for part in re.split(r"(\s+)", s.strip()):
        if part.isspace(): cuts.add(k)
        else: out.append(part); k += len(part)
    return "".join(out), cuts
def keeps(got, want):
    """True when got holds, in order, every character of want and has whitespace wherever want has it."""
    (g, g_cuts), (w, w_cuts) = squeezed(got), squeezed(want)
    return g == w and w_cuts <= g_cuts                   # a rendering may add whitespace (lines, cells); it may not lose any
def unaccounted(p, path):
    """The stam-ids whose text in p does not keep the text the file at path holds for them."""
    source = own_text_by_stam(path); units = {u.stam_id: u.text for u in p.units}
    return sorted(k for k in set(source) | set(units) if not keeps(re.sub(ADDED, "", units.get(k, "")), source.get(k, "")))
def misplaced(text, rows):
    """How many of the rows, taken in order, have no line of their own in text that holds each of their cells in the column that cell names."""
    lines = [[c.strip() for c in line.split("|")] for line in text.splitlines()]; start = missing = 0
    for cols, cells in rows:             # each row takes the first fitting line after the one the row before it took
        fit = next((n for n in range(start, len(lines)) if len(lines[n]) == cols
                    and all(keeps(re.sub(r"\[afbeelding [^\]]+\]", "", lines[n][i]), want) for i, want in cells.items())), None)
        if fit is None: missing += 1
        else: start = fit + 1
    return missing
def misread(p, path):
    """Everything p gives differently from a second reading of the file at path, as (what, stam-id or path) pairs."""
    units = {u.stam_id: u for u in p.units}; rows = {r.path: r for r in p.outline}; images = images_by_stam(path)
    held = lambda r, kop: keeps(r.label + " " + r.heading, kop) or keeps(r.heading, kop)      # the second when the label is not from the kop
    source = elements(path); known = {k: rest for k, *rest in source}
    out = [("order", "")] if [u.stam_id for u in p.units] != [k for k, *_ in source if k in units] else []      # the units stand in the order of the file
    out += [("identity", u.stam_id) for u in p.units if known.get(u.stam_id) != [u.path, u.kind, u.status, u.in_force_from]]
    out += [("text", k) for k in unaccounted(p, path)]
    out += [("heading", k) for k, kop in kop_texts(path).items() if not held(rows[k], kop)]
    for k, (kop, nr) in heading_by_stam(path).items():           # every unit against the kop it takes its heading from, its own or an enclosing one
        if k in units and not held(units[k], kop): out.append(("heading", k))
        if k in units and nr is not None and units[k].number != nr: out.append(("number", k))
    for k in sorted(set(units) | set(images)):
        got = units[k].images if k in units else (); named = tuple(re.findall(r"\[afbeelding ([^\]:]+)", units[k].text)) if k in units else ()
        if not got == named == images.get(k, ()): out.append(("images", k))
    out += [("table", k) for k, named_rows in cells_by_stam(path).items() if misplaced(units[k].text if k in units else "", named_rows)]
    return out
#   own_text_by_stam(path): for each element under wetgeving that has a stam-id (the root, intitule and citeertitel aside), the text it
#   holds in document order outside nested elements with a stam-id, leaving out meta-data and its own kop, with the seven things the
#   rendering rule writes inside a line written as that rule states them: a lidnr gets a full stop when it does not end in one, sup is
#   "^{...}", inf "_{...}", a noot "[noot <noot.nr>: <its text>]", a nootref "[noot <refid>]", an omissie "[...]", and " | " stands
#   between two entry elements of one row. Inside those forms the text is stripped, as the rule writes it ("^{2}", "[noot 1: Zie"), and
#   all other whitespace of the source is left where it is. A "|" of the source text itself is a character like any other.
#   kop_texts(path): for each element that has a kop and a path, its path and the kop's text in document order, with the same in-line
#   forms and " — " before each subtitel.
#   elements(path): for each element under wetgeving that has a stam-id, in document order, the tuple (stam-id, its
#   bwb-ng-variabel-deel, its name, its status attribute, its inwerking attribute or "").
#   heading_by_stam(path): for each element with a stam-id that has a kop or stands under an element that has one, its stam-id and two
#   things of the kop of the nearest such element, itself first: the kop's text as kop_texts gives it, and the text of its nr without
#   any noot or nootref inside it, whitespace collapsed (None when that kop has no nr).
#   cells_by_stam(path): for each element with a stam-id that holds a table outside nested elements with a stam-id, its stam-id and, for
#   each row of the two kinds below, the pair (the cols attribute of its tgroup, {position, from 0: the text expected there} with every
#   position from 0 to cols - 1 in it). A column's position is its number less one: the colnum of its colspec, or one more than the
#   colspec before it (the first is 1).
#   - A row in which every entry names a declared column (colname, else namest): the entry's text, with the same in-line forms, at
#     that column's position; "(as left)" at each further position up to its nameend; in each of the next n rows of the same thead,
#     tbody or tfoot, when the entry has morerows="n", "(as above)" at every position it holds, its own and those it covers to the
#     right; "" at a position that nothing holds or covers.
#   - A row in which no entry names a column or a span (no colname, namest, nameend or spanname, and no morerows above 0), that has
#     exactly cols entries and that no row above it reaches: the entries' texts in document order.
#   A row of any other kind is left out (none of the 3,560 rows in the 323 sampled texts is; 3,431 are of the first kind, 129 of the
#   second), and so is a row whose expected texts are all empty (52). It places nothing by a rule of its own beyond the column numbers.
#   images_by_stam(path): for each element with a stam-id that holds an illustratie outside nested elements with a stam-id and outside
#   meta-data, its stam-id and the tuple of their naam attributes in document order.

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
```

- [ ] **Step 2: Run** — expected: FAIL, module missing.
- [ ] **Step 3: Implement `bwbxml.py`.**
- [ ] **Step 4: Run** — expected: all pass, one skipped.
- [ ] **Step 5: Run it over the real sample** — set `CASA_LAW_SAMPLE` to the directory of 200 texts in the official sample of 2026-12-16, kept outside the repository, and run `python3 -m pytest tests/test_bwbxml_sample.py -q` — expected: 1 passed, over 200 files. A file that fails is a finding about the parser or about the facts in Global Constraints: fix the one that is wrong before going on.
- [ ] **Step 6: Commit** — `git commit -m "lawcore: units and outline from a version's XML"`.

### Task 4: The store's schema, writer and checker (`lawcore/schema.py`)

**Files:**
- Create: `plugins/law/server/lawcore/schema.py`, `tests/helpers.py` (`build_store(tmp_path, ...) -> Path`, `a_version(label, **overrides) -> Version`, the parsed fixtures)
- Test: `tests/test_schema.py`

**Interfaces:**
- Consumes: `Version` (Task 2), `Parsed`, `Unit`, `parser_revision` (Task 3).
- Produces:

```python
SCHEMA_VERSION = 1
class StoreError(Exception): ...        # the file was read and is not a sound store of this schema
class StoreNewer(Exception): ...        # the file is a store of a later schema: a newer specialist's, never this one's to replace
class StoreUnreadable(Exception): ...   # the file could not be read (an OSError, or SQLite's I/O or cannot-open error): no verdict on it
VersionRow = tuple[str, str, str, str, str]      # (bwb_id, label, valid_from, valid_to, fingerprint), dates as YYYY-MM-DD
@dataclass(frozen=True)
class StoreInfo:
    schema_version: int; snapshot_date: str; built_at: str    # built_at: UTC, "YYYY-MM-DDTHH:MM:SSZ"; it identifies a store
    parser_revision: str
    regulations: int; versions: int; units: int
def create_store(path: Path) -> sqlite3.Connection
def put_regulation(conn, *, bwb_id: str, title: str, kind: str, authority: str,
                   abbreviations: list[str], other_titles: list[str], areas: list[str],
                   ended_on: str | None, wti_changed: str = "", spent_on: str = "") -> None     # replaces the row; spent_on: Work.spent; ended_on: its last day in force, when the
#   list of regulations gives an end: past, or still to come; wti_changed: the stamp of the general facts the authority and areas were read at
def put_version(conn, *, bwb_id: str, version: Version, parsed: Parsed | None, text_sha512: str) -> int
#   writes the version row (dates, seen_from, fingerprint, text_sha512) and replaces the units and outline of (bwb_id, label);
#   returns the number of units written. parsed=None with text_sha512="" records a version the source offers no text for.
def refresh_version(conn, *, bwb_id: str, version: Version) -> int
#   rewrites the dates of a stored version and keeps its units and text_sha512. StoreError unless the stored fingerprint
#   equals version.fingerprint. Returns the number of its stored units.
def drop_versions(conn, bwb_id: str, keep_labels: set[str]) -> None
def version_rows(conn, bwb_ids: Iterable[str] | None = None) -> set[VersionRow]
def finalize(conn, *, snapshot_date: str, inventory_date: str, built_at: str, parser_revision: str) -> StoreInfo   # rebuilds the search index, writes meta
def check_store(path: Path, *, index: bool = False) -> StoreInfo           # raises StoreError, StoreNewer or StoreUnreadable
def identity(path: Path) -> tuple[int, str, str] | None    # (schema_version, snapshot_date, built_at) from meta alone, whatever the schema;
#   None when the file has no meta table holding the three (not a store, or one too damaged to say what it is). Raises StoreUnreadable.
```

Tables: `meta(key, value)`; `regulation(bwb_id PRIMARY KEY, title, kind, authority, abbreviations, other_titles, areas, ended_on, wti_changed, spent_on DEFAULT '')`; `version(bwb_id, label, valid_from, valid_to, seen_from, fingerprint, text_sha512, PRIMARY KEY(bwb_id, label))`; `unit(id INTEGER PRIMARY KEY, bwb_id, label, stam_id, path, kind, unit_label, number, heading, status, in_force_from, seq, text, images DEFAULT '', inside DEFAULT '')`; `outline(bwb_id, label, seq, path, depth, row_label, heading, stam_id)`; `unit_fts` (FTS5, external content on `unit`, columns `text`, `heading`, `unit_label`, tokenizer `unicode61 remove_diacritics 2`); `regulation_fts` (FTS5 over `title`, `abbreviations`, `other_titles`). `finalize` leaves the file in rollback-journal mode. `meta` holds `schema_version`, `snapshot_date`, `built_at`, `inventory_date`, `parser_revision` and the three counts.

`fingerprint` is the list entry the version was written from (Task 2); `text_sha512` is the sha512 of the XML its units were parsed from, empty for a version without text. A unit's `images` holds its image names joined by a space; `inside` is `Unit.inside`. `built_at` is the time the build run started: it identifies a store, and it orders two stores, also two of the same day. There is no identifier computed from the content: what a download must be is fixed by the sha256 of the file in the published manifest.

`check_store` verifies on a read-only connection, in this order: SQLite magic bytes; `meta` can be read and holds a `schema_version`, where a later one than `SCHEMA_VERSION` raises `StoreNewer` (before anything else is looked at: a newer store may have other tables and is not damaged) and any other value but `SCHEMA_VERSION` is a `StoreError`; every table and column above exists; both search tables are FTS virtual tables; `built_at`, `snapshot_date` and `parser_revision` are present; the counts in `meta` equal `COUNT(*)` of their tables; `unit_fts_docsize` has as many rows as `unit` and `regulation_fts_docsize` as many as `regulation`; every unit and outline row belongs to a version row and every version row to a regulation row; a version with an empty `text_sha512` has no units; no two version rows of one regulation share a day ("share a day" in the error). With `index=True` it then opens the file for writing and runs the FTS5 integrity check with `rank` 1 on both search tables, and the file's bytes must be the same afterwards. `index=True` is for a file that is not the installed one: the build's result before packaging, and a downloaded snapshot in the installer's temporary directory. The installed store is only ever checked read-only.

A version without units is not damage. Two versions of one regulation that share a day are: the build writes each version with the days on which the official list gives it and no other (`stored_span`, Tasks 2 and 11), so the store never has to choose between two. The column `seen_from` is the list's record of when the text was published; nothing in the store decides by it.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_schema.py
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
```

- [ ] **Step 2: Run** — expected: FAIL.
- [ ] **Step 3: Implement `schema.py` and `tests/helpers.py`.** `a_version(label, **overrides)` gives a `Version` valid from the label's date with an open end, seen from that date, `listed_sha512` `"ab" * 64`, `listed_size` 10, `changed` `"2024-01-01T00:00:00+01:00"`, with XML, not deleted. `build_store` writes the two fixture regulations (`BWBR0003045` at `2026-07-01_0` from `bw2_2026_excerpt.xml`, with the abbreviations BW, BW Boek 2, BW2 and the other title "Nieuw Burgerlijk Wetboek Boek 2"; `BWBR0031268` at `2012-01-01_1` from `policy_rule.xml`, with an open end, which is the fixture's invention: the real rule was withdrawn in 2014), each version through `a_version`, and calls `finalize` with `built_at` at 03:00:00Z of the snapshot date unless given and the real `parser_revision()`. With `extra_future_version` it writes the same parsed fixture under a second label starting on that date and ends the first label the day before; with `extra_version_without_text` it adds a version row for that label with no text; with `nested` it adds `BWBR0000021` ("Regeling tegemoetkoming") from a constructed text, since no real text has the construct: `artikel` stam 2, number 1, heading "Uitsluitend voor minderjarigen", whose only content is a `binnenwet` holding `artikel` stam 3, number 1, of four `lid`, the first three of forty words each and the last "De vrijstelling bedraagt 500 euro."
- [ ] **Step 4: Run** — expected: all pass.
- [ ] **Step 5: Commit** — `git commit -m "lawcore: store schema, writer and checker"`.

### Task 5: Reading from the official repository (`lawcore/official.py`)

**Files:**
- Create: `plugins/law/server/lawcore/official.py`
- Test: `tests/test_official.py`, `tests/test_network_points.py`

**Interfaces:**
- Consumes: `Version`, `parse_manifest` (Task 2); the fixtures `policy_rule.xml`, `modern_small.xml` (Task 3) and their version lists (Task 2).
- Produces:

```python
HOST = "repository.officiele-overheidspublicaties.nl"
MAX_MANIFEST_BYTES = 8 * 1024 * 1024; MAX_VERSION_BYTES = 64 * 1024 * 1024
MANIFEST_TIMEOUT_S = 20.0; VERSION_TIMEOUT_S = 60.0
class OfficialError(Exception): ...
@dataclass(frozen=True)
class Text:
    data: bytes; sha512: str        # sha512 of data
    digest_checked: bool            # the list's digest described these bytes
def manifest_url(bwb_id: str) -> str             # ValueError unless bwb_id matches ^BWB[A-Z]\d{1,7}$
def version_url(bwb_id: str, label: str) -> str  # ValueError unless label matches ^\d{4}-\d{2}-\d{2}_\d{1,2}$
def accept(data: bytes, version: Version) -> Text   # the one rule for a fetched text; the builder uses it too (Task 10)
def fetch_manifest(bwb_id: str) -> bytes
def fetch_version(bwb_id: str, version: Version) -> Text   # OfficialError when not version.has_xml
def _urlopen(request, timeout)                    # the single network point of this module; tests replace it
```

`accept`: when the sha512 of `data` equals `version.listed_sha512`, `digest_checked` is true. When it differs and `version.digest_usable`, `OfficialError("digest ...")`: for an entry the source changed since 2020-07-01 the digest must match. When it differs and the entry is older, the text is accepted with `digest_checked` false: the list's digest describes another form of the file (Global Constraints), so for these texts what stands between the source and the store is https, a body exactly as long as its `Content-Length`, and `parse_toestand` with the identifier and version date asked for (Task 3), which refuses a document that is not whole or not that one. Every caller parses what `accept` returns that way.

Redirects are not followed. A status other than 200, a body over the cap, a body whose length is not its `Content-Length` when the response gives one, a timeout, a connection error or a refused digest raises `OfficialError`. The overall time of a call is bounded by its timeout, checked per chunk, not only per socket read.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_official.py
@pytest.mark.parametrize("bad", ["", "bwbr0003045", "BWBR00030456", "BWBR", "BWBR0003045/../x", "Voorbeeld Holding", "2025-03-01", "BWBR0003045?x=1"])
def test_only_a_regulation_id_makes_a_manifest_url(bad):
    with pytest.raises(ValueError):
        o.manifest_url(bad)

@pytest.mark.parametrize("bad", ["2025-03-01", "2025-01-01_0/../..", "latest", "2025-01-01_0?d=2025-03-01", ""])
def test_only_a_version_label_makes_a_version_url(bad):
    with pytest.raises(ValueError):
        o.version_url("BWBR0003045", bad)

def test_urls():
    assert o.manifest_url("BWBW5113").endswith("/bwb/BWBW5113/manifest.xml")       # a real identifier with four digits
    assert o.manifest_url("BWBR0003045") == "https://repository.officiele-overheidspublicaties.nl/bwb/BWBR0003045/manifest.xml"
    assert o.version_url("BWBR0003045", "2026-07-01_0") == ("https://repository.officiele-overheidspublicaties.nl/bwb/"
        "BWBR0003045/2026-07-01_0/xml/BWBR0003045_2026-07-01_0.xml")

def listed(manifest_name, label):
    _, vs = versions.parse_manifest((FIX / manifest_name).read_bytes())
    return next(x for x in vs if x.label == label)

def test_a_recent_real_text_hashes_to_its_listed_digest():
    data = (FIX / "modern_small.xml").read_bytes(); v = listed("manifest_modern_small.xml", "2022-07-27_0")
    assert (len(data), v.listed_size, v.digest_usable) == (10201, 10201, True)
    t = o.accept(data, v); assert t.digest_checked is True and t.sha512 == v.listed_sha512 == hashlib.sha512(data).hexdigest()
    with pytest.raises(o.OfficialError, match="digest"):
        o.accept(data + b" ", v)                          # one byte more: refused

def test_an_old_real_text_does_not_hash_to_its_listed_digest_and_is_accepted_unchecked():
    data = (FIX / "policy_rule.xml").read_bytes(); v = listed("manifest_retroactive.xml", "2012-01-01_1")
    assert (len(data), v.listed_size, v.digest_usable) == (106500, 10090, False)
    t = o.accept(data, v); assert t.digest_checked is False and t.sha512 == hashlib.sha512(data).hexdigest() != v.listed_sha512
    assert bwbxml.parse_toestand(t.data, bwb_id="BWBR0031268", version_date="2012-01-01").units      # the check that remains

def test_fetch_version_applies_the_same_rule(monkeypatch):
    body = (FIX / "modern_small.xml").read_bytes(); v = listed("manifest_modern_small.xml", "2022-07-27_0")
    monkeypatch.setattr(o, "_urlopen", fake_response(200, body))
    assert o.fetch_version("BWBR0046971", v).digest_checked is True
    monkeypatch.setattr(o, "_urlopen", fake_response(200, body[:-1] + b"?"))
    with pytest.raises(o.OfficialError, match="digest"):
        o.fetch_version("BWBR0046971", v)

def test_a_body_that_is_not_as_long_as_announced_is_refused(monkeypatch):
    body = (FIX / "policy_rule.xml").read_bytes(); v = listed("manifest_retroactive.xml", "2012-01-01_1")
    monkeypatch.setattr(o, "_urlopen", fake_response(200, body[:50000], content_length=len(body)))
    with pytest.raises(o.OfficialError, match="length"):
        o.fetch_version("BWBR0031268", v)

def test_a_version_without_xml_is_not_fetched(monkeypatch):
    monkeypatch.setattr(o, "_urlopen", raising(AssertionError("no request expected")))
    with pytest.raises(o.OfficialError, match="no text"):
        o.fetch_version("BWBR0003045", a_version("2026-07-01_0", has_xml=False, listed_sha512="", listed_size=0))

@pytest.mark.parametrize("response", [fake_response(503, b"<html>"), fake_response(200, b"x" * (8 * 1024 * 1024 + 1)),
                                      raising(TimeoutError()), raising(OSError("no route")), slow_response(seconds=30)])
def test_failures_are_official_errors_within_the_timeout(monkeypatch, response):
    monkeypatch.setattr(o, "_urlopen", response); monkeypatch.setattr(o, "MANIFEST_TIMEOUT_S", 0.2)
    t = time.monotonic()
    with pytest.raises(o.OfficialError):
        o.fetch_manifest("BWBR0003045")
    assert time.monotonic() - t < 2

# tests/test_network_points.py
def test_only_two_modules_can_open_a_connection():
    server = ROOT / "plugins/law/server"
    users = sorted(p.relative_to(server).as_posix() for p in server.rglob("*.py")
                   if re.search(r"\b(urllib|http\.client|socket|ssl|ftplib|smtplib)\b", p.read_text()))
    assert users == ["install.py", "lawcore/official.py"]
```

`test_network_points` fails until `install.py` exists (Task 9); until then mark it `xfail(strict=True)` with that reason, and remove the mark in Task 9.

- [ ] **Step 2: Run** — expected: FAIL.
- [ ] **Step 3: Implement `official.py`.**
- [ ] **Step 4: Run** — expected: pass, one xfail.
- [ ] **Step 5: Commit** — `git commit -m "lawcore: the only reader of the official repository"`.

### Task 6: Read-only queries on the store (`store.py`)

**Files:**
- Create: `plugins/law/server/store.py`
- Test: `tests/test_store.py`

**Interfaces:**
- Consumes: `check_store`, `StoreInfo`, tables (Task 4); `Unit`, `OutlineRow` (Task 3).
- Produces:

```python
STORE_NAME = "law.sqlite"
@dataclass(frozen=True)
class Hit:
    bwb_id: str; title: str; label: str; valid_from: date; valid_to: date
    stam_id: str; unit_label: str; heading: str; status: str; snippet: str
    in_force_from: str            # as the unit has it: with status, what bwbxml.standing needs to word the hit for the date searched
    images: int                   # how many images the provision contains: its text is incomplete without them
    inside: str                   # the stam_id of the provision it stands inside, "" for all but quoted provisions
    spent_on: date | None         # the regulation's: materially spent from that day (Task 2), None when the list gave none
@dataclass(frozen=True)
class RegRow:
    bwb_id: str; title: str; kind: str; authority: str; abbreviations: list[str]; ended_on: date | None; spent_on: date | None
@dataclass(frozen=True)
class StoredVersion:
    label: str; valid_from: date; valid_to: date; seen_from: date; fingerprint: str; text_sha512: str
class Store:
    info: StoreInfo                                   # read on the same connection as every query
    def __init__(self, path: Path)                    # opens file:...?mode=ro
    def search(self, query: str, *, on: date, kind: str | None = None, authority: str | None = None,
               upcoming: bool = False, limit: int = 8) -> list[Hit]
    def find_regulations(self, name: str, *, kind: str | None = None, authority: str | None = None, limit: int = 5) -> list[RegRow]
    def regulation(self, bwb_id: str) -> RegRow | None
    def nothing_in_force(self, bwb_id: str, on: date) -> bool   # the version version_on gives for on has provisions and none is goed or started on `on`
    def versions(self, bwb_id: str) -> list[StoredVersion]                 # ordered by valid_from
    def version_on(self, bwb_id: str, on: date) -> StoredVersion | None    # the stored version whose days contain on; there is at most one (Task 4)
    def units(self, bwb_id: str, label: str, *, number: str | None = None, stam_id: str | None = None) -> list[Unit]   # in document order
    def units_between(self, bwb_id: str, label: str, first_stam_id: str, last_stam_id: str) -> list[Unit]
    def outline(self, bwb_id: str, label: str) -> list[OutlineRow]
def data_dir() -> Path                 # $CLAUDE_PLUGIN_DATA, else plugins/law/data
def current() -> Store | None          # None when no store is installed; opening one can raise StoreError, StoreNewer, StoreUnreadable
def reset() -> None                    # forget the open store; the next current() reopens
```

`current()` stats the installed file on every call and keeps the open `Store` only while the file's identity (inode, size, modification time in nanoseconds) is the one it opened; otherwise it lets go of it and opens the file that is there now (it does not close the old one: a call that holds it finishes on it, and the connection ends with the last reference). A plugin server runs once per agent session, so an install made by one process reaches the others at their next tool call. A tool call takes `current()` once and uses that one `Store` for its data and its source line. Opening a store reads `meta` and wants `schema_version` to be `SCHEMA_VERSION`: a later one raises `StoreNewer`, any other value `StoreError`; the server turns each into a plain answer (Task 8).

`search` without `upcoming` returns the units of the version that `version_on` gives for `on` whose standing on `on` is `goed` or `started` (`bwbxml.standing`, Task 3: the store selects by text and version and lets that function decide, here and in `nothing_in_force`). With `upcoming=True` it returns what is not yet in force on `on`: units of versions that start after `on`, and units of the version that applies on `on` whose standing is `nogniet`. Units with status `vervallen` are never hits. Each whitespace-separated term is quoted for the index, double quotes removed, a trailing `*` kept as a prefix match; a query with no usable term returns no hits. An index error is not a result: every term is quoted, so the index can only fail when the file is damaged, and `search` and `find_regulations` then raise `StoreError` ("the search index of the installed store cannot be read"), never an empty list. The server answers it as it answers a damaged store (Task 8), and `setup_law` replaces such a store (Task 9). `find_regulations` applies `kind` and `authority` in its query, before the limit. A regulation whose `ended_on` lies before `on` has nothing in force on `on`: `search` returns none of its units and `version_on` returns None, whatever its stored versions say (a withdrawal still to come leaves an open-ended version in the store). For the same reason every `valid_to` this module gives out (in a `Hit`, a `StoredVersion`) is the stored end or the regulation's `ended_on`, whichever is earlier: nothing that reads the store shows a version applying past the regulation's last day. And a stored version that starts after `ended_on` is given out by nothing: not by `search` with `upcoming`, not by `version_on`, and `versions` leaves it out (the two official sources can differ, Task 11, and then the regulation's own list may still carry a version beyond the end the other source gives). **The store does not choose between versions.** The build works the days out from the regulation's whole list and writes each version with the days on which the list gives that version and no other (`stored_span`, Tasks 2 and 11); `check_store` refuses a store in which two versions of a regulation share a day (Task 4). So `version_on` finds at most one row, `versions` gives the rows as they are, `search` with `upcoming` announces the rows that start after `on` with their own dates, and a day that no row covers is a day for which the store holds no text. That includes a day on which the official list gives two versions: the text for it is read from the official source, where the reader can say that it chose (Task 7), and never from the store, where a hit or an unverified read could not.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_store.py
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
    with pytest.raises(schema.StoreError):       # met when the index is asked or already when the store is opened, depending on the SQLite at hand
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
```

- [ ] **Step 2: Run** — expected: FAIL.
- [ ] **Step 3: Implement `store.py`.** `build_store` gains `alike` (extra regulations given as identifier, title and kind, each with one version of `modern_small.xml`), `own_versions` (versions written for `BWBR0003045` in place of its own), `schema_version` (written into `meta` as given), `changed` (the stamp of every list entry, passed to `a_version`), `ended_on` (identifier to last day), `spent_on` (identifier to the day it is spent from), `treaty` and `treaty_takes_effect` (add `BWBV0003023` from its fixture) and `formula` (adds `BWBR0047048`), `starts_later` (adds `BWBR0051873` from its fixture), `lone_start` (adds `BWBR0000022`, "Regeling later begin", from a constructed text, one version `2026-01-01_0` with an open end: its only provision is article 1, stam 2, path `/Artikel1`, `nogniet`, `inwerking="2027-01-01"`, "De regeling begint later.").
- [ ] **Step 4: Run** — expected: all pass.
- [ ] **Step 5: Commit** — `git commit -m "law plugin: read-only store queries"`.

### Task 7: Reading an article on a date (`read.py`)

**Files:**
- Create: `plugins/law/server/read.py`
- Test: `tests/test_read.py`

**Interfaces:**
- Consumes: `official.fetch_manifest`, `official.fetch_version`, `OfficialError` (Task 5); `versions.parse_manifest`, `select` (Task 2); `bwbxml.parse_toestand` (Task 3); `Store` (Task 6).
- Produces:

```python
MAX_TEXT_CHARS = 12000; MAX_RANGE_UNITS = 25
def get_article(store: Store | None, *, regulation: str, article: str | None, stam_id: str | None,
                through: str | None = None, on: date, today: date, now: datetime,
                offset: int = 0, same: str | None = None) -> str
def get_regulation(store: Store | None, *, regulation: str, on: date, today: date, now: datetime,
                   part: str | None = None, after: str | None = None, same: str | None = None) -> str
```

Both return the text shown to the model, without the store's source line (Task 8 adds it). The steps of `get_article`, in order:

1. `regulation` must be an identifier in the form of Task 5; anything else returns "give the regulation's identifier; find it with search_law". `get_article` also needs exactly one of `article` and `stam_id`.
2. Fetch and parse the version list (`Work` and its versions). In every message below, `<title>` is the store's title when the store has the regulation, else the title of the version parsed in this call when there is one, else the identifier itself.
3. **Verified path** (the list was read). `select(work, versions, on, today)`:
   - `withdrawn`: "<title> was withdrawn with effect from <work.ends>" followed by "; its last day was <last_day>" when the selection gives one, else "; the last text the official list holds of it ends on <last_to>" when it lists a visible version, else "; the official list holds no text of it", then ". Nothing of it applies on <on>.", then the lines of `facts(work, on)` (Task 2), which carry the day of a withdrawal that works back: "(Withdrawn on <work.withdrawn>, with effect back to and including <work.works_back_to>.)" The date is the regulation's own, so a withdrawn regulation whose last listed version is still open-ended is not read as in force.
   - `no_text`: "the official source has no text of <title> for <on>. The versions it lists cover <first_from> to <last_to or "open">." (or "It lists no version." when there is none), then only what the list itself says: the lines of `facts(work, on)` (Task 2), "It is withdrawn with effect from <work.ends>." when it gives a withdrawal, and always "This does not say whether it applied on <on>."
   - `in_force` with `has_xml` false: "the official source lists version <label> for <on> but offers no text for it", then the lines of `facts(work, on)`, for both tools.
   - `in_force` otherwise: the text comes from the store when `store.versions` has that label **with the same `fingerprint`** and the store was written by this specialist's parser (`store.info.parser_revision == bwbxml.parser_revision()`); if not, `fetch_version`, then `parse_toestand(text.data, bwb_id=<regulation>, version_date=<the label's date>, label=<label>)` (so the text of the same day's other version, served in its place, is refused; in the tests a document served for a label carries that label in its root, as real ones do, and a helper that rewrites a fixture's date rewrites the root's identifier with it). A failure of that live read returns "the version of <label> could not be read from the official source: <reason>" and no text. So after an upgrade that corrects the parser, a store written by the old one is no longer the source of a verified answer: every read is made from the official text until the rebuilt snapshot is installed. When `others` is not empty the result carries "Note: the official list gives more than one version for <on> and does not say which one applies. This is <label>, taken by a fixed rule (the one visible from the latest day, then the one valid from the latest day, then the highest label). Also listed: <labels>."
4. **Unverified path** (`OfficialError` or `ManifestError` in step 2). If there is no store at all (`store` is `None`): "could not reach the official source, and no law store is installed: nothing can be read now (setup_law installs the store)", closed by the line "NOT VERIFIED: the official source could not be reached and no snapshot is installed" in place of the usual closing line, which needs a snapshot date. If the store has no row for the regulation: "could not reach the official source, and this regulation is not in the store". If `store.version_on(regulation, on)` is a version with an empty `text_sha512`: "could not reach the official source; the snapshot holds version <label> for <on> without its text (the official source offered none when the snapshot was made), so nothing can be said about its provisions", for both tools and before any provision is looked up. If it is a version with text: its units, and when the store was written by another parser than this specialist's the result also carries "Note: this text was rendered by an earlier version of the specialist and could not be read again from the official source; run update_law." If not, and the regulation's `ended_on` is before `on`: "according to the snapshot, <title> ended on <ended_on> at the latest" (the snapshot's end date of a regulation that has ended comes from the list of regulations, which does not say when a withdrawal works back to an earlier day). If the store holds no version of it at all (an ended regulation keeps only its row): "could not reach the official source; the store holds no text of <title>, which ended on <ended_on> at the latest according to the snapshot, so nothing can be said about <on>" (without the clause about its end when the row has none). Otherwise: "could not reach the official source; the store holds no version of <title> for <on> (it holds <first stored valid_from> to <last stored valid_to or open>), so nothing can be said about that date". Every outcome of this path ends with the `NOT VERIFIED` line of step 9, and none of them states when the regulation first applied.
5. A header printed above text uses the same `<title>` rule; for a regulation read live that is `Parsed.title`, or the identifier when that is empty.
6. The unit. By `stam_id`: the unit with that identity in this version; if absent, "this provision (stam <id>) does not exist in the version of <label>". By `article`: the units whose `number` equals it (for a policy rule that is a division's number, "3.1"). None: "no article <n> in the version of <label>". More than one: list each candidate with its path, heading and `stam_id`, and return no text. One: that unit.
7. A range: with `through` (a number, or `stam:<id>`), the last unit is found as in step 6 and the result is every unit from the first to the last in document order; more than `MAX_RANGE_UNITS` returns "that is <n> provisions; ask for at most 25 at a time". `offset` runs over the joined text of the range.
8. Notes before the text. Identity, only when read by `article` and only when the version read is not the one in force `today`. When this call read the version list, and that list gives one version for `today` and no other (the selection for `today` has no `others`), and the store holds that version (same label, same `fingerprint`, and written by this specialist's parser, as in step 3), and it has exactly one unit at the same number, with a different `stam_id`: "Note: article <n> in the version in force today (<label>) is a different provision (stam <id>). Read by stam_id to follow one provision across versions." When the list gives more than one version for `today`, or the store does not hold that version so, or it has no unit or several at that number, or the list was not read: "Note: article numbers are reused; whether article <n> today is this provision was not compared. Read by stam_id to follow one provision across versions." The snapshot is never presented as today's law on its own word. Images: a unit with `images` says "This provision contains <n> image(s) (a formula, a table or a map) that cannot be shown here, so the text below is incomplete. The official page shows them: https://wetten.overheid.nl/<bwb_id>/<the label's date>/<the label's number>". Status: a unit with status `vervallen` says "This provision has lapsed."; one whose standing on `on` (`bwbxml.standing`) is `nogniet` says "This provision is not yet in force." followed by "It starts on <in_force_from>." when the file gives that date; one whose standing is `started` says "NOTE: this text marks the provision as not yet in force and gives <in_force_from> as the day it starts. <on> is not before that day.", the two facts and nothing about what else the source has published, with or without the official source. Sources: on the verified path the store's `ended_on` for the regulation is compared with the last day the list read now gives it: the day before `work.ends`, or no end at all, which counts as later than any day. The comparison is made whatever the outcome of step 3. When the store's day is the earlier one, both tools say before anything else: "THE OFFICIAL SOURCES DIFFER: the snapshot of <snapshot_date> records <ended_on> as this regulation's last day (from the official list of regulations, or from its own list as it was then); the version list read now does not end it there. For a date after <ended_on> this text is not established as applying." The build takes the earlier end of the two official sources (Task 11), so a withdrawal that only the list of regulations knows is never passed over by a read that checks only the regulation's own list. The line goes away with the next snapshot once the sources agree. When that line is printed and the outcome is `withdrawn`, the sentence of step 3 does not state a last day as fact: in place of "; its last day was <last_day>" it says "; its own list gives <last_day> as its last day". Cautions: after that line and before the text, `get_article` prints the lines of `cautions(work, on)` (Task 2) on the verified path; on the unverified path, when the store's row has a `spent_on`, the same sentence that `cautions` makes for that day, opened with "According to the snapshot of <snapshot_date>: ". A text of a spent regulation is thus never shown without the caution, with or without the official source.
9. Output: header `<title> (<bwb_id>), <unit label> — stam <stam_id>`, with `, <heading>` after the label when the unit has one, and with ` — STANDS INSIDE ANOTHER PROVISION (stam <inside>): READ THAT ONE FIRST` at its end when the unit has an `inside` (per unit in a range, on every page, with or without the official source: the line that opens such a unit's text says the same, but a later page does not begin with it); the text from `offset`, at most `MAX_TEXT_CHARS`, and when cut the line "cut at <n> of <total> characters; call again with offset=<n> same=<token>"; then `version <label>, applies <since> to <until or "open">`, where `since` and `until` are the selection's (Task 2) on the verified path and the store's `valid_from` and `valid_to` (Task 6) on the unverified one, followed by `; recorded as materially spent since <spent>` when that day is not after `on` (the list's on the verified path, the store's `spent_on` on the other), then `; the regulation is withdrawn with effect from <work.ends>` when the withdrawal is what ends it, or `; the regulation's last day according to the snapshot` when the store's `ended_on` is; then either `version list checked <now, UTC, to the minute> at <HOST>; text from <"the store" | "the official repository">` or `NOT VERIFIED since the snapshot of <snapshot_date>: the official source could not be reached`.

A continuation must be of the same text. `<token>` is the first 16 hex of the sha256 of the whole text this call selected, as rendered, before any cut. `offset` is a whole number from 0 to the length of the selected text; anything else, a negative one included, returns "offset must be between 0 and <total>" and no text. A call with `offset` above 0 must carry `same`; without it: "to continue, pass the same= value from the line that said the text was cut". When `same` differs from this call's token: "this is not the text the first part came from (the text changed, or another provision was asked for); read it again from the start", and no text. The token follows the text itself, so it does not matter why the text differs: a new version, the same version published again, a store written by a corrected parser, another provision or range. A change that leaves the selected text as it was leaves the continuation valid, which is right.

`get_regulation` does steps 1 to 5 (of step 1, the identifier check alone) and prints: the sources line of step 8 when it applies, first; the title; the lines of `facts(work, on)` (on the unverified path the snapshot's caution of step 8 in their place); kind and issuing body (from the store, or "not in the store"); one of "version <label> applies on <on>" with its dates as in step 9, the `withdrawn` sentence, or the `no_text` sentences of step 3, and never a conclusion the list does not carry (a version covering a date is a text for that date, not proof that the regulation is in force); when a version was read, what its provisions themselves say: "<n> provisions: <a> in force, <b> not yet in force, <c> lapsed" (by their standing on `on`: `goed`, `nogniet`, `vervallen`), with ", <d> marked not yet in force with a start that has come by <on>" added when any is `started`, and "No provision of this version is in force." when `a` and `d` are 0 and `n` is not; the dates of its current and coming versions; and the outline. With no `part`: rows of depth 0 and 1, each with its label, heading, path and the number of units under it. With `part`: every row under that path. Rows are printed until `MAX_TEXT_CHARS` is reached at a row boundary, then the line "cut after <path>; call again with after=<path> same=<token>", where `<token>` is the first 16 hex of the sha256 of the whole listing for this `part`, before any cut. With `after`, the listing resumes at the row following that path under the same `part`; `after` must come with `same`, and when the listing is no longer the one the token was made from (a text published again, another version, a store rendered anew) or the path is not a row of it, the answer is "this is not the outline the first part came from; list it again from the start", and no rows: a row inserted before the cursor is never skipped silently. The same closing lines.

- [ ] **Step 1: Write the failing tests** (each replaces `official._urlopen` through a helper `serving({url: bytes | Exception})` that also records every URL asked)

```python
# tests/test_read.py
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
```

- [ ] **Step 2: Run** — expected: FAIL.
- [ ] **Step 3: Implement `read.py`** following the steps above; the fixtures and helpers named in the tests go in `tests/helpers.py` and `tests/conftest.py`.
- [ ] **Step 4: Run** — expected: all pass.
- [ ] **Step 5: Commit** — `git commit -m "law plugin: read an article on a date with a fresh version check"`.

### Task 8: The server and its tools (`law_server.py`, plugin manifest)

**Files:**
- Create: `plugins/law/server/law_server.py`, `plugins/law/server/__init__.py`, `plugins/law/__init__.py`, `plugins/law/.claude-plugin/plugin.json`, `plugins/law/.mcp.json`
- Test: `tests/test_law_server.py`, `tests/test_result_contract.py`

**Interfaces:**
- Consumes: `store.current`, `store.reset` (Task 6); `read.get_article`, `read.get_regulation` (Task 7); `install.setup`, `install.update` (Task 9, imported lazily on first call, so this task can be built first with the two tools returning "not installed yet" until Task 9 lands).
- Produces: the tools `search_law`, `get_article`, `get_regulation`, `law_info`, `update_law`, and `setup_law` as `casa.setupTool`; served names `mcp__plugin_law_law__<tool>`.

Copy the loop of `casa-specialist-mtg/plugins/mtg/server/mtg_server.py` (`main`, `_handle`, `_tool_call_result`, the refusal of NaN and Infinity, tool failures returned as a normal result with `isError: true`). Tool parameters:

| Tool | Parameters (first is required unless noted) |
|---|---|
| `search_law` | `query` string; `kind` string; `authority` string; `date` string; `upcoming` boolean; `limit` integer 1 to 8 |
| `get_article` | `regulation` string; `article` string; `stam_id` string; `through` string; `date` string `YYYY-MM-DD`; `offset` integer, minimum 0; `same` string |
| `get_regulation` | `regulation` string; `date` string; `part` string; `after` string; `same` string |
| `law_info` | none |
| `update_law` | none required; `install` boolean |
| `setup_law` | none |

Every `search_law` result carries, as the line before the source line, `SEARCH_NOTE = "Search reads the local snapshot: nothing here is checked against the official list today, and what is missing here may still exist. Read a provision with get_article or get_regulation to check it."` A search answers from the snapshot alone, so the dates on a hit are the snapshot's and an empty result is no statement about the law; the note says so every time, hits or none.

`search_law` prints first "Regulations by name:" (from `find_regulations` with the same `kind` and `authority`, at most 5, each `bwb_id | title | kind | abbreviations | "ended by <date>" when its last day is past (for an ended regulation the date is the latest it can be), "ends <date>" when it is still to come | "no provision in force on <date>" when `store.nothing_in_force` says so for the date searched`), then "Provisions:" (each `bwb_id | title | unit label | heading | stam <id> | version <label>, applies <from> to <to or open> | snippet`, the heading field left out when the unit has none, the end being the store's and so never later than the regulation's last day); a hit with `images` carries ` | HAS AN IMAGE: TEXT INCOMPLETE` before the snippet (a snippet shows a few words, so the mark in the text may not be among them); a hit with `inside` carries ` | STANDS INSIDE ANOTHER PROVISION (stam <id>): READ THAT ONE FIRST` there, for the same reason; a hit with a `spent_on` carries ` | REGULATION MATERIALLY SPENT SINCE <date>` there, or ` | REGULATION MATERIALLY SPENT FROM <date>` when that day is after the date searched, and a name row carries "materially spent since <date>" ("materially spent from <date>" when that day is still to come); a hit whose standing on the date searched (`bwbxml.standing`) is `nogniet` carries ` | NOT YET IN FORCE` before the snippet, with `, STARTS <in_force_from>` when the file gives that day, one whose standing is `started` carries ` | MARKED NOT YET IN FORCE IN THIS TEXT, WHICH GIVES <in_force_from> AS ITS START`, and a hit from a version that starts after the date carries ` | APPLIES FROM <from>`. `law_info` prints the snapshot date, when it was built, the numbers of regulations, versions and units, and the official host texts are checked against. With no store installed: "the law store is not installed; ask for setup_law". With an installed file of a later schema (`StoreNewer`): "the installed law store was written by a newer version of the specialist; update the specialist". With one that is not a sound store: "the installed law store is damaged; ask for setup_law". With one that could not be read: "the law store could not be read: <reason>". None of the three is a tool error. A `date` that is not a real calendar date returns "date must be YYYY-MM-DD". Every result ends with the source line `law_store: snapshot <snapshot_date>, built <built_at>` taken from the `Store` object the result was computed with, followed by `; rendered by an earlier version of the specialist: run update_law` when that store's `parser_revision` is not this specialist's (search results and snippets come from that rendering), or `law_store: not installed`; when the snapshot is more than 21 days older than today the line ends with `; OLDER THAN THREE WEEKS`. `plugin.json`: `casa.setupTool` is `setup_law`; `casa.resultContract` version 1 lists the five other tools as `{"result": "safe"}`; `casa.provides_tools` lists all six served names. `.mcp.json` starts `python3 ${CLAUDE_PLUGIN_ROOT}/server/law_server.py` with env `CASA_PLUGIN_LAW_DATA_REPO: "${CASA_PLUGIN_LAW_DATA_REPO:-}"`. The server puts its own directory first on `sys.path`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_law_server.py
def call(name, **args):
    return srv._handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
def text(name, **args): return call(name, **args)["content"][0]["text"]

def test_tools_list_names_and_required():
    tools = {t["name"]: t for t in srv._handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
    assert set(tools) == {"search_law", "get_article", "get_regulation", "law_info", "update_law", "setup_law"}
    assert tools["get_article"]["inputSchema"]["required"] == ["regulation"] and tools["update_law"]["inputSchema"]["required"] == []
    assert {"through", "offset", "same"} <= set(tools["get_article"]["inputSchema"]["properties"])
    assert {"part", "after", "same"} <= set(tools["get_regulation"]["inputSchema"]["properties"])

def test_a_long_outline_is_continued_through_the_tool(installed_with_long_regulation, serving):       # the long regulation of Task 7, installed
    serving({MANIFEST_LONG: manifest_for(store_mod.current(), bwb_id="BWBR0000003")})
    first = text("get_regulation", regulation="BWBR0000003", part="/Hoofdstuk1")
    path, same = re.search(r"call again with after=(\S+) same=(\S+)", first).groups()
    more = text("get_regulation", regulation="BWBR0000003", part="/Hoofdstuk1", after=path, same=same)
    assert "not the outline" not in more and outline_rows_of(more) and outline_rows_of(more)[0] not in outline_rows_of(first)

def test_search_result_ends_with_the_source_line(installed):
    out = text("search_law", query="rechtspersoonlijkheid")
    assert "Provisions:" in out and "stam 2918683" in out
    assert out.splitlines()[-1] == "law_store: snapshot 2026-12-14, built 2026-12-14T03:00:00Z"
    assert out.splitlines()[-2].startswith("Search reads the local snapshot:")
    nothing = text("search_law", query="zzzgeenwoord")                    # no hit: the same two closing lines, and no claim that nothing exists
    assert nothing.splitlines()[-2].startswith("Search reads the local snapshot:") and nothing.splitlines()[-1].startswith("law_store: snapshot")

def test_regulations_by_name_come_first(installed):
    out = text("search_law", query="BW2")
    assert out.index("Regulations by name:") < out.index("BWBR0003045")

def test_filters_apply_to_the_regulations_by_name_too(installed_with_six_alike):       # the six of Task 6: five ministerial, one policy rule
    out = text("search_law", query="Regeling voorbeeld", kind="beleidsregel")
    names = out[out.index("Regulations by name:"):out.index("Provisions:")]
    assert "BWBR0000016" in names and not any("BWBR000001%d" % n in names for n in range(1, 6))      # none of the five ministerial ones

def test_a_policy_rule_hit_shows_its_heading(installed):
    out = text("search_law", query="dividendbelasting", kind="beleidsregel")
    headings = {u.heading for u in RULE.units if u.heading}
    assert headings and any(f"| {h} | stam " in out for h in headings)

def test_a_hit_on_a_provision_with_an_image_says_that_its_text_is_incomplete(installed_with_formula):     # the store of Task 6's formula=True
    out = text("search_law", query="vergunninghouder")
    line = next(l for l in out.splitlines() if "stam 16455833" in l)
    assert "| HAS AN IMAGE: TEXT INCOMPLETE |" in line and "HAS AN IMAGE" not in text("search_law", query="rechtspersoonlijkheid")

def test_hits_and_name_rows_of_a_spent_regulation_say_so(installed_with_spent):          # Task 6's spent_on={"BWBR0003045": "2026-10-01"}
    def parts(**kw): return text("search_law", **kw).split("Provisions:")                    # the store's version of Book 2 starts on 2026-07-01
    line = next(l for l in parts(query="rechtspersoonlijkheid")[1].splitlines() if "BWBR0003045" in l and "| stam " in l)
    assert "| REGULATION MATERIALLY SPENT SINCE 2026-10-01 |" in line
    assert "materially spent since 2026-10-01" in parts(query="BW2")[0]
    early = next(l for l in parts(query="rechtspersoonlijkheid", date="2026-08-01")[1].splitlines() if "BWBR0003045" in l and "| stam " in l)
    assert "| REGULATION MATERIALLY SPENT FROM 2026-10-01 |" in early and "SINCE" not in early      # a day before it is spent: still said
    assert "materially spent from 2026-10-01" in parts(query="BW2", date="2026-08-01")[0]
    assert "SPENT" not in parts(query="dividendbelasting")[1]                                # the policy rule has no such date

def test_a_hit_on_a_quoted_provision_says_what_it_stands_inside(installed_with_nested):                  # the store of Task 6's nested=True
    line = next(l for l in text("search_law", query="vrijstelling").splitlines() if "BWBR0000021" in l and "stam 3" in l)
    assert "| STANDS INSIDE ANOTHER PROVISION (stam 2): READ THAT ONE FIRST |" in line
    assert "STANDS INSIDE" not in text("search_law", query="rechtspersoonlijkheid")

def test_no_provision_in_force_is_said_for_the_date_searched(installed_with_treaty_taking_effect):       # Task 6's treaty_takes_effect="2027-01-01"
    name = "Verdrag tussen het Koninkrijk der Nederlanden"
    assert "BWBV0003023" in text("search_law", query=name) and "no provision in force on 2026-12-16" in text("search_law", query=name)
    assert "no provision in force" not in text("search_law", query=name, date="2027-01-01")

def test_a_not_yet_effective_hit_says_so(installed):
    word = word_only_in(BW2, path="/Boek2/Titeldeel2/Artikel44a")
    assert "Artikel 44a" not in text("search_law", query=word)
    out = text("search_law", query=word, upcoming=True)
    assert "Artikel 44a | stam " in out and "| NOT YET IN FORCE |" in out

def test_a_hit_says_when_a_provision_starts_and_when_that_day_has_come(installed_with_starts_later):      # the store of Task 6's starts_later=True
    line = next(l for l in text("search_law", query="klachten", upcoming=True).splitlines() if "stam 17624293" in l)
    assert "| NOT YET IN FORCE, STARTS 2027-01-01 |" in line
    assert "stam 17624293" not in text("search_law", query="klachten")
    line = next(l for l in text("search_law", query="klachten", date="2027-01-02").splitlines() if "stam 17624293" in l)
    assert "| MARKED NOT YET IN FORCE IN THIS TEXT, WHICH GIVES 2027-01-01 AS ITS START |" in line

def test_the_name_row_stops_saying_no_provision_in_force_on_the_stated_start(installed_with_lone_start):    # the store of Task 6's lone_start=True
    def row(**kw): return next(l for l in text("search_law", query="Regeling later begin", **kw).splitlines() if l.startswith("BWBR0000022"))
    assert "no provision in force on 2026-12-31" in row(date="2026-12-31") and "no provision in force" not in row(date="2027-01-01")

def test_a_hit_from_a_coming_version_says_from_when(installed_with_future_version):
    assert "| APPLIES FROM 2027-01-01 |" in text("search_law", query="rechtspersoonlijkheid", upcoming=True)

def test_source_line_and_data_come_from_the_same_opened_file(installed, monkeypatch):
    assert "snapshot 2026-12-14" in text("law_info")
    real = store_mod.Store.search
    def swap_then_search(self, *a, **kw):                            # the file is replaced while a call is running
        replace_store(installed, snapshot_date="2026-12-21", marker="NIEUWE TEKST"); return real(self, *a, **kw)
    monkeypatch.setattr(store_mod.Store, "search", swap_then_search)
    out = text("search_law", query="rechtspersoonlijkheid")
    assert "NIEUWE TEKST" not in out and out.splitlines()[-1].startswith("law_store: snapshot 2026-12-14")
    monkeypatch.undo()
    out = text("search_law", query="rechtspersoonlijkheid")          # the next call opens the new file, with no reset
    assert "NIEUWE TEKST" in out and out.splitlines()[-1].startswith("law_store: snapshot 2026-12-21")

def test_old_snapshot_is_flagged(installed, monkeypatch):
    monkeypatch.setattr(srv, "_today", lambda: date(2027, 1, 20))
    assert text("law_info").endswith("; OLDER THAN THREE WEEKS")

def test_no_store(not_installed):
    assert "not installed" in text("search_law", query="x")

def test_a_store_of_a_later_schema_and_a_damaged_one_get_a_plain_answer(installed):
    make_newer(installed)                                              # helper: sets schema_version to 2 in the installed file
    assert "written by a newer version of the specialist" in text("search_law", query="x") and call("law_info").get("isError") is not True
    (installed / "law.sqlite").write_bytes(b"<html>")
    assert "damaged; ask for setup_law" in text("law_info")

def test_a_store_whose_index_broke_gets_the_same_plain_answer_from_a_search(installed):
    conn = sqlite3.connect(installed / "law.sqlite"); conn.execute("DELETE FROM unit_fts_data"); conn.commit(); conn.close()
    out = text("search_law", query="rechtspersoonlijkheid")            # a StoreError inside the call or at opening, depending on the SQLite at hand
    assert "damaged; ask for setup_law" in out and "Provisions:" not in out

@pytest.mark.parametrize("d", ["2026-02-30", "16-12-2026", "yesterday"])
def test_bad_date(installed, d):
    assert "date must be YYYY-MM-DD" in text("get_article", regulation="BWBR0003045", article="1", date=d)

def test_unknown_tool_and_bad_arguments_are_tool_errors():
    assert call("nope")["isError"] is True and call("get_article")["isError"] is True

# tests/test_result_contract.py
def test_contract_lists_every_tool_but_the_setup_tool():
    casa = json.loads((ROOT / "plugins/law/.claude-plugin/plugin.json").read_text())["casa"]
    assert set(casa["resultContract"]["tools"]) == set(srv.TOOLS) - {casa["setupTool"]}
    assert set(casa["provides_tools"]) == {f"mcp__plugin_law_law__{n}" for n in srv.TOOLS}
```

- [ ] **Step 2: Run** — expected: FAIL.
- [ ] **Step 3: Implement the server and the two manifest files.**
- [ ] **Step 4: Run** — `python3 -m pytest tests/ -q` — expected: all pass, one xfail (Task 5).
- [ ] **Step 5: Check the process starts** — `printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python3 plugins/law/server/law_server.py` prints one line of JSON naming six tools.
- [ ] **Step 6: Commit** — `git commit -m "law plugin: server, tools and manifest"`.

### Task 9: Installing and updating the store (`install.py`)

**Files:**
- Create: `plugins/law/server/install.py`
- Modify: `tests/test_network_points.py` (remove the xfail mark)
- Test: `tests/test_install.py`

**Interfaces:**
- Consumes: `check_store`, `SCHEMA_VERSION`, `StoreInfo` (Task 4); `store.reset`, `store.data_dir`, `STORE_NAME` (Task 6).
- Produces:

```python
DEFAULT_REPO = "bonzanni/casa-law-data"; ENV_REPO = "CASA_PLUGIN_LAW_DATA_REPO"
ASSET_NAME = "law.sqlite.xz"; MANIFEST_NAME = "manifest.json"; LOCK_NAME = "law.install.lock"; STAGING_PREFIX = "law.staging."; DIGEST_NAME = "law.sqlite.sha256"
MAX_DOWNLOAD_BYTES = 1536 * 1024 * 1024; MAX_STORE_BYTES = 4 * 1024 ** 3
DOWNLOAD_TIMEOUT_S = 900.0; SOCKET_TIMEOUT_S = 30.0; MAX_JSON_BYTES = 4 * 1024 * 1024
class InstallError(Exception): ...
@dataclass(frozen=True)
class Release:
    tag: str; asset_url: str; asset_sha256: str; manifest: dict
def latest_release(repo: str) -> Release           # GitHub API: latest release, its two assets, the asset's published digest
def installed(data_dir: Path, *, deep: bool = False) -> StoreInfo | None  # read-only check_store on the installed file; None when there is none or
                                                   # it raises StoreError; StoreNewer and StoreUnreadable are not caught here
                                                   # deep=True looks harder, and what it finds is damage like any other (None). It asks first whether the
                                                   # file is still the one that was installed: its sha256 must equal the one kept beside it in DIGEST_NAME
                                                   # (step 9); no such file, or another digest, is damage WHATEVER the file says of itself, a later schema
                                                   # included. Only a file whose digest matches is then given to check_store, so StoreNewer is raised only
                                                   # for a store some specialist really installed. It reads the whole file and it holds the install lock
                                                   # while it looks (identity and digest are then of one file; InstallError "another install is running"
                                                   # when the lock is held). `setup`, `update` when asked to install, and step 8 of `install_store` ask
                                                   # for it; step 8 already holds the lock and uses the same look through a private function that does
                                                   # not take it again. `update`'s plain report and the reader's every call take the quick look
def install_store(release: Release, data_dir: Path) -> str
def setup(args: dict, data_dir: Path) -> str       # casa.setupTool: keeps an installed store that `installed(data_dir, deep=True)` calls sound, or one of
                                                   # a later schema that is byte for byte as it was installed; else installs the latest. `setup_law` is what a person is sent to when a store reads
                                                   # as damaged, so it is the one that looks harder
def update(args: dict, data_dir: Path) -> str      # reports; installs when args["install"] is true
def _urlopen(request, timeout)                     # the single network point of this module
```

There is one installed artefact, `law.sqlite`: what is installed is read from the store's own `meta` (`snapshot_date`, `built_at`), never from a record beside it. The one file beside it, `law.sqlite.sha256`, holds the digest the store had when it was installed and is used for one thing only, the harder look: when it is missing or names another digest the store counts as damaged and is replaced by a download, so a wrong or stale digest file can cost a download and can never make a store look sound or newer. `update` compares the published manifest's `built_at` with `installed()`, read with `deep=True` when `args["install"]` is true (whoever asks for an install gets the harder look, and a store it calls damaged counts as none installed, so the install repairs it; the plain report stays quick): equal is "up to date", later is "a newer snapshot is published", unless that release's `snapshot_date` is earlier than the installed one, which `update` reports as "the latest release describes an earlier day than the installed snapshot; not installed". So the only change to what is installed is one `os.replace`.

Published `manifest.json` (written by Task 12): `schema_version`, `snapshot_date`, `built_at`, `inventory_date`, `store_sha256`, `store_bytes`, `asset_sha256`, `asset_bytes`, `counts` (`regulations`, `versions`, `units`), `lawcore_ref`, `parser_revision`, `swept`, `texts_fetched`, `removed`, `digest_unchecked`, `without_text`, `disagreements`.

`install_store`, in order, each failure an `InstallError` that leaves the installed store untouched:

1. Create `data_dir` when it is absent (`mkdir(parents=True, exist_ok=True)`: without `CLAUDE_PLUGIN_DATA` it is a folder nothing else makes). Take an exclusive, non-blocking `fcntl.flock` on `law.install.lock` in `data_dir`; if it is held: "another install is running". Everything below happens with the lock held, and it is released in every case. With the lock held, remove every directory in `data_dir` whose name starts with `STAGING_PREFIX`: an install that was killed could not remove its own, and whoever holds the lock is the only install running.
2. `manifest["schema_version"] == SCHEMA_VERSION`, else "this snapshot needs a newer version of the specialist".
3. `asset_bytes <= MAX_DOWNLOAD_BYTES` and `store_bytes <= MAX_STORE_BYTES`; free space in `data_dir` at least `asset_bytes + store_bytes + 64 MiB`.
4. The release's published digest equals `manifest["asset_sha256"]`.
5. Download to a temporary directory created inside `data_dir`, its name starting with `STAGING_PREFIX`; https on every hop, at most 5 redirects; the body is read with `read1`, so the byte cap and the deadline are checked after every read from the socket (a `read(n)` waits until it has all `n` bytes, and a server that sends a byte now and then, each within the socket timeout, would hold the lock far past the deadline); the sha256 of what arrived equals `asset_sha256`.
6. Decompress with `lzma` as a stream to a file in the same temporary directory, stopping with an error past `store_bytes`; the sha256 of the result equals `store_sha256`.
7. `check_store(result, index=True)`; its counts, `snapshot_date` and `built_at` equal the manifest's; then the sha256 of the file is taken again and must still equal `store_sha256`.
8. Take the harder look of `installed(data_dir, deep=True)` now, inside the lock this install already holds and after the download (the same harder look `setup` takes, so a store that `setup` found damaged is damaged here too and the very snapshot it came from can repair it): the new `built_at` must be later than the installed store's ("not newer than the installed snapshot"). Two snapshots of one day are ordered by it too. Its `snapshot_date` must also not be earlier than the installed store's: a release built later for an earlier day is refused ("release <tag> describes an earlier day than the installed snapshot") and nothing is replaced. A store of an older schema reads as unsound to this specialist, but it still says what it is: when `check_store` raises `StoreError` and `schema.identity` gives an older `schema_version`, the same two comparisons are made with its `snapshot_date` and `built_at`, and a release that is not newer than it is refused in the same words. Such a store is replaced only by something newer. An unsound file of this specialist's own schema, or one without an identity, is replaced: it serves nothing, and a sound snapshot that says its own date is better than none. When such a file still gives an identity (`schema.identity`) and the release is older than it by either comparison, the result says so after its usual sentence: "; this is older than the damaged store it replaced (snapshot of <date>)". No installed file, or one that `check_store` finds unsound, is replaced. An installed file that could not be read (`StoreUnreadable`) is no verdict: the install stops with "could not read the installed store: <reason>" and replaces nothing. An installed file of a later schema (`StoreNewer`) belongs to a newer specialist and is never replaced: "the installed store was written by a newer version of the specialist; update the specialist". That holds too when this process fetched its release before the newer store appeared. `setup` and `update` answer with the same sentence and install nothing.
9. `os.fsync` the staged file (a failure is an `InstallError`, nothing replaced); `os.replace` onto `law.sqlite`; then write `store_sha256` to `law.sqlite.sha256` (a temporary file in the staging directory, renamed onto it; a crash between the two renames leaves the new store beside the old digest, which the harder look reads as damage and the next `setup` repairs with one more download); `os.fsync` the directory, and if that fails the result says "installed the snapshot of <date>; the folder could not be synced: <reason>". Then `store.reset()`, which runs whether or not the replace raised. Other server processes that have the old file open keep a working file (the rename leaves it readable) and move to the new one at their next tool call, by the check in `store.current()` (Task 6).
10. The temporary directory is removed in every case.

Copy the transport of `casa-specialist-mtg/plugins/mtg/server/setup_corpus.py` (`_NoRedirect`, `_https_host`, `_open_asset`, `_download`, `get_json`, `published_sha256`) without its token handling: the data repository is public. One change to it: its `_download` reads with `read(65536)`; here the loop reads with `read1(65536)` (step 5).

- [ ] **Step 1: Design-attack round before any code of this task.** Brief Astra (`high`, timeout raised) and Terra (`medium`) with this task's text and `setup_corpus.py` as the reference, asking for a sequence of events in which the installed store ends up unusable, older, or different from what its source line says, while `update_law` reported success or the server kept answering. Fold findings into this task before Step 2; a finding that changes the mechanism gets a second round.
- [ ] **Step 2: Write the failing tests**

```python
# tests/test_install.py  (helpers: published(**overrides) builds a real store, compresses it, returns
#  (Release, transport); transport serves the asset and can be told to fail; built_at defaults to 03:00:00Z of the snapshot date)
def test_first_install(data_dir, published):
    rel, _ = published()
    assert "installed the snapshot of 2026-12-14" in inst.install_store(rel, data_dir)
    assert inst.installed(data_dir).built_at == rel.manifest["built_at"]
    assert sorted(p.name for p in data_dir.iterdir()) == ["law.install.lock", "law.sqlite", "law.sqlite.sha256"]

@pytest.mark.parametrize("override, message", [
    (dict(schema_version=2), "newer version of the specialist"),
    (dict(asset_sha256="00" * 32), "digest"),
    (dict(store_sha256="00" * 32), "store hash"),
    (dict(counts={"regulations": 1, "versions": 1, "units": 1}), "counts"),
    (dict(built_at="2026-12-14T03:00:01Z"), "built_at"),
    (dict(asset_bytes=inst.MAX_DOWNLOAD_BYTES + 1), "too large"),
    (dict(store_bytes=10), "larger than its manifest says"),
])
def test_a_snapshot_that_fails_a_check_is_refused_and_the_old_store_stays(data_dir, published, override, message):
    old, _ = published(snapshot_date="2026-12-07"); inst.install_store(old, data_dir)
    before = (data_dir / "law.sqlite").read_bytes()
    bad, _ = published(snapshot_date="2026-12-14", manifest_overrides=override)
    with pytest.raises(inst.InstallError, match=message):
        inst.install_store(bad, data_dir)
    assert (data_dir / "law.sqlite").read_bytes() == before
    assert sorted(p.name for p in data_dir.iterdir()) == ["law.install.lock", "law.sqlite", "law.sqlite.sha256"]

@pytest.mark.parametrize("failure", ["cut_after_half", "stall", "trickle", "http_500", "redirect_to_http",
                                     "disk_full_on_write", "disk_full_on_decompress", "replace_raises"])
def test_any_failure_leaves_the_old_store_served(data_dir, published, failure, monkeypatch):
    # "trickle": the body arrives one byte at a time, each well inside the socket timeout, and never ends
    old, _ = published(snapshot_date="2026-12-07"); inst.install_store(old, data_dir)
    before = (data_dir / "law.sqlite").read_bytes()
    held = store_mod.current(); found = held.search("rechtspersoonlijkheid", on=date(2026, 12, 7))   # a reader opened before the failure
    new, transport = published(snapshot_date="2026-12-14"); transport.fail(failure, monkeypatch)
    monkeypatch.setattr(inst, "DOWNLOAD_TIMEOUT_S", 0.5); started = time.monotonic()
    with pytest.raises(inst.InstallError):
        inst.install_store(new, data_dir)
    assert time.monotonic() - started < 5                                  # the deadline ends a download that only trickles
    assert (data_dir / "law.sqlite").read_bytes() == before
    assert held.search("rechtspersoonlijkheid", on=date(2026, 12, 7)) == found and found  # the reader that was open keeps answering
    assert store_mod.current().info.snapshot_date == "2026-12-07"
    store_mod.reset(); assert store_mod.current().info.snapshot_date == "2026-12-07"      # and after a restart

def test_the_first_install_makes_the_data_folder(tmp_path, published):
    rel, _ = published(); fresh = tmp_path / "not" / "there" / "yet"
    assert "installed the snapshot of 2026-12-14" in inst.install_store(rel, fresh)
    assert inst.installed(fresh).built_at == rel.manifest["built_at"]

def test_what_a_killed_install_left_is_removed_by_the_next(data_dir, published, monkeypatch):
    left = data_dir / (inst.STAGING_PREFIX + "killed"); left.mkdir(parents=True); (left / "law.sqlite").write_bytes(b"x" * 4096)
    other = data_dir / "not-ours"; other.mkdir()
    rel, transport = published(); transport.fail("http_500", monkeypatch)
    with pytest.raises(inst.InstallError):
        inst.install_store(rel, data_dir)                                  # removed even when this install fails later
    assert not left.exists() and other.exists()

def test_a_damaged_store_replaced_by_an_older_snapshot_is_said(data_dir, published, damage):
    new, _ = published(snapshot_date="2026-12-21"); inst.install_store(new, data_dir)
    damage(data_dir / "law.sqlite")        # helper: zeroes a table page; schema.identity still reads, check_store raises StoreError
    assert inst.installed(data_dir) is None
    old, _ = published(snapshot_date="2026-12-14")
    out = inst.install_store(old, data_dir)
    assert "installed the snapshot of 2026-12-14" in out and "older than the damaged store it replaced (snapshot of 2026-12-21)" in out
    damage(data_dir / "law.sqlite")                                        # the installed 2026-12-14 store, damaged in turn
    assert "older than" not in inst.install_store(old, data_dir)           # the very same snapshot repairs it, without the remark

def test_what_is_installed_is_what_the_file_says_after_a_restart(data_dir, published):
    a, _ = published(snapshot_date="2026-12-07"); inst.install_store(a, data_dir)
    b, _ = published(snapshot_date="2026-12-14"); inst.install_store(b, data_dir)
    store_mod.reset()
    assert (inst.installed(data_dir).built_at, store_mod.current().info.built_at) == (b.manifest["built_at"],) * 2

def test_not_enough_free_space_is_refused_before_downloading(data_dir, published, monkeypatch):
    rel, transport = published(); monkeypatch.setattr(shutil, "disk_usage", lambda p: (10**12, 10**12, 1024))
    with pytest.raises(inst.InstallError, match="free space"):
        inst.install_store(rel, data_dir)
    assert transport.asset_requests == 0

def test_an_older_snapshot_is_not_installed_over_a_newer_one(data_dir, published):
    new, _ = published(snapshot_date="2026-12-14"); inst.install_store(new, data_dir)
    old, _ = published(snapshot_date="2026-12-07")
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(old, data_dir)

def test_two_releases_of_one_day_install_only_forwards(data_dir, published):
    first, _ = published(snapshot_date="2026-12-14", built_at="2026-12-14T03:10:00Z")
    fixed, _ = published(snapshot_date="2026-12-14", built_at="2026-12-14T09:40:00Z", marker="NIEUWE TEKST")
    inst.install_store(fixed, data_dir)                      # the other process got there first
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(first, data_dir)
    assert inst.installed(data_dir).built_at == "2026-12-14T09:40:00Z"

def test_an_installed_store_that_cannot_be_read_is_not_replaced(data_dir, published, monkeypatch):
    new, _ = published(snapshot_date="2026-12-21"); inst.install_store(new, data_dir)
    before = (data_dir / "law.sqlite").read_bytes()
    old, _ = published(snapshot_date="2026-12-14")
    real = schema.check_store
    def flaky(path, **kw):                                   # reading the installed file fails; the staged file reads fine
        if Path(path) == data_dir / "law.sqlite": raise schema.StoreUnreadable("Input/output error")
        return real(path, **kw)
    monkeypatch.setattr(schema, "check_store", flaky)
    with pytest.raises(inst.InstallError, match="could not read the installed store"):
        inst.install_store(old, data_dir)
    assert (data_dir / "law.sqlite").read_bytes() == before

def test_a_release_built_later_for_an_earlier_day_is_not_installed(data_dir, published):
    now, _ = published(snapshot_date="2026-12-21", built_at="2026-12-21T03:00:05Z"); inst.install_store(now, data_dir)
    back, _ = published(snapshot_date="2026-12-14", built_at="2026-12-22T10:00:00Z")          # the latest release from here on
    with pytest.raises(inst.InstallError, match="earlier day"):
        inst.install_store(back, data_dir)
    assert inst.installed(data_dir).snapshot_date == "2026-12-21" and "earlier day" in inst.update({}, data_dir)
    assert inst.installed(data_dir).snapshot_date == "2026-12-21"

def test_a_newer_store_of_an_older_schema_is_not_replaced_by_a_release_fetched_before_it(data_dir, published):
    mine, slow = published(snapshot_date="2026-12-16", built_at="2026-12-16T10:00:00Z")      # resolved by this specialist
    slow.before_download(lambda: replace_store(data_dir, snapshot_date="2026-12-21", built_at="2026-12-21T03:00:05Z", schema_version=0, digest=True))
    #   meanwhile a process of the previous specialist installs a later snapshot, in its older schema. `digest=True`: the helper leaves the
    #   digest file beside the store, as an install does; without it the store would read as damaged, which other tests cover
    with pytest.raises(inst.InstallError, match="not newer than the installed snapshot"):
        inst.install_store(mine, data_dir)
    assert schema.identity(data_dir / "law.sqlite") == (0, "2026-12-21", "2026-12-21T03:00:05Z")
    newer, _ = published(snapshot_date="2026-12-28", built_at="2026-12-28T03:00:05Z"); inst.install_store(newer, data_dir)
    assert inst.installed(data_dir).snapshot_date == "2026-12-28"                             # an older schema is replaced by something newer

def test_an_older_specialist_does_not_replace_a_store_written_for_a_newer_one(data_dir, published):
    mine, slow = published(snapshot_date="2026-12-14")                 # resolved by a process of this, older, specialist
    slow.before_download(lambda: replace_store(data_dir, snapshot_date="2026-12-21", schema_version=2, digest=True))   # an upgraded process installs meanwhile
    with pytest.raises(inst.InstallError, match="newer version of the specialist"):
        inst.install_store(mine, data_dir)
    assert stored_meta(data_dir, "schema_version") == "2"              # helper: reads one meta value of the installed file
    before = (data_dir / "law.sqlite").read_bytes()
    assert "newer version of the specialist" in inst.setup({}, data_dir) and (data_dir / "law.sqlite").read_bytes() == before

def test_the_staged_file_is_synced_before_the_rename_and_the_folder_after(data_dir, published, monkeypatch):
    order = []
    real_fsync, real_replace = os.fsync, os.replace
    monkeypatch.setattr(os, "fsync", lambda fd: (order.append("fsync:" + kind_of(fd)), real_fsync(fd))[1])   # helper: "file" or "dir"
    monkeypatch.setattr(os, "replace", lambda a, b: (order.append("replace:" + Path(b).name), real_replace(a, b))[1])
    rel, _ = published(); inst.install_store(rel, data_dir)
    assert order.index("fsync:file") < order.index("replace:law.sqlite") < order.index("replace:law.sqlite.sha256")
    assert order[-1] == "fsync:dir" and order.count("replace:law.sqlite") == 1

def test_a_second_install_at_the_same_time_is_refused(data_dir, published):
    rel, transport = published(snapshot_date="2026-12-14")
    with holding_install_lock(data_dir):                    # helper: another process holds the flock
        with pytest.raises(inst.InstallError, match="another install is running"):
            inst.install_store(rel, data_dir)
    assert transport.asset_requests == 0

def test_the_age_check_uses_what_is_installed_at_commit_time(data_dir, published):
    base, _ = published(snapshot_date="2026-12-07"); inst.install_store(base, data_dir)
    older, slow = published(snapshot_date="2026-12-14")
    slow.before_download(lambda: replace_store(data_dir, snapshot_date="2026-12-21", digest=True))   # a newer store appears meanwhile
    with pytest.raises(inst.InstallError, match="not newer"):
        inst.install_store(older, data_dir)
    assert inst.installed(data_dir).snapshot_date == "2026-12-21"

def test_the_open_store_is_replaced_for_the_next_call(data_dir, published):
    a, _ = published(snapshot_date="2026-12-07"); inst.install_store(a, data_dir)
    assert store_mod.current().info.snapshot_date == "2026-12-07"
    b, _ = published(snapshot_date="2026-12-14"); inst.install_store(b, data_dir)
    assert store_mod.current().info.snapshot_date == "2026-12-14"

def test_another_server_process_serves_the_new_store_at_its_next_call(data_dir, published, server_process):
    a, _ = published(snapshot_date="2026-12-07"); inst.install_store(a, data_dir)
    other = server_process(data_dir)                         # helper: starts law_server.py as a child, talks over its stdin
    assert "snapshot 2026-12-07" in other.call("law_info")
    b, _ = published(snapshot_date="2026-12-14"); inst.install_store(b, data_dir)
    assert "snapshot 2026-12-14" in other.call("law_info")

def test_setup_keeps_a_sound_store_without_network_and_replaces_a_damaged_one(data_dir, published, latest, no_network):
    rel, _ = published(); inst.install_store(rel, data_dir)
    with no_network():
        assert "kept" in inst.setup({}, data_dir)
    (data_dir / "law.sqlite").write_bytes(b"damaged"); latest(rel)
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir)
    conn = sqlite3.connect(data_dir / "law.sqlite"); conn.execute("UPDATE unit SET text = text || ' ' WHERE id = (SELECT min(id) FROM unit)"); conn.commit(); conn.close()   # nothing any SQLite notices
    assert inst.installed(data_dir) is not None                            # the quick look still calls it sound
    assert inst.installed(data_dir, deep=True) is None                     # the harder look does not
    assert "up to date" in inst.update({}, data_dir)                       # the plain report takes the quick look
    assert "installed the snapshot of 2026-12-14" in inst.update({"install": True}, data_dir)   # asked to install, update repairs it
    assert store_mod.current().search("rechtspersoonlijkheid", on=date(2026, 12, 14))
    conn = sqlite3.connect(data_dir / "law.sqlite"); conn.execute("UPDATE unit SET text = text || ' ' WHERE id = (SELECT min(id) FROM unit)"); conn.commit(); conn.close()   # nothing any SQLite notices
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir)   # and so does setup, with the very same snapshot
    assert store_mod.current().search("rechtspersoonlijkheid", on=date(2026, 12, 14))

def test_the_harder_look_takes_any_changed_byte_and_a_missing_digest_for_damage(data_dir, published, latest):
    rel, _ = published(); inst.install_store(rel, data_dir); latest(rel)
    assert inst.installed(data_dir, deep=True) is not None
    conn = sqlite3.connect(data_dir / "law.sqlite")                        # one provision's text changed, nothing SQLite would notice
    conn.execute("UPDATE unit SET text = text || ' ' WHERE id = (SELECT min(id) FROM unit)"); conn.commit(); conn.close()
    assert inst.installed(data_dir, deep=True) is None
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir) and inst.installed(data_dir, deep=True) is not None
    (data_dir / inst.DIGEST_NAME).unlink()                                 # as after a crash between the two renames
    assert inst.installed(data_dir) is not None and inst.installed(data_dir, deep=True) is None
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir) and inst.installed(data_dir, deep=True) is not None
    (data_dir / inst.DIGEST_NAME).write_text("0" * 64)                     # a digest file that names something else
    assert inst.installed(data_dir, deep=True) is None

def test_a_store_that_calls_itself_newer_is_kept_only_when_it_is_as_installed(data_dir, published, latest):
    rel, _ = published(); inst.install_store(rel, data_dir); latest(rel)
    conn = sqlite3.connect(data_dir / "law.sqlite")                        # one changed character, as a storage fault could leave it
    conn.execute("UPDATE meta SET value = '3' WHERE key = 'schema_version'"); conn.commit(); conn.close()
    assert "installed the snapshot of 2026-12-14" in inst.setup({}, data_dir)          # not as installed: damage, and repaired
    newer = build_store(data_dir, schema_version=2)                        # helper: a store of a later schema, written where the store lives
    (data_dir / inst.DIGEST_NAME).write_text(hashlib.sha256(newer.read_bytes()).hexdigest())   # as its own installer left it
    with pytest.raises(StoreNewer):
        inst.installed(data_dir, deep=True)
    before = newer.read_bytes()
    assert "newer version of the specialist" in inst.setup({}, data_dir) and (data_dir / "law.sqlite").read_bytes() == before

def test_the_harder_look_waits_for_no_install_and_says_one_is_running(data_dir, published, latest):
    rel, _ = published(); inst.install_store(rel, data_dir); latest(rel)
    with holding_install_lock(data_dir):                                   # helper: another process holds the flock
        assert inst.installed(data_dir) is not None                        # the quick look takes no lock
        with pytest.raises(inst.InstallError, match="another install is running"):
            inst.installed(data_dir, deep=True)
        assert "another install is running" in inst.setup({}, data_dir)

def test_update_reports_and_installs_only_when_asked(data_dir, published, latest):
    a, _ = published(snapshot_date="2026-12-07"); inst.install_store(a, data_dir); latest(published(snapshot_date="2026-12-14")[0])
    assert "a newer snapshot is published: 2026-12-14" in inst.update({}, data_dir)
    assert store_mod.current().info.snapshot_date == "2026-12-07"
    assert "installed the snapshot of 2026-12-14" in inst.update({"install": True}, data_dir)
    assert "up to date" in inst.update({"install": True}, data_dir)

def test_update_says_plainly_when_the_release_cannot_be_read(data_dir, published, latest):
    a, _ = published(); inst.install_store(a, data_dir); latest(OSError("no route"))
    assert "could not check for a newer snapshot" in inst.update({"install": True}, data_dir)
```

- [ ] **Step 3: Run** — expected: FAIL.
- [ ] **Step 4: Implement `install.py`; wire `setup_law` and `update_law` in the server; remove the xfail mark in `tests/test_network_points.py`.**
- [ ] **Step 5: Run** — `python3 -m pytest tests/ -q` — expected: all pass, no xfail.
- [ ] **Step 6: Commit** — `git commit -m "law plugin: verified install and update of the store"`.
- [ ] **Step 7: Code review of Tasks 2 to 9.** Astra and Terra, `medium`, on the frozen commit, asked to reproduce against the real fixture files and a store they build themselves; fix, then re-review until both ship.
- [ ] **Step 8: Push the reviewed commit** — `git push origin main`, then `git ls-remote origin main` shows that commit and `gh run list -R bonzanni/casa-specialist-law -L 1` shows `tests` green on it. This is the commit Task 10 writes into `LAWCORE_REF`: the data repository's CI and the weekly workflow check the plugin out from GitHub at that commit, so it has to be there before it is named.

### Task 10: The official list of regulations, and polite fetching (`casa-law-data`: `build/inventory.py`, `build/fetch.py`)

**Files:**
- Create: `build/__init__.py`, `build/inventory.py`, `build/fetch.py`, `tests/conftest.py`, `LAWCORE_REF` (one line: a commit of `casa-specialist-law`)
- Create: `tests/fixtures/idlist_excerpt.xml` (the real `BWBIdList.xml` of 2026-12-16, kept outside the repository, cut to six `RegelingInfo` elements: `BWBR0003045`, `BWBR0031268`, one with two citation titles, one whose `VervalDatum` lies in the future, one that ended before 2010, and `BWBW5113`), `tests/fixtures/wti_head.xml` (the first 3,000 bytes of the real `BWBR0003045.WTI`), `tests/fixtures/modern_small.xml` and `manifest_modern_small.xml` (the plugin's two fixtures of `BWBR0046971`, copied)
- Modify: `.github/workflows/tests.yml` (check out `bonzanni/casa-specialist-law` at the commit in `LAWCORE_REF` into `lawcore-src`; `env: LAWCORE_PATH: ${{ github.workspace }}/lawcore-src`)
- Test: `tests/test_inventory.py`, `tests/test_fetch.py`

**Interfaces:**
- Consumes: `lawcore` from a checkout of `casa-specialist-law` at the commit named in `LAWCORE_REF`; `tests/conftest.py` and `build/__init__.py` put `$LAWCORE_PATH/plugins/law/server` on `sys.path`, default `../casa-specialist-law`, and fail with a clear message when `lawcore` is not there.
- Produces:

```python
# build/fetch.py
HOSTS = ("repository.officiele-overheidspublicaties.nl", "zoekservice.overheid.nl")
class Fetcher:
    requests: int; retried: int                      # totals, for the report of Task 13; they are not in the manifest
    def __init__(self, *, cache: Path | None = None, per_second: float = 5.0, retries: int = 3, user_agent: str = "casa-law-data")
    def get(self, url: str, *, max_bytes: int, timeout: float = 60.0) -> bytes
    #   https only, HOSTS only. A body whose length is not its Content-Length is a failed attempt and is tried again.
    #   Never cached: the list of regulations, version lists and WTI heads are fetched every time.
    def text(self, bwb_id: str, version: Version) -> Text
    #   the version's XML, passed through lawcore.official.accept; a refused digest is an OfficialError and is not tried again.
    #   With a cache directory the body is kept as <cache>/<bwb_id>_<label>_<fingerprint>_<first 16 hex of its sha512>.xml,
    #   written by rename, and served from there while the file still hashes to its name; accept runs on a cached body too.
    def forget(self, bwb_id: str, version: Version) -> None
    #   removes what the cache holds for this list entry (nothing to remove is fine). The build calls it for a text it could not
    #   use, so that the next run asks the source again and is not served the same body from the cache week after week.
    def head_of(self, url: str, until: bytes, *, max_bytes: int = 1024 * 1024) -> bytes   # reads until the marker, then stops
def wti_info(wti_head: bytes) -> tuple[str, list[str]]     # (issuing body, legal areas); ("", []) when the head has neither

# build/inventory.py
LIST_URL = "https://zoekservice.overheid.nl/BWBIdService/BWBIdList.xml.zip"
MAX_ZIP_BYTES = 64 * 1024 * 1024; MAX_XML_BYTES = 512 * 1024 * 1024; MAX_AGE_DAYS = 3
class InventoryError(Exception): ...
@dataclass(frozen=True)
class RegMeta:
    bwb_id: str; title: str; kind: str
    abbreviations: tuple[str, ...]; other_titles: tuple[str, ...]
    changed: str                    # DatumLaatsteWijziging, kept for the record only: no decision rests on it
    lapses_on: date | None          # VervalDatum: the first day it no longer applies
@dataclass(frozen=True)
class Inventory:
    generated_on: date; regs: dict[str, RegMeta]
    def to_sweep(self, today: date) -> dict[str, RegMeta]   # lapses_on is None or lapses_on > today
    def ended(self, today: date) -> dict[str, RegMeta]      # lapses_on <= today
def parse_inventory(zip_bytes: bytes, today: date) -> Inventory
def fetch_inventory(fetcher: Fetcher, today: date) -> Inventory
```

The list is one file, so it is whole or it is refused: nothing is paged. `parse_inventory` raises `InventoryError` for: not a zip; no member `BWBIdList.xml`; a member whose declared size is over `MAX_XML_BYTES`, refused from the zip's directory entry before the member is opened; a member that cannot be read whole (`zipfile` reads no further than the declared size, and fails when the member holds something else); XML that does not parse; a root that is not `BWBIdServiceResultaat`; a missing or unreadable `GegenereerdOp`, or one more than `MAX_AGE_DAYS` before `today`; a `RegelingInfo` without a `BWBId`, or with one that `lawcore.official.manifest_url` refuses; the same `BWBId` twice; a `VervalDatum` that is not a date; no regulation at all.

`title` is the `titel` of the `Citeertitel` with status `officieel` and the latest `InwerkingtredingsDatum`; when none is official, the latest of any status; when there is none, `OfficieleTitel`. `other_titles` are `OfficieleTitel` when it differs from `title`, the other citation titles and the unofficial titles, without repeats, in that order. `kind` is `RegelingSoort`.

`VervalDatum` is the first day a regulation no longer applies: in all 400 sampled version lists it is the regulation's own withdrawal date, and no withdrawn regulation's last version ran to that day or past it with an end date. So a regulation whose `lapses_on` is today has ended, and one whose `lapses_on` is still to come is swept until its last day.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_inventory.py
TODAY = date(2026, 12, 16)
def zipped(xml: bytes, name="BWBIdList.xml") -> bytes: ...            # helper
REAL = zipped((FIX / "idlist_excerpt.xml").read_bytes())

def test_the_real_excerpt():
    v = inv.parse_inventory(REAL, TODAY)
    assert v.generated_on == date(2026, 12, 16) and len(v.regs) == 6
    bw2 = v.regs["BWBR0003045"]
    assert (bw2.title, bw2.kind, bw2.abbreviations, bw2.lapses_on) == ("Burgerlijk Wetboek Boek 2", "wet", ("BW", "BW Boek 2", "BW2"), None)
    assert bw2.other_titles == ("Burgerlijk Wetboek Boek 2, Rechtspersonen", "Nieuw Burgerlijk Wetboek Boek 2")
    assert v.regs["BWBR0031268"].lapses_on == date(2014, 7, 4) and v.regs["BWBR0031268"].kind == "beleidsregel"
    assert "BWBW5113" in v.regs

def test_what_is_swept_and_what_has_ended():
    v = inv.parse_inventory(REAL, TODAY)
    assert "BWBR0003045" in v.to_sweep(TODAY) and "BWBR0031268" in v.ended(TODAY)
    assert set(v.to_sweep(TODAY)) | set(v.ended(TODAY)) == set(v.regs) and not set(v.to_sweep(TODAY)) & set(v.ended(TODAY))
    coming = next(m for m in v.regs.values() if m.lapses_on and m.lapses_on > TODAY)
    assert coming.bwb_id in v.to_sweep(TODAY) and coming.bwb_id in v.to_sweep(coming.lapses_on - timedelta(days=1))
    assert coming.bwb_id in v.ended(coming.lapses_on)                  # the first day it no longer applies

def test_the_official_citation_title_wins_and_the_latest_of_them():
    v = inv.parse_inventory(zipped(idlist([reg("BWBR0000001", official="Lange officiele titel",
        citations=[("Oude naam", "officieel", "2001-01-01"), ("Nieuwe naam", "officieel", "2014-01-01"), ("Bijnaam", "redactioneel", "2020-01-01")])])), TODAY)
    m = v.regs["BWBR0000001"]
    assert m.title == "Nieuwe naam" and m.other_titles == ("Lange officiele titel", "Oude naam", "Bijnaam")

@pytest.mark.parametrize("data, message", [
    (b"<html>503</html>", "zip"),
    (zipped(b"<x/>", name="other.xml"), "BWBIdList.xml"),
    (zipped(b"<html/>"), "root"),
    (zipped(idlist([reg("BWBR0000001")], generated="2026-12-10")), "older than"),
    (zipped(idlist([reg("BWBR0000001")], generated="")), "GegenereerdOp"),
    (zipped(idlist([reg("BWBR0000001"), reg("BWBR0000001")])), "twice"),
    (zipped(idlist([reg("not an id")])), "identifier"),
    (zipped(idlist([reg("BWBR0000001", lapses="soon")])), "VervalDatum"),
    (zipped(idlist([])), "no regulation"),
    (zipped(idlist([reg("BWBR0000001")])[:-40]), "parse"),
])
def test_a_list_that_is_not_whole_and_fresh_is_refused(data, message):
    with pytest.raises(inv.InventoryError, match=message):
        inv.parse_inventory(data, TODAY)

def test_a_member_larger_than_the_cap_is_refused_before_it_is_read(monkeypatch):
    monkeypatch.setattr(inv, "MAX_XML_BYTES", 100)
    def opened(*a, **k): raise AssertionError("the member was opened")
    monkeypatch.setattr(zipfile.ZipFile, "open", opened); monkeypatch.setattr(zipfile.ZipFile, "read", opened)
    with pytest.raises(inv.InventoryError, match="too large"):
        inv.parse_inventory(REAL, TODAY)                # the size declared in the zip's directory is enough to refuse

def test_a_member_that_holds_more_than_its_entry_declares_is_refused():
    data = bytearray(zipped(idlist([reg("BWBR0000001")])))
    at = data.rindex(b"PK\x01\x02"); data[at + 24:at + 28] = (50).to_bytes(4, "little")      # the zip's directory now declares 50 bytes
    with pytest.raises(inv.InventoryError):             # zipfile reads no further than the declared size and then fails its own check
        inv.parse_inventory(bytes(data), TODAY)

def test_the_list_is_fetched_whole_in_one_request_and_never_from_a_cache(tmp_path, serving_urls):
    f = fetch.Fetcher(cache=tmp_path, per_second=1000); served = serving_urls({inv.LIST_URL: REAL})
    inv.fetch_inventory(f, TODAY); inv.fetch_inventory(f, TODAY)
    assert served.requests == [inv.LIST_URL, inv.LIST_URL]

# tests/test_fetch.py
def test_fetcher_refuses_other_hosts_and_plain_http():
    f = fetch.Fetcher()
    for url in ["http://repository.officiele-overheidspublicaties.nl/x", "https://example.org/x", "https://zoekservice.overheid.nl.example.org/x"]:
        with pytest.raises(ValueError):
            f.get(url, max_bytes=10)

def test_fetcher_retries_then_gives_up_and_counts(flaky):
    f = fetch.Fetcher(retries=3, per_second=1000)
    assert f.get(flaky(fail_times=2), max_bytes=100) == b"ok" and (f.requests, f.retried) == (3, 2)
    with pytest.raises(OSError):
        fetch.Fetcher(retries=3, per_second=1000).get(flaky(fail_times=3), max_bytes=100)

BODY = (FIX / "modern_small.xml").read_bytes()
def small(**kw):                                       # the real list entry of that text, with fields replaced
    _, (v,) = versions.parse_manifest((FIX / "manifest_modern_small.xml").read_bytes()); return dataclasses.replace(v, **kw)

def test_only_version_texts_are_cached_and_under_their_list_entry(tmp_path, counting):
    f = fetch.Fetcher(cache=tmp_path, per_second=1000); url = counting(BODY)               # helper: serves BODY at any URL, counts requests
    f.get(url, max_bytes=10**6); f.get(url, max_bytes=10**6); assert counting.requests == 2          # a plain get is never cached
    assert f.text("BWBR0046971", small()).digest_checked is True and f.text("BWBR0046971", small()).data == BODY
    assert counting.requests == 3 and len(list(tmp_path.iterdir())) == 1
    f.text("BWBR0046971", small(changed="2026-12-15T06:00:00+01:00", listed_sha512=small().listed_sha512))
    assert counting.requests == 4                                                                    # the entry changed: read again

def test_a_cached_body_that_no_longer_hashes_to_its_name_is_fetched_again(tmp_path, counting):
    f = fetch.Fetcher(cache=tmp_path, per_second=1000); counting(BODY)
    f.text("BWBR0046971", small()); (cached,) = tmp_path.iterdir(); cached.write_bytes(b"damaged")
    assert f.text("BWBR0046971", small()).data == BODY and counting.requests == 2

def test_a_forgotten_body_is_fetched_again(tmp_path, counting):
    f = fetch.Fetcher(cache=tmp_path, per_second=1000); counting(BODY)
    f.text("BWBR0046971", small()); f.forget("BWBR0046971", small()); assert list(tmp_path.iterdir()) == []
    f.forget("BWBR0046971", small())                                       # nothing to remove is fine
    assert f.text("BWBR0046971", small()).data == BODY and counting.requests == 2

def test_a_refused_digest_is_not_tried_again_and_an_old_entry_is_accepted_unchecked(counting):
    f = fetch.Fetcher(per_second=1000); counting(BODY)
    with pytest.raises(official.OfficialError, match="digest"):
        f.text("BWBR0046971", small(listed_sha512="00" * 64))
    assert counting.requests == 1
    assert f.text("BWBR0046971", small(listed_sha512="00" * 64, changed="2017-10-20T10:00:00+02:00")).digest_checked is False

def test_a_body_shorter_than_its_content_length_is_tried_again(short_then_whole):
    f = fetch.Fetcher(retries=3, per_second=1000)
    assert f.get(short_then_whole(BODY), max_bytes=10**6) == BODY and (f.requests, f.retried) == (2, 1)

def test_the_issuing_body_and_areas_from_the_head_of_a_wti():
    assert fetch.wti_info((FIX / "wti_head.xml").read_bytes()) == ("Veiligheid en Justitie", ["Ondernemingspraktijk"])
    assert fetch.wti_info(b"<wetstechnische-informatie><algemene-informatie/>") == ("", [])
```

- [ ] **Step 2: Run** — `python3 -m pytest tests/ -q` — expected: FAIL, modules missing.
- [ ] **Step 3: Implement both modules.** `head_of` for a WTI is called with `until=b"</algemene-informatie>"`; `wti_info` reads `eerstverantwoordelijke` and every `rechtsgebied/hoofdgebied` from what came before the marker.
- [ ] **Step 4: Run** — expected: all pass.
- [ ] **Step 5: Commit** — `git commit -m "build: the official list of regulations; polite fetching"`.

### Task 11: Bringing the store up to date and reconciling (`build/assemble.py`)

**Files:**
- Create: `build/assemble.py`
- Test: `tests/test_assemble.py`

**Interfaces:**
- Consumes: `Inventory`, `RegMeta`, `Fetcher`, `wti_info` (Task 10); `lawcore.versions`, `lawcore.bwbxml`, `lawcore.schema`, `lawcore.official.manifest_url`, `OfficialError` (plugin Tasks 2 to 5).
- Produces:

```python
class BuildError(Exception): ...
@dataclass(frozen=True)
class RegResult:
    bwb_id: str; rows: frozenset[VersionRow]; units: int      # rows: the versions written, each with its stored_span as its dates
    fetched: int; unchecked: int                              # texts fetched in this run; of those, without a usable digest
    without_text: tuple[str, ...]                             # "<bwb_id> <label>" per version the source offers no text for; "<bwb_id>" when it has no current or coming version
    disagrees: bool                                           # its own list gives another withdrawal date than the list of regulations
    ended_on: str | None                                      # what was written to its row
    fields: tuple[str, ...] = ()                              # Work.fields of its list
    overlaps: bool = False                                    # two visible versions of its list share a day; for the report
@dataclass(frozen=True)
class Summary:
    swept: int; texts_fetched: int; ended: int; removed: int; digest_unchecked: int
    without_text: tuple[str, ...]; disagreements: tuple[str, ...]; results: tuple[RegResult, ...]
    list_fields: dict[str, int]                               # each field name the swept regulations' lists gave (RegResult.fields), with how many lists; for the report, not the manifest
    field_examples: dict[str, tuple[str, ...]]                # per field name, the identifiers of up to three regulations that carry it, lowest first
    overlapping: tuple[str, ...] = ()                         # the identifiers of the swept regulations whose result says `overlaps`, sorted; for the report
def update_regulation(conn, meta: RegMeta, fetcher: Fetcher, today: date, *, reuse_texts: bool) -> RegResult
def record_ended(conn, meta: RegMeta) -> None
def assemble(conn, inventory: Inventory, fetcher: Fetcher, today: date, *, reuse_texts: bool, workers: int = 4) -> Summary
def reconcile(conn, inventory: Inventory, today: date, results: Iterable[RegResult]) -> None      # BuildError
```

`update_regulation` (a regulation in `inventory.to_sweep`): fetch and parse its version list, always. The list must be this regulation's: `work.bwb_id != meta.bwb_id` is a `BuildError` ("<bwb_id>: the version list served is that of <other>"), before anything is written. Every text is parsed with the regulation's identifier and the label of the version asked for (`parse_toestand(..., bwb_id=, version_date=, label=)`, Task 3), so the text of another version, the same day's other one included, is "another document". A version's text that cannot be used (it does not parse, it is the text of another version, or the units written differ from the units parsed) is a `BuildError` as before, and `fetcher.forget(bwb_id, version)` is called first, so a body the cache holds cannot fail the same way on every later run. The versions to hold are those of `current_and_future(work, versions, today)` for which `stored_span(v, versions, today)` (Task 2) gives days, and each is written with those days as its `valid_from` and `valid_to`: the build hands `put_version` and `refresh_version` the version with the two dates replaced (`dataclasses.replace`; the fingerprint does not depend on them), and the same dates go into the result's `rows`. So the store holds a version for the days on which the list gives that version and no other, worked out here, where the whole list is at hand (Task 6). A version all of whose days from today on are also another's is not held, and a regulation can then be without any version in the store: its result says `overlaps`, it is named in the summary's `overlapping`, and it is not put in `without_text`, which is about texts the source does not offer. A version with a contested stretch still to come is held up to the day before it; what follows arrives with the build of the week it begins. Without overlapping versions the days are the listed ones. For each version held: when `reuse_texts` and the store holds that label with the same `fingerprint`, `refresh_version`, which rewrites its dates without fetching; when the version has no XML, `put_version(parsed=None, text_sha512="")`; otherwise `fetcher.text`, then `parse_toestand(text.data, bwb_id=..., version_date=<the label's date>, label=<the label>)`, then `put_version`, whose return value must equal `len(parsed.units)`. Then `drop_versions` for every other label. The issuing body and legal areas come from the head of the WTI, fetched when the store has no row for the regulation yet or its stored `wti_changed` is not the `work.wti_changed` the list gives now; otherwise the stored values are kept. So a change of ministry reaches the store although no text changed. `put_regulation` with title, kind, abbreviations and other titles from `meta`, `wti_changed` and `spent_on` (`work.spent`) from the list, and `ended_on` the day before the earlier of `meta.lapses_on` and the regulation's own `work.ends`, whichever are given, else empty. When `work.withdrawn` is not `meta.lapses_on`, the versions still follow its own list (one that says "withdrawn" leaves no version), the result says `disagrees`, and because `ended_on` took the earlier of the two days, search and offline reads stop at the earliest end either official source gives, as a verified read does. A version list or a text that cannot be fetched, a refused digest, or a list or text that does not parse raises `BuildError` naming the regulation and the label.

`record_ended` (a regulation in `inventory.ended`): no request. It drops the regulation's versions and writes its row with `ended_on` the day before `lapses_on`, keeping a stored issuing body and areas. A regulation's end date always comes from the list of regulations, in a first build and in every later one, so two runs cannot give it two dates.

`assemble`, in order: `record_ended` for every ended regulation; `update_regulation` for every regulation to sweep, collecting every failure and raising one `BuildError` that lists them all if there is any; every regulation in the store that the inventory does not name is deleted with its versions and counted as `removed`; `reconcile`.

`reconcile` raises `BuildError` unless all of these hold: the store's regulation identifiers are exactly the inventory's; there is one result for every regulation in `inventory.to_sweep(today)` and none for any other; for each result, `schema.version_rows(conn, [bwb_id])` equals its `rows`, dates included; no regulation in `inventory.ended(today)` has a version row; a regulation in `inventory.ended(today)` has `ended_on` the day before its `lapses_on`; a swept one has what its result says: the day before the earlier of `lapses_on` and its own list's end, or empty when neither is given.

Because every regulation to sweep is asked for its version list on every run, nothing depends on a record of what changed: a change one run did not see (it happened after that regulation was read, or after the day's list was generated) is seen by the next.

`reuse_texts` is false when the store being updated was written by another parser (Task 12 decides it from `parser_revision`): then every text is fetched and parsed again, so a corrected parser reaches every stored text in the next build, not only the texts whose source happened to change.

What the official data itself lacks is stored as that and reported, never treated as a failure: a version the source offers no text for (a version row without units), a regulation to sweep with no current or coming version, and a disagreement between the two official sources about a withdrawal. Task 12 puts the three lists in the manifest and bounds them.

- [ ] **Step 1: Design-attack round before any code of this task.** Astra (`high`) and Terra (`medium`), with this task, Tasks 10 and 12 and the design's section 7.4: find a sequence of events in which a snapshot is published while a regulation in force, or one of its current or coming versions, is missing, stale or wrongly dated in the store, or a withdrawn one is still presented as in force. Fold findings in before Step 2.
- [ ] **Step 2: Write the failing tests**

```python
# tests/test_assemble.py   (helper `official`: a fake of the two hosts; official.regulation(id, versions=[...], lapses=None,
#  title=..., xml=True, entry_changed=<stamp>, listed_digest=<hex>, withdrawn_in_own_list=<date, default: lapses>) sets what the
#  list of regulations and that regulation's version list say; official.inventory(today) parses the fake list;
#  official.requests records every URL)
D14, D21, D28 = date(2026, 12, 14), date(2026, 12, 21), date(2026, 12, 28)
def build(conn, official, today, reuse_texts=True, cache=None):
    fetcher = official.fetcher if cache is None else official.fetcher_keeping(cache)   # helper: a Fetcher on the same fake source with this cache folder
    return asm.assemble(conn, official.inventory(today), fetcher, today, reuse_texts=reuse_texts)

def test_current_and_future_versions_are_written(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "2026-12-31"), ("2027-01-01_0", "2027-01-01", "9999-12-31")])
    s = build(conn, official, D14)
    assert {(r[1], r[2], r[3]) for r in s.results[0].rows} == {("2025-01-01_0", "2025-01-01", "2026-12-31"), ("2027-01-01_0", "2027-01-01", "9999-12-31")}
    assert schema.version_rows(conn) == set(s.results[0].rows) and (s.swept, s.texts_fetched, s.digest_unchecked) == (1, 2, 0)
    assert (s.without_text, s.disagreements) == ((), ())

def test_every_regulation_in_force_is_asked_for_its_version_list_on_every_run(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    official.regulation("BWBR0031268", versions=[("2012-01-01_1", "2012-01-01", "9999-12-31")])
    build(conn, official, D14); official.requests.clear()
    s = build(conn, official, D21)
    assert sorted(u for u in official.requests if u.endswith("manifest.xml")) == [manifest_url("BWBR0003045"), manifest_url("BWBR0031268")]
    assert s.texts_fetched == 0 and not any(u.endswith(".xml") and "manifest" not in u for u in official.requests)

def test_a_change_the_list_of_regulations_does_not_announce_is_still_seen(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    build(conn, official, D14)
    official.regulation("BWBR0003045", keep_changed_date=True,          # DatumLaatsteWijziging does not move
                        versions=[("2025-01-01_0", "2025-01-01", "2026-12-31"), ("2027-01-01_0", "2027-01-01", "9999-12-31")])
    s = build(conn, official, D21)
    assert s.texts_fetched == 1                                          # only the new version's text
    assert {(r[1], r[3]) for r in schema.version_rows(conn)} == {("2025-01-01_0", "2026-12-31"), ("2027-01-01_0", "9999-12-31")}

def test_a_successor_is_taken_back_and_the_unchanged_text_is_open_again(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "2026-12-31"), ("2027-01-01_0", "2027-01-01", "9999-12-31")])
    build(conn, official, D14)
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    build(conn, official, D21)
    assert {(r[1], r[3]) for r in schema.version_rows(conn)} == {("2025-01-01_0", "9999-12-31")}

def test_a_republished_version_is_replaced(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    build(conn, official, D14)
    official.republish("BWBR0003045", "2025-01-01_0", marker="NIEUWE TEKST")       # a new text and a new list entry
    build(conn, official, D21)
    assert conn.execute("SELECT COUNT(*) FROM unit WHERE text LIKE '%NIEUWE TEKST%'").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM version").fetchone()[0] == 1

def test_an_ended_regulation_is_recorded_from_the_list_without_a_request(conn, official):
    official.regulation("BWBR0000009", versions=[("2001-01-01_0", "2001-01-01", "2014-07-03")], lapses="2014-07-04")
    official.requests.clear(); s = build(conn, official, D14)
    assert conn.execute("SELECT ended_on FROM regulation WHERE bwb_id='BWBR0000009'").fetchone()[0] == "2014-07-03"
    assert (s.ended, s.swept) == (1, 0) and [u for u in official.requests if "BWBR0000009" in u] == []

def test_a_regulation_that_ends_between_two_runs_loses_its_text_and_keeps_its_row(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    build(conn, official, D14)
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "2026-12-17")], lapses="2026-12-18")
    build(conn, official, D21)
    assert conn.execute("SELECT ended_on, authority FROM regulation").fetchone() == ("2026-12-17", "Veiligheid en Justitie")
    assert conn.execute("SELECT COUNT(*) FROM unit").fetchone()[0] == 0 and schema.version_rows(conn) == set()

def test_the_first_day_out_of_force_is_today_and_its_last_version_is_still_open(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")], lapses="2026-12-14")
    for today in (D14, D21):                                             # this run and the next give the same end
        s = build(conn, official, today)
        assert (s.swept, s.ended) == (0, 1) and schema.version_rows(conn) == set()
        assert conn.execute("SELECT ended_on FROM regulation").fetchone()[0] == "2026-12-13"

def test_a_withdrawal_still_to_come_keeps_the_text_until_its_last_day(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")], lapses="2026-12-20")
    s = build(conn, official, D14)
    assert s.swept == 1 and len(schema.version_rows(conn)) == 1 and conn.execute("SELECT ended_on FROM regulation").fetchone()[0] == "2026-12-19"
    s = build(conn, official, D21)
    assert s.ended == 1 and schema.version_rows(conn) == set() and conn.execute("SELECT ended_on FROM regulation").fetchone()[0] == "2026-12-19"

def test_when_the_two_official_sources_disagree_its_own_list_decides_its_versions_and_it_is_reported(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")], lapses=None, withdrawn_in_own_list="2026-12-01")
    s = build(conn, official, D14)
    assert schema.version_rows(conn) == set() and (s.disagreements, s.without_text) == (("BWBR0003045",), ("BWBR0003045",))
    assert conn.execute("SELECT ended_on FROM regulation").fetchone()[0] == "2026-11-30"

def test_a_withdrawal_only_its_own_list_knows_still_ends_what_search_shows(conn, official, tmp_path):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")], lapses=None, withdrawn_in_own_list="2026-12-20")
    s = build(conn, official, D14)
    assert len(schema.version_rows(conn)) == 1 and s.disagreements == ("BWBR0003045",)
    assert conn.execute("SELECT ended_on FROM regulation").fetchone()[0] == "2026-12-19"
    st = Store(finalized(conn, tmp_path))                      # helper: finalize and return the file's path
    assert st.version_on("BWBR0003045", D14).valid_to == date(2026, 12, 19) and st.version_on("BWBR0003045", D21) is None
    assert st.search("de", on=D21) == []

def test_a_version_the_source_offers_no_text_for_is_stored_as_that(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")], xml=False)
    s = build(conn, official, D14)
    assert (s.without_text, s.texts_fetched) == (("BWBR0003045 2025-01-01_0",), 0)
    assert len(schema.version_rows(conn)) == 1 and conn.execute("SELECT COUNT(*) FROM unit").fetchone()[0] == 0

def test_the_store_claims_no_day_that_two_versions_cover(conn, official, tmp_path):    # a fourth value in a version is its seen_from
    official.regulation("BWBR0003045", versions=[("2026-01-01_0", "2026-01-01", "9999-12-31", "2025-11-01"),
                                                 ("2026-02-01_0", "2026-02-01", "2026-03-31", "2025-12-01")])     # two months, now past
    summary = build(conn, official, D14)
    assert {(r[1], r[2], r[3]) for r in schema.version_rows(conn)} == {("2026-01-01_0", "2026-04-01", "9999-12-31")}
    assert summary.overlapping == ("BWBR0003045",) and [r.bwb_id for r in summary.results if r.overlaps] == ["BWBR0003045"]
    st = Store(finalized(conn, tmp_path))
    assert st.version_on("BWBR0003045", date(2026, 2, 15)) is None and st.search("de", on=date(2026, 2, 15)) == []
    assert [(x.label, x.valid_from) for x in st.versions("BWBR0003045")] == [("2026-01-01_0", date(2026, 4, 1))]

def test_a_contested_stretch_still_to_come_ends_what_the_store_holds(conn, official):
    official.regulation("BWBR0003045", versions=[("2026-01-01_0", "2026-01-01", "9999-12-31", "2025-11-01"),
                                                 ("2027-02-01_0", "2027-02-01", "2027-02-28", "2026-12-01")])
    build(conn, official, D14)
    assert {(r[1], r[2], r[3]) for r in schema.version_rows(conn)} == {("2026-01-01_0", "2026-01-01", "2027-01-31")}

def test_a_regulation_whose_versions_all_compete_has_no_version_in_the_store(conn, official):
    official.regulation("BWBR0003045", versions=[("2026-01-01_0", "2026-01-01", "9999-12-31", "2025-11-01"),
                                                 ("2026-01-10_0", "2026-01-10", "9999-12-31", "2025-10-01")])     # both open-ended
    summary = build(conn, official, D14)
    assert schema.version_rows(conn, ["BWBR0003045"]) == set() and summary.overlapping == ("BWBR0003045",)
    assert not any("BWBR0003045" in w for w in summary.without_text)

def test_the_day_a_regulation_is_spent_is_stored_and_follows_the_list(conn, official):      # official.regulation(..., spent=<date>) puts datum_materiele_uitwerking in its list
    one = [("2025-01-01_0", "2025-01-01", "9999-12-31")]
    official.regulation("BWBR0003045", versions=one, spent="2026-01-01"); s = build(conn, official, D14)
    assert conn.execute("SELECT spent_on, ended_on FROM regulation").fetchone() == ("2026-01-01", None) and len(schema.version_rows(conn)) == 1
    assert s.list_fields["datum_materiele_uitwerking"] == 1 and s.field_examples["datum_materiele_uitwerking"] == ("BWBR0003045",)
    assert s.results[0].fields and set(s.results[0].fields) == set(s.list_fields)
    official.regulation("BWBR0003045", versions=one); build(conn, official, D21)
    assert conn.execute("SELECT spent_on FROM regulation").fetchone()[0] == ""

def test_a_text_that_appears_or_goes_is_never_reused_as_unchanged(conn, official):
    one = [("2025-01-01_0", "2025-01-01", "9999-12-31")]
    official.regulation("BWBR0003045", versions=one, xml=False); build(conn, official, D14)
    official.regulation("BWBR0003045", versions=one); s = build(conn, official, D21)          # the same entry now offers a text
    assert s.texts_fetched == 1 and conn.execute("SELECT COUNT(*) FROM unit").fetchone()[0] > 0
    official.regulation("BWBR0003045", versions=one, xml=False); s = build(conn, official, D28)
    assert s.without_text == ("BWBR0003045 2025-01-01_0",) and conn.execute("SELECT COUNT(*) FROM unit").fetchone()[0] == 0
    assert len(schema.version_rows(conn)) == 1 and conn.execute("SELECT text_sha512 FROM version").fetchone()[0] == ""

def test_a_text_without_a_usable_digest_is_accepted_and_counted(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")],
                        entry_changed="2017-10-20T10:00:00+02:00", listed_digest="00" * 64)
    s = build(conn, official, D14)
    assert (s.texts_fetched, s.digest_unchecked) == (1, 1) and conn.execute("SELECT COUNT(*) FROM unit").fetchone()[0] > 0

def test_a_corrected_parser_reaches_texts_whose_source_did_not_change(conn, official, monkeypatch):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    real = bwbxml.parse_toestand
    monkeypatch.setattr(bwbxml, "parse_toestand", lambda data, **kw: without_last_unit(real(data, **kw)))   # helper: a faulty parser
    build(conn, official, D14); n = conn.execute("SELECT COUNT(*) FROM unit").fetchone()[0]
    monkeypatch.undo()
    assert build(conn, official, D21).texts_fetched == 0                 # same source, texts kept: the fault is still there
    assert conn.execute("SELECT COUNT(*) FROM unit").fetchone()[0] == n
    s = build(conn, official, D21, reuse_texts=False)                    # what a build with another parser revision does
    assert s.texts_fetched == 1 and conn.execute("SELECT COUNT(*) FROM unit").fetchone()[0] == n + 1

def test_a_regulation_that_left_the_list_is_removed(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    official.regulation("BWBR0031268", versions=[("2012-01-01_1", "2012-01-01", "9999-12-31")])
    build(conn, official, D14); official.forget("BWBR0031268")
    s = build(conn, official, D21)
    assert s.removed == 1 and [r[0] for r in conn.execute("SELECT bwb_id FROM regulation")] == ["BWBR0003045"]
    assert {r[0] for r in schema.version_rows(conn)} == {"BWBR0003045"}

def test_the_issuing_body_is_read_again_when_its_file_changed_and_only_then(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    build(conn, official, D14); assert sum(u.endswith(".WTI") for u in official.requests) == 1
    official.requests.clear(); build(conn, official, D21)
    assert sum(u.endswith(".WTI") for u in official.requests) == 0
    assert conn.execute("SELECT authority FROM regulation").fetchone()[0] == "Veiligheid en Justitie"
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")],
                        wti_changed="2026-12-22T05:00:00+01:00", authority="Financiën")       # the ministry changed; no text did
    official.requests.clear(); s = build(conn, official, date(2026, 12, 28))
    assert sum(u.endswith(".WTI") for u in official.requests) == 1 and s.texts_fetched == 0
    assert conn.execute("SELECT authority, wti_changed FROM regulation").fetchone() == ("Financiën", "2026-12-22T05:00:00+01:00")
    official.requests.clear(); build(conn, official, date(2027, 1, 4)); assert sum(u.endswith(".WTI") for u in official.requests) == 0

def test_names_follow_the_list_of_regulations(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    build(conn, official, D14)
    official.regulation("BWBR0003045", title="Burgerlijk Wetboek Boek 2 (nieuw)", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    build(conn, official, D21)
    assert conn.execute("SELECT title FROM regulation").fetchone()[0] == "Burgerlijk Wetboek Boek 2 (nieuw)"

@pytest.mark.parametrize("failure", ["manifest_500", "manifest_html", "xml_500", "xml_digest_differs_on_a_recent_entry", "xml_truncated",
                                     "xml_shorter_than_its_content_length", "xml_of_another_version", "future_version_xml_500",
                                     "manifest_of_another_regulation",
                                     "units_written_differ", "wti_500"])
def test_any_failure_fails_the_whole_build_and_names_it(conn, official, failure):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "2026-12-31"), ("2027-01-01_0", "2027-01-01", "9999-12-31")])
    official.regulation("BWBR0031268", versions=[("2012-01-01_1", "2012-01-01", "9999-12-31")])
    official.fail("BWBR0003045", failure)
    with pytest.raises(asm.BuildError, match="BWBR0003045"):
        build(conn, official, D14)

def test_the_same_days_other_version_served_for_the_one_asked_fails_the_build(conn, official):
    official.regulation("BWBR0031268", versions=[("2012-01-01_1", "2012-01-01", "9999-12-31")],
                        entry_changed="2017-10-20T10:00:00+02:00", listed_digest="00" * 64)    # no digest to tell: only the document's own identity can
    official.fail("BWBR0031268", "xml_of_the_same_days_other_version")       # the whole text, its root saying .../BWBR0031268/2012-01-01/0
    with pytest.raises(asm.BuildError, match="BWBR0031268"):
        build(conn, official, D14)
    assert conn.execute("SELECT COUNT(*) FROM version WHERE bwb_id='BWBR0031268'").fetchone()[0] == 0

def test_a_text_that_cannot_be_used_does_not_stay_in_the_cache(conn, official, tmp_path):
    official.regulation("BWBR0031268", versions=[("2012-01-01_1", "2012-01-01", "9999-12-31")],
                        entry_changed="2017-10-20T10:00:00+02:00", listed_digest="00" * 64)    # too old for its digest to be checked: the body reaches the cache
    official.fail("BWBR0031268", "xml_truncated")
    with pytest.raises(asm.BuildError, match="BWBR0031268"):
        build(conn, official, D14, cache=tmp_path)                         # helper: the Fetcher of this build keeps its texts in this folder
    assert list(tmp_path.iterdir()) == []
    official.mend("BWBR0031268")                                           # helper: the source serves the whole text again
    assert build(conn, official, D21, cache=tmp_path).texts_fetched == 1

@pytest.mark.parametrize("damage, message", [
    ("UPDATE version SET valid_to='2026-12-31' WHERE bwb_id='BWBR0003045'", "2025-01-01_0"),
    ("DELETE FROM version WHERE bwb_id='BWBR0003045'", "BWBR0003045"),
    ("DELETE FROM regulation WHERE bwb_id='BWBR0000009'", "BWBR0000009"),
    ("INSERT INTO regulation(bwb_id, title) VALUES ('BWBR0000777', 'x')", "BWBR0000777"),
    ("INSERT INTO version(bwb_id, label, valid_from, valid_to, seen_from, fingerprint, text_sha512) "
     "VALUES ('BWBR0000009', '2001-01-01_0', '2001-01-01', '9999-12-31', '2001-01-01', 'ab', '')", "BWBR0000009"),
    ("UPDATE regulation SET ended_on='2014-07-01' WHERE bwb_id='BWBR0000009'", "BWBR0000009"),
    ("UPDATE regulation SET ended_on='2026-12-01' WHERE bwb_id='BWBR0003045'", "BWBR0003045"),
])
def test_reconcile_names_what_does_not_match(conn, official, damage, message):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    official.regulation("BWBR0000009", versions=[("2001-01-01_0", "2001-01-01", "2014-07-03")], lapses="2014-07-04")
    s = build(conn, official, D14); conn.execute(damage)
    with pytest.raises(asm.BuildError, match=message):
        asm.reconcile(conn, official.inventory(D14), D14, s.results)

def test_reconcile_wants_a_result_for_every_regulation_to_sweep(conn, official):
    official.regulation("BWBR0003045", versions=[("2025-01-01_0", "2025-01-01", "9999-12-31")])
    official.regulation("BWBR0031268", versions=[("2012-01-01_1", "2012-01-01", "9999-12-31")])
    s = build(conn, official, D14)
    with pytest.raises(asm.BuildError, match="BWBR0031268"):
        asm.reconcile(conn, official.inventory(D14), D14, [r for r in s.results if r.bwb_id != "BWBR0031268"])
```

- [ ] **Step 3: Run** — expected: FAIL.
- [ ] **Step 4: Implement `assemble.py`.**
- [ ] **Step 5: Run** — expected: all pass.
- [ ] **Step 6: Commit** — `git commit -m "build: sweep every regulation, fail closed, reconcile"`.

### Task 12: Publishing a snapshot and the weekly workflow

**Files:**
- Create: `build/publish.py`, `build/__main__.py`, `.github/workflows/weekly.yml`, `manifests/.gitkeep`, `central-laws.txt`
- Test: `tests/test_publish.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: Tasks 10 and 11; `schema.finalize`, `check_store`, `StoreInfo`; the plugin's `install.install_store` (from the same `lawcore` checkout, in tests only).
- Produces:

```python
# build/publish.py
def fresh_text_check(store: Path, fetcher: Fetcher, n: int = 20, seed: int | None = None) -> None
#   draws n units, fetches their version's XML again, parses it, and requires the same text; BuildError otherwise.
#   A Fetcher that has a cache directory is refused with ValueError: this check must read the source.
def publication_checks(store: Path, previous: StoreInfo | None, central: list[str], today: date) -> StoreInfo   # BuildError
#   previous: check_store of the store this run started from; None for a fresh build
def package(store: Path, out_dir: Path, *, lawcore_ref: str, summary: Summary) -> dict
#   check_store(store, index=True); writes out_dir/law.sqlite.xz and out_dir/manifest.json; returns the manifest (fields listed in plugin Task 9)
def release_tag(manifest: dict) -> str     # "snapshot-" + built_at without "-" and ":", e.g. "snapshot-20261214T030512Z"
class Releases(Protocol):                           # the two things publication needs from GitHub
    def latest_manifest(self) -> dict | None        # the manifest.json of the latest release, read now; None when the repository has no release
    def create(self, tag: str, files: list[Path]) -> None
class GhReleases:                                   # the real one, through the gh command line; never used by a test
    #   latest_manifest: `gh release list --exclude-drafts --limit 1 --json tagName` (empty: None), then
    #                    `gh release download <tag> --pattern manifest.json --dir <a temp dir>`
    #   create:          `gh release create <tag> <files> --latest --title <tag> --notes <one line>`
def release(out: Path, base: dict | None, releases: Releases) -> str
#   reads out/manifest.json and asks releases.latest_manifest() now. Unless that is the base (the same built_at; or none, with base None)
#   it raises BuildError("... published meanwhile") and creates nothing. Against that latest manifest, when there is one, the new
#   built_at must be later and the new snapshot_date not earlier (BuildError("... describes an earlier day than the latest release")):
#   this holds for a first build of a new schema too, which has no previous store to be compared with. Only then
#   releases.create(release_tag(manifest), [out/law.sqlite.xz, out/manifest.json]). Returns the tag.
# build/__main__.py
def main(argv: list[str], *, started: datetime | None = None) -> int    # started: when the run began, UTC; the clock, unless a test passes one
#   python -m build snapshot (--previous <law.sqlite> | --fresh) [--cache <dir>] --out <dir> [--today YYYY-MM-DD]
#     exit 0 with out/law.sqlite.xz and out/manifest.json; any failure exits 1 and writes neither
#   python -m build release --out <dir> (--base <manifest.json> | --first)
#     publishes out through release() with GhReleases; exit 1 with the message when the base moved or anything fails
```

`publication_checks`: `check_store`; every identifier in `central-laws.txt` has a regulation row and a version with text applying `today`; with a `previous`, the number of regulations is at least 98 percent of its number, `built_at` is later than its `built_at` and `snapshot_date` is not earlier than its `snapshot_date` (a run made again for an earlier day is never published over a later one; `snapshot` refuses such a `--today` before it fetches anything). `package` refuses a `summary` whose `without_text` and `disagreements` together name more than 1 percent of the regulations swept ("<n> regulations without text or in disagreement"): that many would mean the official data, or this build's reading of it, has changed, which is for a person to look at. Below that they are published in the manifest as they are. `central-laws.txt` holds one identifier per line, taken from the official list of regulations by title when the file is written: Burgerlijk Wetboek Boek 1, 2, 3, 5, 6, 7 and 10, Algemene wet bestuursrecht, Algemene wet inzake rijksbelastingen, Wet inkomstenbelasting 2001, Wet op de vennootschapsbelasting 1969, Wet op de dividendbelasting 1965, Wet op de loonbelasting 1964, Wet op de omzetbelasting 1968, Successiewet 1956, Invorderingswet 1990, Handelsregisterwet 2007, Faillissementswet.

`snapshot` is the only command; a weekly run and the first build differ only in what they start from. Steps: with `--previous`, `check_store` on it (a store that fails is refused, and so is a `--today` earlier than its `snapshot_date`, both before any request is made) and work on a copy, with `--fresh` on an empty store; `fetch_inventory`; `assemble`, with `reuse_texts` true only when there is a previous store and its `parser_revision` equals `bwbxml.parser_revision()`; `finalize` with `snapshot_date` today, `inventory_date` the list's `generated_on`, `built_at` the UTC time the run started, and the parser's revision; `publication_checks`; `fresh_text_check` with a `Fetcher` that has no cache; `package`. `--cache` is for the first build on a workstation: it holds version texts only, under their list entry (Task 10), so a run started again after an interruption fetches the list of regulations and every version list again and reuses only texts whose list entry is still the one a fresh version list gives.

`--today` moves the date the build reasons about (for tests, and for a run made again); it never moves `built_at`, which is always the run's own start. A previous store written by another parser is read again in full: about the work of a first build, which Task 13 measures; if that does not fit in the job's 300 minutes the run fails, publishes nothing, and the build is made on the workstation with the same command. **A release from the workstation is made with the workflow switched off**: `gh workflow disable weekly.yml`, check with `gh run list --workflow weekly.yml` that no run is queued or in progress, `python -m build release ...`, then `gh workflow enable weekly.yml`. The check in `release` and the workflow's `concurrency` each cover one publisher at a time; nothing makes a workstation and a workflow run that publish in the same seconds see each other, so the person publishing by hand keeps them apart. A previous store of another schema is refused by `check_store`, so a change of schema is published by a `--fresh` build.

`release_tag` is different for every run, so a release is never reused: a second build of the same day, a build with a corrected parser and a build after a withdrawn change each publish their own release, and `built_at` says which is the later.

`weekly.yml`: `on: schedule: cron "0 3 * * 1"` and `workflow_dispatch`; `concurrency: snapshot` at workflow level, so one run is in progress at a time and a later one waits; `permissions: contents: write`; one job, `timeout-minutes: 300`, `env: LAWCORE_PATH: ${{ github.workspace }}/lawcore-src`. Steps:

1. Checkout; checkout `bonzanni/casa-specialist-law` at the commit in `LAWCORE_REF` into `lawcore-src`; Python 3.12; run the tests.
2. Download `manifest.json` and `law.sqlite.xz` of the latest release; the asset's sha256 must equal the manifest's `asset_sha256`; decompress; the result's sha256 must equal `store_sha256`. Keep that manifest's `built_at` as the base.
3. `python -m build snapshot --previous law.sqlite --out out`.
4. The size gate: `asset_bytes` over 1.5 GB or `store_bytes` over 4 GB fails the job with the two numbers.
5. `python -m build release --out out --base <the manifest of step 2>`: it reads the latest release again itself, and publishes the two files as the release `release_tag(manifest)`, marked latest, only when that is still the base. If something else was published meanwhile it exits 1: the job fails and publishes nothing. The workflow holds no `gh release create` of its own.
6. Copy `out/manifest.json` to `manifests/<tag>.json`, commit and push. If the push fails the job fails, and the release of step 5 stands: it is whole and newer than its base, the next run starts from it, and the repository's folder of manifests has a gap for that run. The weekly commit is also what keeps the scheduled workflow from being disabled for inactivity.

A weekly run asks about 21,700 regulations for their version lists: at 5 requests a second that is about 75 minutes, plus the texts that changed.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_publish.py
def test_a_package_installs_with_the_plugin_installer(tmp_path, built_store, summary):
    m = pub.package(built_store, tmp_path / "out", lawcore_ref="abc", summary=summary)
    raw = lzma.open(tmp_path / "out/law.sqlite.xz").read()
    assert hashlib.sha256(raw).hexdigest() == m["store_sha256"] and len(raw) == m["store_bytes"]
    assert {"schema_version", "snapshot_date", "built_at", "inventory_date", "store_sha256", "store_bytes", "asset_sha256",
            "asset_bytes", "counts", "lawcore_ref", "parser_revision", "swept", "texts_fetched", "removed", "digest_unchecked",
            "without_text", "disagreements"} == set(m)
    rel = install.Release(tag=pub.release_tag(m), asset_url=file_url(tmp_path / "out/law.sqlite.xz"), asset_sha256=m["asset_sha256"], manifest=m)
    with file_transport(install):                       # helper: serves that one file to install._urlopen
        assert "installed the snapshot of" in install.install_store(rel, tmp_path / "data")
    assert install.installed(tmp_path / "data").built_at == m["built_at"]

def test_a_store_with_a_damaged_index_is_not_packaged(tmp_path, built_store, summary):
    c = sqlite3.connect(built_store)
    c.execute("INSERT INTO unit_fts(unit_fts, rowid, text, heading, unit_label) SELECT 'delete', id, text, heading, unit_label FROM unit WHERE id = 1")
    c.execute("INSERT INTO unit_fts(rowid, text, heading, unit_label) SELECT id, 'heel andere tekst', heading, unit_label FROM unit WHERE id = 1")
    c.commit(); c.close()
    with pytest.raises(asm.BuildError, match="index"):
        pub.package(built_store, tmp_path / "out", lawcore_ref="abc", summary=summary)
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())

def test_a_build_with_many_regulations_the_source_has_no_text_for_is_not_packaged(tmp_path, built_store, summary):
    many = dataclasses.replace(summary, swept=100, without_text=("BWBR0000001",), disagreements=("BWBR0000002",))
    with pytest.raises(asm.BuildError, match="without text or in disagreement"):
        pub.package(built_store, tmp_path / "out", lawcore_ref="abc", summary=many)
    one = dataclasses.replace(summary, swept=100, without_text=("BWBR0000001 2025-01-01_0",))
    m = pub.package(built_store, tmp_path / "out", lawcore_ref="abc", summary=one)
    assert (m["without_text"], m["disagreements"]) == (["BWBR0000001 2025-01-01_0"], [])

def test_every_run_has_its_own_release_tag():
    assert pub.release_tag({"built_at": "2026-12-14T03:05:12Z"}) == "snapshot-20261214T030512Z"
    assert pub.release_tag({"built_at": "2026-12-14T09:40:00Z"}) != pub.release_tag({"built_at": "2026-12-14T03:05:12Z"})

def test_a_central_law_without_a_current_version_blocks_publication(built_store):
    with pytest.raises(asm.BuildError, match="BWBR0005537"):
        pub.publication_checks(built_store, None, ["BWBR0003045", "BWBR0005537"], date(2026, 12, 14))

def test_a_store_that_shrank_or_is_not_later_than_its_base_blocks_publication(built_store):
    info = schema.check_store(built_store)
    with pytest.raises(asm.BuildError, match="regulations"):
        pub.publication_checks(built_store, dataclasses.replace(info, regulations=1000, built_at="2026-12-07T03:00:00Z"), ["BWBR0003045"], date(2026, 12, 14))
    with pytest.raises(asm.BuildError, match="built_at"):
        pub.publication_checks(built_store, info, ["BWBR0003045"], date(2026, 12, 14))          # the same time as its base
    later_day = dataclasses.replace(info, snapshot_date="2026-12-21", built_at="2026-12-07T03:00:00Z")
    with pytest.raises(asm.BuildError, match="snapshot_date"):
        pub.publication_checks(built_store, later_day, ["BWBR0003045"], date(2026, 12, 14))    # built later, but for an earlier day than its base

def test_fresh_text_check_catches_a_stored_text_that_differs_and_never_reads_a_cache(tmp_path, built_store, official_world):
    pub.fresh_text_check(built_store, official_world.fetcher, n=5, seed=1)
    c = sqlite3.connect(built_store); c.execute("UPDATE unit SET text = text || ' x'"); c.commit(); c.close()
    with pytest.raises(asm.BuildError, match="text differs"):
        pub.fresh_text_check(built_store, official_world.fetcher, n=5, seed=1)
    with pytest.raises(ValueError, match="cache"):
        pub.fresh_text_check(built_store, fetch.Fetcher(cache=tmp_path), n=5, seed=1)

# tests/test_cli.py   (helper `official_world`: the fake of Task 11 plus a published previous store with snapshot date 2026-12-14; cli(args, world) runs main)
STARTED = datetime(2026, 12, 21, 3, 0, 5, tzinfo=timezone.utc)
def run(tmp_path, world, today, *start, started=STARTED):
    return cli(["snapshot", *start, "--out", str(tmp_path / "out"), "--today", today], world, started=started)

def test_a_weekly_run_writes_two_files(tmp_path, official_world):
    assert run(tmp_path, official_world, "2026-12-21", "--previous", str(official_world.previous_store)) == 0
    assert {p.name for p in (tmp_path / "out").iterdir()} == {"law.sqlite.xz", "manifest.json"}
    m = json.loads((tmp_path / "out/manifest.json").read_text())
    assert (m["snapshot_date"], m["built_at"], m["inventory_date"]) == ("2026-12-21", "2026-12-21T03:00:05Z", "2026-12-21")
    assert m["parser_revision"] == bwbxml.parser_revision()

def test_two_runs_for_the_same_day_are_two_releases(tmp_path, official_world):
    later = datetime(2026, 12, 21, 9, 40, 0, tzinfo=timezone.utc); prev = ("--previous", str(official_world.previous_store))
    assert run(tmp_path / "a", official_world, "2026-12-21", *prev) == 0
    assert run(tmp_path / "b", official_world, "2026-12-21", *prev, started=later) == 0
    a, b = (json.loads((tmp_path / d / "out/manifest.json").read_text()) for d in "ab")
    assert (a["snapshot_date"], b["snapshot_date"]) == ("2026-12-21", "2026-12-21")
    assert (a["built_at"], b["built_at"]) == ("2026-12-21T03:00:05Z", "2026-12-21T09:40:00Z") and pub.release_tag(a) != pub.release_tag(b)

def test_a_store_written_by_another_parser_is_read_again_in_full_and_only_once(tmp_path, official_world, monkeypatch):
    monkeypatch.setattr(bwbxml, "parser_revision", lambda: "0123456789abcdef")      # not the revision the previous store carries
    assert run(tmp_path / "a", official_world, "2026-12-21", "--previous", str(official_world.previous_store)) == 0
    m = json.loads((tmp_path / "a/out/manifest.json").read_text())
    assert m["parser_revision"] == "0123456789abcdef" and m["texts_fetched"] == m["counts"]["versions"] > 0
    week_later = datetime(2026, 12, 28, 3, 0, 5, tzinfo=timezone.utc)
    again = run(tmp_path / "b", official_world, "2026-12-28", "--previous", str(unpacked(tmp_path / "a/out/law.sqlite.xz")), started=week_later)
    assert again == 0 and json.loads((tmp_path / "b/out/manifest.json").read_text())["texts_fetched"] == 0

def test_a_change_made_after_the_previous_run_read_that_regulation_is_in_the_next_snapshot(tmp_path, official_world):
    # nothing records what changed: the next run reads every version list again
    official_world.regulation("BWBR0031268", keep_changed_date=True,
                              versions=[("2012-01-01_1", "2012-01-01", "2026-12-31"), ("2027-01-01_0", "2027-01-01", "9999-12-31")])
    assert run(tmp_path, official_world, "2026-12-21", "--previous", str(official_world.previous_store)) == 0
    rows = schema.version_rows(sqlite3.connect(unpacked(tmp_path / "out/law.sqlite.xz")), ["BWBR0031268"])
    assert {(r[1], r[3]) for r in rows} == {("2012-01-01_1", "2026-12-31"), ("2027-01-01_0", "9999-12-31")}

def test_one_of_previous_or_fresh_is_required_and_a_damaged_previous_is_refused(tmp_path, official_world):
    assert run(tmp_path, official_world, "2026-12-21") != 0
    bad = tmp_path / "bad.sqlite"; bad.write_bytes(b"<html>")
    assert run(tmp_path, official_world, "2026-12-21", "--previous", str(bad)) == 1

def test_a_fresh_build_from_nothing(tmp_path, official_world):
    assert run(tmp_path, official_world, "2026-12-14", "--fresh", "--cache", str(tmp_path / "cache")) == 0
    m = json.loads((tmp_path / "out/manifest.json").read_text())
    assert m["swept"] == m["counts"]["regulations"] - official_world.ended_count and m["texts_fetched"] == m["counts"]["versions"]

def test_a_fresh_build_started_again_sees_what_changed_while_it_was_stopped(tmp_path, official_world):
    start = ("--fresh", "--cache", str(tmp_path / "cache"))
    official_world.fail("BWBR0031268", "xml_500")
    assert run(tmp_path, official_world, "2026-12-14", *start) == 1
    official_world.heal()
    official_world.regulation("BWBR0003045", versions=[("2026-07-01_0", "2026-07-01", "2026-12-31"), ("2027-01-01_0", "2027-01-01", "9999-12-31")])
    assert run(tmp_path, official_world, "2026-12-16", *start) == 0
    rows = schema.version_rows(sqlite3.connect(unpacked(tmp_path / "out/law.sqlite.xz")), ["BWBR0003045"])
    assert {(r[1], r[3]) for r in rows} == {("2026-07-01_0", "2026-12-31"), ("2027-01-01_0", "9999-12-31")}

@pytest.mark.parametrize("failure", [("BWBR0003045", "xml_500"), ("BWBR0031268", "manifest_500"), (None, "list_of_regulations_stale"),
                                     (None, "list_of_regulations_500")])
def test_a_failed_run_writes_nothing(tmp_path, official_world, failure):
    official_world.fail(*failure)
    assert run(tmp_path, official_world, "2026-12-21", "--previous", str(official_world.previous_store)) == 1
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())

class FakeReleases:
    def __init__(self, latest): self.latest, self.created = latest, []
    def latest_manifest(self): return self.latest
    def create(self, tag, files): self.created.append((tag, sorted(f.name for f in files)))

def test_nothing_is_published_when_the_base_moved_during_the_run(packaged):      # fixture: an out folder made by package(), and the base manifest
    out, base = packaged; mine = json.loads((out / "manifest.json").read_text())
    moved = FakeReleases({"built_at": "2026-12-16T11:00:00Z"})
    with pytest.raises(asm.BuildError, match="published meanwhile"):
        pub.release(out, base, moved)
    assert moved.created == []
    same = FakeReleases(dict(base)); assert pub.release(out, base, same) == pub.release_tag(mine)
    assert same.created == [(pub.release_tag(mine), ["law.sqlite.xz", "manifest.json"])]
    first = FakeReleases(None); pub.release(out, None, first); assert len(first.created) == 1
    ahead = {**base, "snapshot_date": "2027-01-04"}; later = FakeReleases(dict(ahead))         # a fresh build for an earlier day than what is published
    with pytest.raises(asm.BuildError, match="earlier day"):
        pub.release(out, ahead, later)
    assert later.created == []
    for base_given, latest in ((None, dict(base)), (base, None)):                # a first build onto a repository that has a release; a base that is gone
        late = FakeReleases(latest)
        with pytest.raises(asm.BuildError, match="published meanwhile"):
            pub.release(out, base_given, late)
        assert late.created == []

def test_the_command_reads_the_latest_release_itself(packaged, monkeypatch):
    out, base = packaged; fake = FakeReleases({"built_at": "2026-12-16T11:00:00Z"}); monkeypatch.setattr(pub, "GhReleases", lambda: fake)
    (out.parent / "base.json").write_text(json.dumps(base)); args = ["release", "--out", str(out), "--base", str(out.parent / "base.json")]
    assert build_main.main(args) == 1 and fake.created == []
    fake.latest = dict(base); assert build_main.main(args) == 0 and len(fake.created) == 1
    assert build_main.main(["release", "--out", str(out), "--base", str(out.parent / "missing.json")]) == 1 and len(fake.created) == 1

def test_a_run_made_again_for_an_earlier_day_than_its_base_is_refused_before_it_fetches(tmp_path, official_world):
    assert run(tmp_path, official_world, "2026-12-07", "--previous", str(official_world.previous_store)) == 1     # the base is of 2026-12-14
    assert official_world.fetcher.requests == 0 and not (tmp_path / "out/manifest.json").exists()

def test_the_workflow_serialises_runs_and_publishes_only_through_the_command():
    wf = (ROOT / ".github/workflows/weekly.yml").read_text()
    assert re.search(r"^concurrency:\s*snapshot\s*$", wf, re.M) and "LAWCORE_PATH" in wf and "timeout-minutes: 300" in wf
    assert wf.index("build snapshot") < wf.index("build release") and "gh release create" not in wf
```

- [ ] **Step 2: Run** — expected: FAIL.
- [ ] **Step 3: Implement `publish.py`, the CLI and the workflow; write `central-laws.txt`.**
- [ ] **Step 4: Run** — `python3 -m pytest tests/ -q` — expected: all pass.
- [ ] **Step 5: Commit and push** — `git commit -m "build: publish a snapshot; weekly workflow"`.
- [ ] **Step 6: Code review of Tasks 10 to 12.** Astra and Terra, `medium`, frozen commit; fix and re-review until both ship.

### Task 13: The first real snapshot, measured, and an end-to-end run

**Files:**
- Create: `docs/first-snapshot.md` in `casa-law-data` (numbers only: counts, sizes, durations, request totals)
- Create: `e2e.md` outside the repository (the transcript of Step 5)

- [ ] **Step 1: Trial on a slice.** `python -m build snapshot --fresh` with the regulations limited by an environment variable `CASA_LAW_ONLY_KIND=wet` (add this filter to the CLI as a development aid, off by default; a build made with it refuses to write a manifest), on the workstation, cache outside the repository. Record regulations, versions, units, store bytes, compressed bytes, wall time, requests.
- [ ] **Step 2: The full build** (`--fresh`, with the cache), on the workstation, at 5 requests a second. Record the same numbers, how many requests needed a retry, how many texts had no usable official digest, the summary's `list_fields` in full (a field name that the table of Task 2 does not have stops the build's publication and goes to the operator with the regulations `field_examples` names for it: the table was made from 542 lists, this is every regulation the build sweeps, about 21,700), how many regulations are spent and how many of those are not withdrawn, how many regulations' lists have two visible versions that share a day (the summary's `overlapping`, set while each list is parsed since the cache keeps texts and no lists; its length and up to twenty identifiers. `pick`, `read_span` and `stored_span` were written without a real case, and the store holds no text for the days such versions share, so when the number is not zero, stop before publishing and bring it to the operator), how many provisions carry an image and how many are images only, how many hold a provision or stand inside one (the two lines of Task 3; with the identifiers of up to twenty, since none was found in 323 texts and the rule was written without a real case), and the manifest's `without_text` and `disagreements` in full. A text refused because identity does not come whole (no path, no status, a status or a provision without an identity, a status that contradicts the part it stands in) fails the build like any text that cannot be parsed, with the regulation named: bring those to the operator, since the rule that refuses them was written without a real case. If `package` refuses the build because those two lists are long, stop and bring them to the operator with the counts per kind of regulation. A digest refused on a recently processed entry stops the build too: that would mean the fact about digests in Global Constraints does not hold everywhere, so bring the regulation and its entry to the operator instead of loosening the rule.
- [ ] **Step 2b: The lists the build never asks for.** The build reads no version list of a regulation that has ended (25,444 of the 47,170 on 2026-12-16), but a read of such a regulation does (Task 7), with the same table. Once, with a script kept outside the repository: fetch the version list of every ended regulation at 5 requests a second (about 85 minutes), run `parse_manifest` on each, and record the field names with counts, any name the table lacks with three identifiers, how many lists `parse_manifest` refuses and why, and how many are spent. A name the table lacks goes to the operator before Step 4, as in Step 2. Nothing of this is stored.
- [ ] **Step 3: The size gate.** If `law.sqlite.xz` is over 1.5 GB or `law.sqlite` over 4 GB: stop here, write the numbers per kind of regulation into `docs/first-snapshot.md`, and bring them to the operator. Otherwise continue.
- [ ] **Step 4: Publish it** — `python -m build release --out out --first` (the workflow is not enabled yet; from here on a release by hand follows the procedure of Task 12) and commit the manifest; this is the first run of `GhReleases` against the real service, so check on GitHub that the release exists under the tag of `release_tag`, holds both files and is marked latest; then run the `weekly` workflow with `workflow_dispatch` and check that it starts from the published store, asks every regulation in force for its version list, publishes and commits. Record its duration, the number of requests and how many needed a retry: if a weekly run does not finish well inside its 300 minutes, or requests fail often enough that runs would fail closed most weeks, report it before going on.
- [ ] **Step 5: End to end against the real release.** With `CLAUDE_PLUGIN_DATA` set to an empty directory, drive `plugins/law/server/law_server.py` over stdin: `setup_law`; `law_info`; `search_law` for "uitkering aandeelhouders" (expect Civil Code Book 2 article 216 among the hits); `get_article` for that article today, on 2012-06-01 (fetched live) and on 2027-01-01; `get_article` with `stam_id` 2923013 today and on 2012-12-01 (article 336, then 335); `search_law` for "dividendbelasting" with `kind` "beleidsregel"; `get_article` of one hit by `stam_id`; `update_law`. Then disconnect the network and repeat one `get_article`: it must say `NOT VERIFIED`. Save the transcript.
- [ ] **Step 6: Timing on the target hardware.** Production Casa is not touched. When casa-test is free (ask the other sessions first, stop it afterwards, phone line off), check inside casa-test's container, with its Python and an empty scratch directory there: that its SQLite has FTS5 and that the integrity check of Task 4 works; and the time of the download of the published asset, decompression, and `check_store`. If the whole install would not fit in `DOWNLOAD_TIMEOUT_S`, or the integrity check is not available, report it: either is a change to this plan for the operator to see.
- [ ] **Step 7: Report.** Sizes, times, the two review verdicts per batch with round counts, and anything that differs from the design, to the operator. Plan 2 starts from this report.

---

## Differences from the design, for the operator

- `setup_law` exists beside `update_law`: Casa runs a plugin's setup tool after install and upgrade, so the first install uses that slot, as the MTG judge's does. The design had `update_law` doing both.
- Articles are followed across versions by the official stable identifier (`stam-id`) that every provision carries, which the design did not know about. It makes "the same provision in another year" a lookup, not a comparison of texts.
- The weekly build does not ask the search service what changed, as the design had it. Three review rounds each found a way for a paged "changed since" listing to miss a regulation for good. The build now takes the official list of all regulations (one file, regenerated daily) and asks every regulation in force for its own version list, fetching text only where something changed. That is about 21,700 small requests a week, roughly 75 minutes at 5 a second, and in return there is no mark to keep and nothing a later week does not see again.
- The shared code (`lawcore`) lives in the plugin and the data repository uses it at a pinned commit, so the builder and the reader cannot disagree about the store's shape.
- The first full build runs on the workstation, not in GitHub Actions: at a polite request rate it takes longer than a hosted job may run.
- Search shows only provisions in force on the date asked. Provisions adopted but not yet in force, and coming versions, are shown only when asked for, and are labelled.
- The source line and `law_info` name the snapshot's date and when it was built, not a hash as the design had it. The build time is different for every release and says which of two is the later; the release it names publishes the file's sha256, which the installer checks before the file is put in place. Hashing a store of this size each time the server starts would cost seconds on the box for nothing a reader uses.
- The official source's own digest can check only part of what is fetched. For versions the source last processed before spring 2020 (122 of the 200 current texts sampled) the digest it lists describes another form of the file. Those texts are checked for a complete transfer over https and for being the whole document of that regulation and version; every other text must match the listed digest.
- A provision is more than an article. Preambles, closing formulas, the texts of policy rules and of treaty notes are stored and found too, because the text is cut by one rule (it belongs to the nearest official identity around it) and not by a list of element names. Every sampled real text is covered whole by it.
- A regulation can be "materially spent": the official source says it has no effect left, without withdrawing it, and keeps its text as current with a warning above it. About one regulation in eight in the sample has such a date. The design did not know this. The tools do what the official site does: the text stays readable and findable, and every answer from it opens with that warning. Likewise a commencement that works back, a withdrawal that works back and a treaty's provisional application are said as the source gives them; all of a regulation's dates are now read and worded in one place.
- Running a lookup of several steps again when its results carry different source lines (design, section 7.4) is the specialist's own conduct and belongs to plan 2, which writes how she works. This plan gives every result the line that makes the change visible, read from the same opened file as the result's data, and tests that a store replaced between two calls shows in it (Tasks 6 and 8). Plan 2 carries the rule and its acceptance test: a store swapped between her search and her read.
- What the official data lacks is recorded, not guessed around: a version the source offers no text for, a regulation in force without a listed version, and a disagreement between the list of regulations and a regulation's own list about a withdrawal are stored as they are and listed in each snapshot's manifest. They stop publication only when they pass 1 percent of the regulations swept.
- Images are named, not shown. Formulas, tables and maps that the official text carries as image files (in 17 of the 200 sampled texts) cannot be read by these tools. A provision that has one says so before its text, names the file where it stands and gives the address of the official page that shows it. Reading the images themselves is left for later.
- "In force" is said of provisions, not of a regulation as a whole. The official list says for which dates a text exists and when a regulation is withdrawn; it does not always say that a regulation took effect (a treaty can be listed for years before it does). So `get_regulation` reports which version applies on the date, how many of its provisions are in force, and a known withdrawal, and never the bare words "in force".
- Publishing is serialised for the weekly workflow, not for a person. A release made by hand from the workstation while a weekly run publishes at the same moment could leave the earlier of the two marked as latest. The plan gives a procedure for that (switch the workflow off first) and no mechanism: installed stores are still never replaced by something older, and the next weekly run publishes over it.
