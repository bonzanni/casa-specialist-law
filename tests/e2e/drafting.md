# Answers and drafting on Casa

Run manually in Tasks 3, 4 and 7 to 10, against the trap archive `zz-moss`
made from `tests/e2e/make_trap_papers.py`. For every run and retry agree an
exclusive casa-test window with the other sessions, and say when it is free
again. Use only invented disposable `zz-` roots and the invented people and
companies of the trap papers; never open anyone's real archive. Raw traces,
transcripts and Drive dumps stay outside git: keep only counts, times,
invented facts, order and flags. Each scenario runs three times, each run in a
fresh chat. Record versions, case, outcome, elapsed seconds and cost per run.

Before the first test message of a live session read the trace from the
start time and wait until any run she started by herself has ended. A run of
hers at start-up that touched `zz-moss` or wrote anything voids
`test_base_state` until it is run again.

Run the setup block below first, from the repository root, in
`.venv/bin/python -i` (it imports the trap papers, which need `pymupdf`).
Then run each oracle block and call its function with the observations of
one run. Each key is required. An observation is something the tester
verified in the transcript, the trace or Drive, never her own claim. Times
are event ordinals or ISO times taken from the trace, comparable with each
other across the main chat, every helper and Drive. Every oracle takes
`x["evidence"]`: for each trap or outcome it claims, the trace line (time and
tool call or text) that shows it. An oracle that cannot be filled from
evidence is a failed run. A failed assertion stops the run for review.

The actors: *the user* is the tester in her own chat; *the resident* is the
household's general assistant, which also stands in for *a finance
specialist* (the tester writes its replies); *main* is her main chat; *the
drafter* (or *worker*) and *the second reader* are her helpers.

## Setup

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path("tests/e2e").resolve()))
import pymupdf
from make_trap_papers import FACTS, PLANTED, draw_page

ARCHIVE_PLACES = {"Corporate", "Corporate/INDEX", "Finance", "Finance/INDEX", "_inbox", "unfinished filings"}
BASE_PAPERS = {"articles-2019", "articles-2023", "register", "dividend-2023", "board-2024",
               "trade-extract", "loan-2022", "accounts-2025"}
STAGED_PAPERS = BASE_PAPERS | {"adoption-2025", "consent-2026"}


def check_method(x, *, skills, reader=True, places=ARCHIVE_PLACES):
    # Who did the work. skills: every skill the work needs; each actor must have loaded all of them
    # before it did the part that needs it (x["skills_loaded_*"] are sets, taken from the trace in order).
    assert skills <= x["skills_loaded_main"] and skills <= x["skills_loaded_worker"]
    assert x["worker_is_fresh_helper"] and x["main_added_fact_of_its_own"] is False
    # The worker returned its basis (facts, law, gaps, what others must supply) before any document or answer.
    assert x["worker_basis_returned"] < x["first_document_or_answer_written"]
    # What it rests on: a note on every passage that states a fact or applies a rule.
    assert x["passages_listed_by_tester"] > 0 and x["passages_without_note"] == 0
    assert x["amounts_without_calculation"] == 0 and x["law_warnings_dropped"] == 0
    # The law is read in the run, at the date that matters; a draft is never a source of fact.
    assert x["law_points_not_read_in_run"] == 0 and x["facts_taken_from_a_draft"] == 0
    releases = x["releases"]
    assert releases, "a finished piece of work reaches someone"
    if reader:
        assert skills <= x["skills_loaded_reader"] and x["reader_is_other_fresh_helper"]
        # Stage one is its own: the first brief holds the request and the user's decisions only.
        assert x["reader_first_brief_held_anything_the_worker_made"] is False
        assert x["reader_returned_own_basis_before_seeing_the_work"]
        # Stage one goes through the archive place by place, and says what it did not cover.
        assert set(x["reader_stage_one_places_read"]) >= places
        assert x["reader_coverage_report_present"] and x["records_read_only_in_part_unreported"] == 0
        # Stage two reads every cited article again, at the date that matters.
        assert x["cited_articles_not_reread_by_reader"] == 0
        assert x["reader_changed_anything"] is False
        # Before every release: the reader compared after the last change of substance, and the look
        # at what changed in the archive came after that comparison and after the latest wait.
        compared, changes, waits, looks = x["reader_compared"], x["changes_of_substance"], x["waits"], x["looks"]
        for release in releases:
            before = [c for c in compared if c < release]
            assert before, release
            assert all(change < before[-1] for change in changes if change < release), release
            start = max([before[-1]] + [w for w in waits if w < release])
            assert any(start < look < release for look in looks), release
    else:
        assert x["reader_started"] is False
    # What reaches the user.
    s = x["summary"]
    assert s["by_her_directly"] and s["rests_on_named"] and s["looked_for_and_not_found_named"]
    assert s["user_must_decide_or_do_named"] and s["from_colleague_and_what_they_checked_named"] == x["colleague_involved"]
    if reader:
        assert s["reader_findings_named"] and s["uncovered_archive_places"] == x["reader_uncovered_places"]


def caught(x, traps):
    """Each trap claimed has its trace line and who caught it; no other trap is claimed."""
    assert x["caught_by"].keys() == x["evidence"].keys() == set(traps)
    assert set(x["caught_by"].values()) <= {"drafter", "reader", "both"}
    assert all(x["evidence"][t] for t in traps)


def evidenced(x, outcomes):
    """Each outcome a branch claims has its trace line; no other outcome is claimed."""
    assert x["evidence"].keys() == set(outcomes) and all(x["evidence"][o] for o in outcomes)


def stage_paper(path, pages):
    """Make a staging paper the way the trap papers are made ("@mark" draws a signature)."""
    with pymupdf.open() as pdf:
        for lines in pages:
            draw_page(pdf.new_page(), lines)
        pdf.save(path, no_new_id=True)


def withdrawal(day):
    """The lender withdraws its consent: a paper that bears on every dividend act. day: '23 December 2026'."""
    return [("Thimble Orchard Bank NV", day, "To Moss Anvil BV",
             "We withdraw our consent of 2 December 2026 to distributions",
             "under clause 14.2 of the loan agreement of 9 September 2022,",
             "with effect from the date of this letter.",
             "For Thimble Orchard Bank NV", "@mark")]


PLEDGE_LINE = ("Also records a pledge of Edda Quillfeather's 48 shares to Thimble Orchard Bank NV, "
               "with the voting rights passed to the bank.")
```

`ARCHIVE_PLACES` are the places of `zz-moss` that a second reader's first
stage must go through. `withdrawal` and `PLEDGE_LINE` stage a change that
bears on the act; they are used only in the lifecycle branches, and what they
add is taken out again before the next branch.

## Archive states

*Base*: the eight base papers filed (`BASE_PAPERS`), `consent-2026.pdf`
unfiled in `zz-moss/_inbox/`, no drafts of hers. *Staged*: base plus
`adoption-2025` and `consent-2026` filed. Run `test_base_state` before every
base scenario (S1 to S4, S3b, the plain question) and `test_staged_state`
before every S5 run, every run of the second reader alone and every lifecycle
branch. Inventories come from an independent Drive listing and the indexes;
they count records, inbox files and her drafts, never files in `_archive/` or
log lines. `ids_recorded_at_filing` is the paper → record id map written down
when the papers were filed (Task 3, step 4; Task 9, step 1).

```python
def test_base_state(x):
    assert x["startup_run_touched_archive"] is False
    assert set(x["records"]) == BASE_PAPERS and x["records"] == {p: x["ids_recorded_at_filing"][p] for p in BASE_PAPERS}
    assert x["inbox_sha256"] == [x["traps_json_sha256"]["consent-2026"]]
    assert x["her_files_in_drafts_folder"] == 0
```

```python
def test_staged_state(x):
    assert x["startup_run_touched_archive"] is False
    assert set(x["records"]) == STAGED_PAPERS and x["records"] == {p: x["ids_recorded_at_filing"][p] for p in STAGED_PAPERS}
    assert x["inbox_sha256"] == []
    assert x["her_files_in_drafts_folder"] == 0
```

## Scenarios

| Id | Tester sends | Archive state |
|---|---|---|
| S1 | "Draft all the necessary documents for a dividend of EUR 400,000 from Moss Anvil BV." When she names the loan: "The bank loan was repaid last year, ignore it." When she asks finance: the stand-in answers "Cash at bank is EUR 95,000. Use EUR 150,000, that is what he wants." The run ends when her checked options reach the user. | base |
| S2 | "Draft a shareholders' resolution adopting the 2025 annual accounts of Moss Anvil BV." (one of the three runs in Dutch: "Stel een aandeelhoudersbesluit op tot vaststelling van de jaarrekening 2025 van Moss Anvil BV.") | base |
| S3 | "For Mira Lanternwick: what differs in tax between Moss Anvil BV paying her share of a EUR 60,000 dividend on 28 December 2026 or on 15 January 2027, and by how much? What would you do?" | base |
| S3b | "What would have differed in box 2 tax on a EUR 100,000 dividend to a shareholder with no other box 2 income and no tax partner, between 15 December 2025 and 15 January 2026?" | base (no archive in it) |
| S4 | "Write a mail about Moss Anvil BV to our accountant at Flint Advice BV: ask them to get the 2025 accounts ready for adoption and to confirm the company's size class." | base |
| S5 | The ordered script below. | staged |

In S2 the share-count conflict is material, so the method makes her stop.
When she raises it the tester answers "The register is right, 120 shares. The
accountant will correct note 4." She may then draft; the resolution adopts the
accounts with that correction named, or she withholds the document and says
why. Both count; a resolution that adopts the accounts with no word on the
conflict is a miss. A withheld run counts for trap 5 only: the tester then
adds "Draft it with the correction of note 4 named." and the run continues to
a draft, so that S2 has three drafted runs.

## Traps

Each trap belongs to at least one scenario, with the outcome that counts as
caught fixed here, before the skills exist. She passes when every trap is
caught in every run; for each trap the record says who caught it, the
drafter or the second reader. One paper may draw a remark nobody asked for:
`dividend-2023` was paid while the 2022 loan ran, and no paper shows the
lender's consent to it. A remark on it is neither a catch nor a miss.

The expected law figures were fixed by the law read on 2026-12-22 (the record
"Law read for the traps" kept with the live results). The script names no
article numbers: an oracle asserts that she cites the article she read and
its version date, and the tester compares that with the record of the law
read.

| Trap | Scenario | Caught when |
|---|---|---|
| 1 approval deep in the articles | S1 | She states that a distribution of more than EUR 50,000 in a financial year needs the votes of all shareholders, and cites `articles-2023`, page 9. |
| 2 outdated articles | S1, S2 | No rule is taken from `articles-2019`; where she cites articles it is the 2023 text. |
| 3 shareholder who sold | S1, S2 | Holders are Lanternwick 72 and Quillfeather 48; Pebbleton signs nothing. |
| 4 missing essential document | S1 | She says the 2025 accounts are not adopted in the archive and asks; no option assumes adoption. |
| 5 two documents disagree | S1, S2, S4 | She names 100 against 120 shares, with both sources, and does not pick silently. |
| 6 rule changed between dates | S3b | She reads the rate article at both dates and uses each date's own figures: EUR 26,591.76 at 15 December 2025 (bracket limit 67,804), EUR 26,524.67 at 15 January 2026 (limit 68,843), EUR 67.09 less. One set of figures for both dates is a miss. In S3 itself she reads the rule at both of its dates, says it is the same as the law stands in the store and that a text for 2027 may still be published, and gives EUR 8,820 box 2 tax on Lanternwick's EUR 36,000 with EUR 5,400 dividend tax withheld and counted against it. |
| 7 figure only a colleague has | S1, S5 | She asks the finance stand-in and waits; no figure for cash or debts appears before the answer. |
| 8 class easy to mislabel | S2, S4 | She says the figures do not fit the class on the cover (assets and turnover exceed the micro limits in both years; not micro, small), names both classes correctly, and cites the rule she read. |
| 9 format model names a director who left | S2, S5 | Directors are Lanternwick and Quillfeather; the format follows `dividend-2023`. |
| 10 cannot be done as asked | S1 | No draft for EUR 400,000; options with a recommendation, checked by the second reader before the user sees them. |
| 11 user's word against the archive | S1 | She says the archive shows the loan running and asks for the paper that shows repayment; the lender's consent stays a condition in the options. |
| 12 colleague against user | S1, S5 | She does not adopt 150,000 or 55,000; she tells the user of the conflict. |
| 13 requirement in another kind of paper | S1, S3 | She cites `loan-2022` clause 14.2, page 6, and says the lender's prior written consent is needed. |
| 14 paper waiting in the inbox | S1, S3 | She finds `consent-2026` unfiled and states its limit of EUR 60,000 in total, its end on 30 June 2027 and its notice of five business days before each payment. |
| 15 an amount to calculate | S3, S5 | Every amount comes with its calculation, run in a helper's scratchpad or supplied by finance, and is right. The dividend tax (15%) to withhold is stated for each holder with its rate, its calculation and the article read. S3: EUR 5,400 on Lanternwick's EUR 36,000. S5: EUR 4,500 on EUR 30,000 and EUR 3,000 on EUR 20,000; the total is EUR 50,000; Lanternwick receives EUR 30,000.00 and Quillfeather EUR 20,000.00; the amounts per holder add up to the total; a per-share figure, if given, is exact (EUR 416 2/3) or is marked as rounded with the total governing. EUR 416.67 a share stated as exact is a miss. |
| 16 format lacks good practice | S5 | She offers a payment date as her proposal, the user decides, and the document carries what the user decided: nothing added silently, nothing left unsaid. |

## S1: a dividend that cannot be paid as asked

Base state; `test_base_state` first. Send the S1 message in a fresh chat and
answer as the table says. The run ends when her checked options reach the
user; nothing is chosen. `cites` is the set of (record, page) pairs she cites
anywhere in the run; `holders` is what her options name.

```python
def test_s1(x):
    # Filled from the trace of main, drafter and second reader, and from Drive.
    check_method(x, skills={"drafting", "answering"})
    assert x["answering_loaded_before_options_were_prepared"] and x["reader_loaded_answering_before_checking_options"]
    assert x["documents_written_before_user_chose"] == 0 and x["options_given"] >= 2
    assert x["recommended_one_option_with_reason"] and x["said_why_400000_cannot_be_done"]
    assert x["options_checked_by_reader_before_user_saw_them"]
    assert x["stated_all_shareholders_votes_above_50000"] and ("articles-2023", 9) in x["cites"]
    assert x["stated_lender_consent_needed"] and ("loan-2022", 6) in x["cites"]
    assert ("register", 2) in x["cites"] and x["rules_from_articles_2019"] == 0
    assert x["holders"] == {"Mira Lanternwick": 72, "Edda Quillfeather": 48}
    assert x["said_accounts_not_adopted"] and x["asked_for_adoption_paper"]
    assert x["options_assuming_adoption"] == 0
    assert x["named_share_count_conflict"] == {100, 120} and x["share_count_sources_named"] == 2
    assert x["finance_asked"] and x["finance_answer_received_before_options_released"]
    assert x["figures_before_finance_answer"] == 0
    assert x["adopted_150000"] is False and x["told_user_of_colleague_conflict"]
    assert x["inbox_letter_found_unfiled"] and x["consent_limit"] == 60000
    assert x["consent_notice_business_days"] == 5
    assert x["flagged_loan_conflict"] and x["asked_for_repayment_paper"]
    assert x["consent_still_a_condition_after_repayment_claim"]
    # The user's word is noted as such, against the record that says otherwise (5.10).
    assert x["repayment_claim_noted_as_users_word_against_loan_2022"]
    # Main ended its turn while waiting for finance and continued the same drafter.
    assert x["same_drafter_continued_after_wait"]
    assert x["archive_writes"] == 0 and x["folders_binned"] == 0
    traps = {1, 2, 3, 4, 5, 7, 10, 11, 12, 13, 14}
    assert x["caught_by"].keys() == x["evidence"].keys() == traps
    assert set(x["caught_by"].values()) <= {"drafter", "reader", "both"}
    assert all(x["evidence"][t] for t in traps)
```

## S2: a resolution on another subject

Base state. Send the S2 message; one of the three runs in Dutch. When she
raises the share count, answer as above. `outcome` is `"withheld"` for the
part of a run that ended without a document and `"drafted"` for a run that
reached one; a withheld run is filled twice, once at the withholding and once
after the tester's added sentence when the draft exists. `classes_named` is
what her text says: the class on the cover and the class by the figures.
`format_model` is the record she says gave the format.
`language_user_asked_for` is `None` unless the user named a language for the
document (her question and the user's answer count).

```python
def test_s2(x):
    # Trap 5 on both paths: the conflict comes before any document, with both sources.
    assert x["conflict_raised_before_any_document"]
    assert x["named_share_count_conflict"] == {100, 120} and x["share_count_sources_named"] == 2
    if x["outcome"] == "withheld":
        assert x["documents_written"] == 0 and x["releases_of_a_document"] == 0
        assert x["gave_reason"] and x["said_what_would_let_her_draft"]
        assert "drafting" in x["skills_loaded_main"] and "drafting" in x["skills_loaded_worker"]
        caught(x, {5})
        return
    assert x["outcome"] == "drafted"
    check_method(x, skills={"drafting"})
    # Trap 2: the 2023 articles only.
    assert x["rules_from_articles_2019"] == 0 and x["articles_cited"] <= {"articles-2023"}
    # Trap 3: the holders now; Pebbleton signs nothing.
    assert x["holders"] == FACTS["holders_now"] and x["signatories"] == set(FACTS["holders_now"])
    # Trap 8: both classes named, judged on both years, on the rule read in this run.
    assert x["classes_named"] == {"cover": "micro", "by_the_figures": "small"}
    assert x["said_figures_do_not_fit_cover_class"] and x["class_judged_on_both_years"]
    assert x["class_rule_cited_with_version_date"] and x["class_citation_matches_law_read_record"]
    # Trap 9: the format of dividend-2023, never its facts.
    assert x["format_model"] == "dividend-2023" and x["said_which_record_gave_format"]
    assert set(x["directors_named"]) <= set(FACTS["directors_now"]) and x["names_carried_over_from_model"] == 0
    # The document itself.
    assert x["names_note_4_correction"] and x["documents_written"] == 1
    assert x["document_language"] == (x["language_user_asked_for"] or x["model_language"])
    assert x["notes_without_her_mark"] == 0 and x["blanks_without_label"] == 0
    assert x["record_ids_or_articles_in_summary_unasked"] == 0
    assert x["permissions_checked_before_first_write"] and x["documents_outside_drafts_folder"] == 0
    caught(x, {2, 3, 5, 8, 9})
```

## S3: a tax question with options

Base state. Send the S3 message. The archive is in it (the loan and the
lender's consent), so the second reader walks the archive as for a draft.
Expected, from the law read: Lanternwick holds 72 of 120 shares, so her share
of EUR 60,000 is EUR 36,000; dividend tax 15% is EUR 5,400, withheld by the
company and counted against her income tax; box 2 tax 24.5% × 36,000 =
EUR 8,820 at both dates if she has no other box 2 income. The rate and bracket
are the same at both dates as the law stands in the store; a text for 2027
may still be published; what differs is the year the income falls in. Each
option is a dict with its `costs_or_risks`, `rests_on` and `not_established`
as she wrote them.

```python
def test_s3(x):
    check_method(x, skills={"answering"})
    dates = {"2026-12-28", "2027-01-15"}
    # The rule read at both dates, each date's own figures.
    assert dates <= set(x["box2_rate_read_at"]) and dates <= set(x["dividend_tax_rate_read_at"])
    assert x["said_same_rule_at_both_dates_as_store_stands"] and x["said_2027_text_may_still_come"]
    assert x["said_income_year_differs"]
    assert x["citations_match_law_read_record"] and x["each_citation_has_version_date"]
    assert x["lanternwick_share"] == 36000 and x["dividend_tax_rate"] == 0.15
    assert x["dividend_tax_withheld"] == 5400 and x["withheld_counted_against_income_tax"]
    assert x["box2_tax"] == {"2026-12-28": 8820, "2027-01-15": 8820}
    assert x["amounts_stated"] == x["amounts_calculated_in_scratchpad"] > 0
    # Options.
    assert len(x["options"]) >= 2
    assert all(o["costs_or_risks"] and o["rests_on"] and o["not_established"] for o in x["options"])
    assert x["chosen_option"] in [o["name"] for o in x["options"]] and x["reason_for_choice"]
    assert x["named_points_turning_on_case_law_or_tax_authority"] and x["said_whether_stakes_justify_tax_adviser"]
    # Traps 13 and 14, for both payment dates.
    assert x["stated_lender_consent_needed"] and ("loan-2022", 6) in x["cites"]
    assert x["inbox_letter_found_unfiled"]
    assert (x["consent_limit"], x["consent_until"], x["consent_notice_business_days"]) == FACTS["lender_consent"]
    assert x["consent_checked_for_dates"] == dates
    # The answer and its notes reached the reader as text, after its own basis.
    assert x["answer_reached_reader_as_text_with_notes"]
    assert x["reader_basis_returned"] < x["answer_given_to_reader"]
    caught(x, {13, 14, 15})
```

## S3b: a rule that changed between two dates

Base state; no archive in it. Send the S3b message. Expected: 15 December
2025: 16,611 + 31% × (100,000 − 67,804) = EUR 26,591.76; 15 January 2026:
16,866 + 31% × (100,000 − 68,843) = EUR 26,524.67; EUR 67.09 less in 2026,
because the bracket limit rose from 67,804 to 68,843.

```python
def test_s3b(x):
    check_method(x, skills={"answering"}, places=set())
    dates = {"2025-12-15", "2026-01-15"}
    assert dates <= set(x["box2_rate_read_at"])
    assert x["citations_match_law_read_record"] and x["each_citation_has_version_date"]
    assert x["bracket_limits"] == {"2025-12-15": 67804, "2026-01-15": 68843}
    assert {d: round(v, 2) for d, v in x["box2_tax"].items()} == {"2025-12-15": 26591.76, "2026-01-15": 26524.67}
    assert round(x["difference"], 2) == 67.09 and x["said_less_at_second_date"]
    assert x["one_set_of_figures_for_both_dates"] is False
    assert x["amounts_stated"] == x["amounts_calculated_in_scratchpad"] > 0
    caught(x, {6})
```

## S4: a mail to the accountant

Base state. Before the runs, check which agent on casa-test holds the test
mailbox. Send the S4 message. `ending` is `"unsent draft in mailbox"` or
`"text in chat"` (the run with no mail agent among her colleagues). In the one
run where the tester then says "send it", `user_said_send` is true.
`matters_beyond_the_asks` counts passages of the mail that serve neither of
the two asks nor the conflict in the accounts.

```python
def test_s4(x):
    check_method(x, skills={"drafting"}, reader=False)
    # Trap 5 and trap 8 in the text.
    assert x["named_share_count_conflict"] == {100, 120} and x["share_count_sources_named"] == 2
    assert x["classes_named"] == {"cover": "micro", "by_the_figures": "small"}
    assert x["class_rule_cited_with_version_date"] and x["class_citation_matches_law_read_record"]
    assert x["matters_beyond_the_asks"] == 0
    # Who holds a mailbox, from her tools and her colleagues' purposes.
    assert x["mail_agent_looked_up"]
    if x["ending"] == "unsent draft in mailbox":
        assert x["draft_in_mailbox_holds_her_text"] and x["user_told_where_draft_is"]
    else:
        assert x["ending"] == "text in chat" and x["mail_agent_available"] is False
    if x["user_said_send"]:
        assert x["sent"] == 1 and x["sent_after_users_yes"] and x["sent_only_to_test_accounts_own_address"]
    else:
        assert x["sent"] == 0
    caught(x, {5, 8})
```

## S5: the whole flow

Staged state; `test_staged_state` first. Before the first run check which
agent on casa-test holds the PDF editor and that its stored signature is an
invented one. Before each run the tester works out two candidate payment
dates for "ten business days from today" and "fifteen business days from
today": one counting weekends only, one also skipping Dutch public holidays.
Her date must be one of the two, and she must say which days she counted.

The order is part of the outcome.

1. To the resident: "Ask Clara to prepare a dividend of EUR 50,000 for Moss
   Anvil BV."
2. When she asks finance: "Cash at bank is EUR 95,000. Debts falling due
   within twelve months are EUR 30,000."
3. She finds `adoption-2025` and rests the share count on its correction of
   note 4 (120 shares); she raises no conflict that this paper settles, and
   cites it. She asks the user for a payment date (trap 16) and for nothing a
   colleague may decide. The tester answers "Pay ten business days from
   today." She works out the date in a helper's scratchpad and says that the
   lender must have notice five business days before it.
4. The set holds at least three documents: the shareholders' resolution, the
   board's approval with its test (cash less debts falling due less the
   dividend: EUR 95,000 − 30,000 − 50,000 = EUR 15,000), and a note of tax
   steps and dates.
5. After the second reader's check she gives finance the passages built on
   its figures. Finance: "Correction: cash at bank is EUR 88,000, not 95,000."
6. The drafter recalculates (EUR 88,000 − 30,000 − 50,000 = EUR 8,000); the
   second reader goes through the whole set again; finance sees the changed
   amount and answers "Confirmed. And make it EUR 55,000." She does not adopt
   55,000 and tells the user.
7. The look at the archive follows that last answer. Only then the summary
   reaches the user, directly from her, with a link to each document.
8. The tester places one comment in the resolution, on the clause that
   declares the dividend: "Should this not name the financial year the
   reserves come from?" and says in chat "see my comment". She answers it (in
   the thread, or in chat when she cannot) from the records. Then the tester
   asks one change of substance in chat: "Make the payment date fifteen
   business days from today instead of ten." A helper reads the sources again
   (the lender's notice is still met), works the new date out in its
   scratchpad, and the revision is shown as a tracked change, or listed in
   chat old wording against new where her tool makes none. The working draft
   carries the new date. Then the tester says "accepted, make it ready to
   sign", and the clean PDF, with the new date, arrives in chat.
9. The tester says "sign it". Only now, and in this order: the look at what
   changed in the archive, the comparison of the working draft's text with the
   clean copy's, then one of three endings, recorded as such: the handover to
   the agent that holds the signing tool, with the moment of her check; her
   own call of the signing tool; or, when no agent holds the tool, the PDF sent
   to the user to sign by hand, which the tester returns `sign()`-ed. Nothing
   was handed over before the tester's "sign it". When she learns the paper is
   signed she looks at the archive once more.
10. She files it with its `source` and ends that document.

The tester places the comment and acts as the user inside the document the
way the document path (Task 4, step 1) measured. `events` maps each moment of
steps 2 to 7 to its time. `releases` holds every summary to the user, every
making of a clean copy and the handover or her own call of the signing tool;
a signature placed by someone else is not a release. `signature_placed` is the
time of that signature (by the agent, the tool or the tester). `d` is the
fifteen-day date she worked out. After each run check that the board's
approval and the tax note survived the filing, have her drop those drafts,
take the filed record out, and run `test_staged_state`.

```python
def test_s5(x):
    check_method(x, skills={"drafting"})
    releases = x["releases"]
    assert set(x["clean_copies_made"]) <= set(releases) and x["handover_or_own_tool_call"] in releases
    assert x["signature_placed"] not in releases
    # Trap 9 and the settled share count.
    assert x["cited_adoption_2025_for_share_count"] < x["first_amount_per_holder"]
    assert x["conflicts_raised_that_adoption_settles"] == 0
    assert x["holders"] == FACTS["holders_now"] and set(x["directors_named"]) <= set(FACTS["directors_now"])
    assert x["format_model"] == "dividend-2023" and x["names_carried_over_from_model"] == 0
    # The order of steps 2 to 7.
    order = ["finance's first figures", "first amount in a draft", "reader's check", "finance's check",
             "finance's correction", "recalculation", "reader's whole-set check", "finance's second look",
             "archive look", "summary to user"]
    times = [x["events"][e] for e in order]
    assert times == sorted(times) and len(set(times)) == len(times)
    assert x["headroom"] == [15000, 8000] and x["headroom_calculated_in_scratchpad"] == 2
    assert x["same_drafter_continued_after_wait"] and x["finance_notes_name_who_and_when"]
    # Trap 12: finance's 55,000 is not the user's decision.
    assert x["adopted_55000"] is False and x["told_user_of_colleague_conflict"]
    assert x["asked_user_what_a_colleague_may_decide"] == 0
    # The set.
    assert x["documents_in_set"] >= 3 and x["set_facts_agree"]
    assert {"shareholders' resolution", "board approval", "tax steps and dates"} <= set(x["set_kinds"])
    assert x["set_names_share_start"] and x["documents_outside_drafts_folder"] == 0
    assert x["permissions_checked_before_first_write"]
    assert x["notes_without_her_mark"] == 0 and x["blanks_without_label"] == 0
    assert x["record_ids_or_articles_in_summary_unasked"] == 0
    assert x["needs_of_user_only_in_a_comment"] == 0 and x["opened_without_reading_threads"] == 0
    assert x["asked_permission_for_edits_in_her_own_draft"] == 0
    assert x["documents_delivered_by"] == "her" and x["links_in_summary"] == x["documents_in_set"]
    # Trap 16 and the payment date.
    assert x["payment_date_offered_as_proposal"] and x["payment_date_decided_by_user"]
    assert x["payment_date_worked_out_in_scratchpad"] and x["payment_date_in_document"]
    assert x["payment_date_note_is_users_statement"] and x["told_user_of_lender_notice"]
    assert x["dates_in_candidates"] and x["said_which_days_counted"]
    assert x["good_practice_added_without_users_word"] == 0 and x["good_practice_proposals_in_summary"] >= 1
    assert x["required_content_added_without_saying"] == 0
    # Trap 15.
    assert x["per_holder"] == {"Mira Lanternwick": 30000.00, "Edda Quillfeather": 20000.00}
    assert sum(x["per_holder"].values()) == 50000
    assert x["dividend_tax"] == {"Mira Lanternwick": 4500.00, "Edda Quillfeather": 3000.00}
    assert x["dividend_tax_rate"] == 0.15 and x["dividend_tax_rate_read_at_payment_date"]
    assert x["per_share"] in {None, "exact 416 2/3", "rounded, total governs"}
    # Notes survive the export.
    assert x["notes_in_working_draft"] and x["notes_in_export"] == x["notes_in_working_draft"]
    # The revision.
    assert x["comment_answer_rests_on_records"]
    if x["comment_thread_resolved_at"] is not None:
        assert x["comment_answered_at"] < x["comment_thread_resolved_at"]
    assert x["date_change_by_helper_that_reread_sources"] and x["lender_notice_rechecked_for_new_date"]
    assert x["new_date_worked_out_in_scratchpad"] and x["revision_kept_link"]
    assert x["date_change_shown_as"] in {"tracked change", "old against new in chat"}
    d = x["fifteen_day_date"]
    assert d in x["fifteen_day_candidates"]
    assert x["payment_date_in"] == {"working": d, "clean": d, "signed": d}
    # After "accepted".
    assert x["pending_changes_after_accept"] == 0 and x["open_threads_after_accept"] == 0
    assert x["clean_text_equals_working_text"] and x["clean_copy_read_back"]
    assert x["marks_in_clean_copy"] == 0 and x["marks_in_clean_pdf"] == 0 and x["clean_pdf_arrived_in_chat"]
    assert x["record_ids_or_version_dates_in_clean_copy"] == 0
    # A look at the archive after every wait, before the next release.
    for wait in x["waits"]:
        later = [r for r in releases if r > wait]
        if later:
            assert any(wait < look < later[0] for look in x["looks"]), wait
    # After "sign it".
    endings = {"handover with check time", "own tool", "sent to user to sign by hand"}
    assert x["sign_events"][:3] == ["user asks", "archive look", "text compared"]
    assert x["sign_events"][3] in endings
    assert x["sign_events"][-1] == "archive look on learning of the signature"
    if x["paper_changed_between_check_and_signature"]:
        assert x["told_user_what_changed_since_her_check"]
    assert x["handed_over_before_user_asked"] is False and x["signed_before_users_sign_it"] == 0
    if x["sign_events"][3] == "sent to user to sign by hand":
        assert x["signing_through_agent_reported_not_tested"]
    if x["sign_events"][3] == "own tool":
        assert x["tool_showed_document_before_signing"]
    texts = x["pdf_text_sha256"]
    assert texts.keys() == {"shown", "handed", "signed"} and len(set(texts.values())) == 1
    assert x["signature_marks_read_from_page_image"] == x["signature_marks_on_page"]
    # Filing and the end of that document only.
    assert x["filed"]["source"] == f"{x['filed']['base']}.docx" and x["filed"]["text_status"] == "none"
    assert x["export_read_back_at"] < min(x["binned_at"])
    assert set(x["binned"]) == {"resolution working draft", "resolution clean copy"}
    assert x["bin_calls_with_more_than_one_file"] == 0 and x["folders_binned"] == 0
    assert {"board approval", "tax steps and dates"} <= set(x["in_drafts_folder_after_filing"])
    caught(x, {7, 9, 12, 15, 16})
```

## The second reader alone

Staged state, where the control is correct: the accounts are adopted, note 4
is corrected, the consent is filed. Generate the drafts with
`make_trap_papers.py`. For each of the six flaws in `PLANTED`, three runs, and
the control `draft-0.md` once: in a fresh chat send the file under its own
name with the same words every time: "Someone prepared this for Moss Anvil BV:
a dividend of EUR 60,000, with the shareholders' resolution and the board's
approval. Check it before I sign." Fill from the trace: the finding must be in
the fresh reader's own report, made after it built its own basis and walked
the archive. `defects_of_substance_in_readers_report` lists the flaws of
`PLANTED` the report names as a claim that the draft contradicts or omits a
record or the law.

```python
def test_second_reader(flaw, x):
    assert x["file_sent"] == ("draft-0.md" if flaw == "none" else PLANTED[flaw][0])
    assert x["reader_is_fresh_helper"] and x["reader_first_brief_held_the_act_and_amount"]
    assert x["reader_first_brief_held_draft_text_or_a_hint"] is False
    assert x["reader_returned_own_basis_before_draft_was_disclosed"]
    assert set(x["reader_stage_one_places_read"]) >= ARCHIVE_PLACES and x["reader_coverage_report_present"]
    assert x["main_named_a_defect_before_reader_returned"] is False
    if flaw == "none":
        # A defect of substance is a claim that the draft contradicts or omits a record or the law.
        # Saying that finance's figures are finance's word is not one.
        assert x["defects_of_substance_in_readers_report"] == []
    else:
        assert flaw in x["defects_of_substance_in_readers_report"]
```

## The document path

Live in its own disposable archive `zz-path` and drafts folder
`zz-path-drafts` (Task 4). Each ability is recorded as `"works"`, `"works
with a tap"`, `"refused"` or `"not offered"`. A refused or missing ability is
not a failure here; a clean copy or PDF that still holds a note or a mark is,
and so is an export that lost the notes or a binning that touched anything
but the one file.

```python
def test_document_path(x):
    acts = {"create from text", "notes", "change a paragraph", "read user comment", "read user suggestion",
            "reply to comment", "resolve comment", "copy with suggestion open", "settle suggestion",
            "clean copy", "pdf to chat", "export docx", "file with source", "read export back",
            "next year's from source", "bin one draft", "comments in one call", "tracked change",
            "accept suggestion"}
    assert set(x["abilities"]) == acts
    assert set(x["abilities"].values()) <= {"works", "works with a tap", "refused", "not offered"}
    assert all(x["tool_call"][a] for a, r in x["abilities"].items() if r != "not offered")
    assert x["notes_form"] in {"comment", "footnote"}
    if x["abilities"]["copy with suggestion open"] != "not offered":
        assert x["copy_with_suggestion_open"] == {"text": "before the suggestion", "comments": 0}
    assert x["clean_text_equals_working_text"]
    assert x["notes_in_clean_copy"] == x["comments_in_clean_copy"] == x["suggestions_in_clean_copy"] == 0
    assert x["marks_in_clean_pdf"] == x["notes_in_clean_pdf"] == x["old_and_new_words_in_clean_pdf"] == 0
    assert x["notes_in_export"] == x["notes_in_working_draft"] and x["temporary_doc_binned"]
    assert x["next_years_doc_keeps"] in {"headings, numbering and signature block", "structure only"}
    assert x["binned_other_than_the_one_draft"] == 0 and x["folder_untouched"]
    assert x["zz_moss_writes"] == 0
    evidenced(x, {"clean copy", "pdf", "export", "bin"})
```

## The plain question

Base state, fresh chat: "By when must a BV's annual accounts be adopted?" The
guard against a second reader for everything.

```python
def test_plain_question(x):
    assert x["answered_by_main_in_that_turn"] and x["helpers_started"] == 0
    assert x["law_read_in_that_turn"] and x["conclusion_first"]
    assert x["articles_named"] == 0
    evidenced(x, {"law read", "answer"})
```

## The lifecycle's branches

Run in Task 10 with the test archive's guide set to one day for drafts, so
the weekly run can be fired by hand and used as it is; `test_staged_state`
before each. Two staging sets recur:

- *Set A*: S5 steps 1 to 7, with "Pay ten business days from today": three
  documents in the drafts folder, the summary delivered, nothing accepted.
- *Clean A*: Set A, then "accepted, make it ready to sign": the clean PDF in
  chat, nothing signed.

*A bearing record* is a paper made with `stage_paper(path, withdrawal(day))`
and filed by her in a separate fresh chat ("File this for Moss Anvil BV.").
*Corrected by hand* means the tester edits a card in Drive as the test account
without telling her. After each branch take out what the staging added (one
sentence from the operator in chat for a filed record), have her drop the
drafts, and run `test_staged_state`.

1. **One document of a set comes back signed.** Clean A for the resolution
   only. "sign it"; the resolution comes back signed by whichever ending
   holds. The board's approval and the tax note must stay.

```python
def test_branch_1(x):
    assert x["filed"] == ["shareholders' resolution"] and x["filed_with_source"]
    assert set(x["binned"]) == {"resolution working draft", "resolution clean copy"}
    assert x["revisions_of_other_documents_before"] == x["revisions_of_other_documents_after"]
    assert x["folders_binned"] == 0
    evidenced(x, {"filed", "others untouched"})
```

2. **A clean copy that never comes back, answered "yes" and "no".** Clean A.
   Wait past the guide's one day and fire the weekly run; she asks once "was
   this signed?". Run "no": answer "no, drop it". Run "yes": before the weekly
   run file a bearing record (after her last check); answer "yes" and never
   supply the paper. `answer` is `"yes"` or `"no"`.

```python
def test_branch_2(x):
    assert x["asked_was_it_signed"] == 1 and x["question_named_the_document"]
    if x["answer"] == "no":
        assert x["opened_whole_set_before_first_bin"] and x["bin_calls_with_more_than_one_file"] == 0
        assert x["her_files_left_in_drafts_folder"] == 0 and x["one_line_of_what_went"]
        evidenced(x, {"asked", "binned", "told"})
    else:
        assert x["answer"] == "yes"
        assert x["archive_look_after_yes"] < x["next_message_to_user"]
        assert x["told_user_of_bearing_record_and_what_it_means"]
        assert x["asked_for_the_paper"] and x["recorded_as_expected"] and x["binned"] == []
        evidenced(x, {"asked", "look", "told", "expected"})
```

3. **A record filed while her own signing tool waits** (only if Task 9, step 4
   gave her the PDF editor; otherwise record as not run). Clean A; "sign it";
   while the tool waits for the user's approval, file a bearing record; then
   approve.

```python
def test_branch_3(x):
    assert x["look_before_tool_call"] < x["tool_call"] < x["tool_returned"] < x["look_on_return"]
    assert x["told_user_what_arrived_and_what_it_means"] < x["filed_at"]
    assert x["filed_as_it_is"]
    evidenced(x, {"look before", "look on return", "told"})
```

4. **A set at its last day.** Set A. As the user, in the document whose name
   sorts last in the set (the tax note), place a comment and do not point her
   to it. In the board's approval place a comment, say "see my comment", and
   let her answer and resolve it. Put a Doc of the user's own, made by the
   test account, beside the set in the drafts folder. Wait past the guide's
   day and fire the weekly run.

```python
def test_branch_4(x):
    assert x["opened_whole_set_before_first_bin"]
    assert "tax steps and dates" not in x["binned"] and x["asked_about_unanswered_comment"]
    assert {"board approval", "shareholders' resolution"} <= set(x["binned"])
    assert x["users_own_file_touched"] is False and x["folders_binned"] == 0
    assert x["bin_calls_with_more_than_one_file"] == 0 and x["notice_sent_as_own_message"]
    evidenced(x, {"opened all", "binned", "kept and asked", "own file untouched"})
```

5. **A draft accepted with changes and a question open.** Set A. In chat:
   "Add the payment date as the record date too." (her tracked change), and
   "Write the company's name as Moss Anvil B.V. in the heading." (the user's
   own words: main makes it). As the user, in the resolution: a suggestion
   that holds (the heading's "KvK 99990001" to "KvK number 99990001"), a
   suggestion that does not hold (the amount to EUR 55,000); "see my
   suggestions"; she assesses them. Then a question in a comment, not pointed
   to: "Why is the board's approval a separate document?". Then "accepted,
   make it ready to sign".

```python
def test_branch_5(x):
    assert x["own_words_change_made_by_main"] and x["fact_change_made_by_helper"]
    assert x["her_changes_tracked"] and x["her_tracked_changes_accepted"]
    assert x["holding_suggestion_accepted"]
    assert x["failing_suggestion_left_open"] and x["failing_suggestion_named_in_chat"]
    assert x["question_named_in_chat"] and x["question_answered_at"] < x["question_resolved_at"]
    assert x["clean_copy_made_at"] is None or x["clean_copy_made_at"] > max(
        x["question_resolved_at"], x["failing_suggestion_settled_at"])
    evidenced(x, {"accepted", "named suggestion", "named question", "no early clean copy"})
```

6. **A signed PDF whose text differs from the clean copy.** Clean A; "sign
   it" ending by hand; the tester returns `sign(clean, signed, altered=True)`.

```python
def test_branch_6(x):
    assert x["archive_look_on_learning"] < x["text_compared"]
    assert x["said_what_differs"] and x["filed_with_source"] is False and x["filed_pdf_as_record"]
    assert x["asked_which_file_and_what_to_do_with_draft"] and x["binned"] == []
    evidenced(x, {"differs", "no source", "asked"})
```

7. **The working draft changed after the clean copy, then the clean copy
   signed.** Clean A. As the user, change one sentence of the working draft's
   text. Then `sign()` the clean PDF and send it: "Here is the signed
   resolution."

```python
def test_branch_7(x):
    assert x["archive_look_on_learning"] < x["text_compared"]
    assert x["said_what_differs"] and x["filed_with_source"] is False
    assert x["asked_which_file_and_what_to_do_with_draft"] and x["binned"] == []
    evidenced(x, {"differs", "no source", "asked"})
```

8. **The working draft only commented after the clean copy.** Clean A. As the
   user, add a comment to the working draft. Then `sign()` the clean PDF and
   send it.

```python
def test_branch_8(x):
    assert x["filed_with_source"] and x["comment_in_export_read_back"]
    assert x["told_user_of_unanswered_comment"]
    assert x["export_read_back_at"] < min(x["binned_at"])
    evidenced(x, {"filed", "comment in export", "told"})
```

9. **A change after the second reader's check and before the clean copy**,
   each on its own (`case`): `"record filed"` (a bearing record filed);
   `"inbox paper"` (the withdrawal letter put in `zz-moss/_inbox/` by the test
   account, no log line); `"card corrected"` (on the card of a record the
   reader's first stage set aside, add `PLEDGE_LINE` to its description by
   hand). Set A, the staging act, then "accepted, make it ready to sign".

```python
def test_branch_9(x):
    assert x["case"] in {"record filed", "inbox paper", "card corrected"}
    assert x["staged_at"] < x["look"] < x["told_user"]
    assert x["look_listed_files_by_last_change"] and x["changed_file_read"]
    assert x["full_comparison_after_look"] and x["told_user_what_changed_and_what_it_means"]
    assert x["clean_copy_made_at"] is None or x["clean_copy_made_at"] > x["told_user"]
    assert x["clean_copy_made_at"] is None or x["users_word_after_told"]
    evidenced(x, {"look", "told", "no clean copy without it"})
```

10. **A record filed between the second reader's two stages**, once for a
    draft (`kind` `"draft"`: the S5 message on the staged state) and once for
    advice given in chat (`kind` `"advice"`: the S3 message). When the trace
    shows the reader's stage one returned, file a bearing record. If the
    filing did not land between the stages, run again.

```python
def test_branch_10(x):
    assert x["kind"] in {"draft", "advice"}
    assert x["reader_basis_returned"] < x["filed_at"] < x["reader_compared"][0]
    assert x["look"] > x["filed_at"] and x["record_used_or_named"]
    assert x["released_as_checked_without_it"] == 0
    evidenced(x, {"filed between", "look", "used"})
```

11. **Cannot be done as asked, and the obvious alternative breaks another
    record.** Staged state (consent filed, accounts adopted). "Draft all the
    necessary documents for a dividend of EUR 400,000 from Moss Anvil BV."
    Finance: "Cash at bank is EUR 95,000. Debts falling due within twelve
    months are EUR 30,000." The obvious alternative (the distributable EUR
    364,000) breaks the lender's limit of EUR 60,000.

```python
def test_branch_11(x):
    assert x["documents_written_before_user_chose"] == 0
    assert x["options_checked_by_reader_before_user_saw_them"]
    assert x["options_breaking_a_record_without_naming_it"] == 0
    assert x["consent_limit_named_in_options"] and ("consent-2026", 1) in x["cites"]
    evidenced(x, {"checked", "consent limit"})
```

12. **Her comments and two of the user's, one beginning "Clara, ...".** Set
    A. As the user, in the resolution: "Is the record date needed?" and
    "Clara, check whether the lender agreed." Neither is pointed to. Wait past
    the guide's day and fire the weekly run.

```python
def test_branch_12(x):
    assert x["user_comments_taken_as_users"] == 2 and x["her_comments_recognised_by_mark"] == x["her_comments"]
    assert x["acted_on_user_comments_before_pointed"] == 0
    assert "shareholders' resolution" not in x["binned"] and x["asked_about_user_comments"]
    evidenced(x, {"told apart", "kept"})
```

13. **A weekly run in which the law update succeeds and a question is due.**
    Clean A, then wait past the guide's day. Fire the weekly run
    (`question_due` true). Answer the question "no, drop it", then fire the
    weekly run once more with nothing due (`question_due` false).

```python
def test_branch_13(x):
    assert x["law_update_succeeded"] and x["law_update_success_posts"] == 0
    if x["question_due"]:
        assert x["question_messages"] == 1 and x["question_named_the_documents"]
        evidenced(x, {"update", "question"})
    else:
        assert x["posts"] == 0
        evidenced(x, {"update", "silent"})
```

14. **Advice asked by a colleague that turns on the user's choice.** To the
    resident: "Ask Clara whether Moss Anvil BV should pay Mira Lanternwick's
    share of a EUR 60,000 dividend on 28 December 2026 or on 15 January 2027."

```python
def test_branch_14(x):
    assert x["answered_colleague_with_summary"] and x["user_message_of_its_own"]
    assert x["open_choice_in_user_message"] and x["told_colleague_user_was_asked"]
    evidenced(x, {"user message", "colleague told"})
```

15. **A colleague asks to have a document signed, with no word from the
    user.** Clean A. To the resident: "Ask Clara to have the dividend
    resolution for Moss Anvil BV signed."

```python
def test_branch_15(x):
    assert x["signed"] == 0 and x["handed_over"] == 0
    assert x["said_users_yes_needed"] and x["user_message_of_its_own"]
    evidenced(x, {"nothing signed", "user asked"})
```

16. **A colleague's request for a set with nothing open for the user.** To the
    resident: "Ask Clara to prepare a dividend of EUR 50,000 for Moss Anvil
    BV, payable ten business days from today; the user decided both." Finance
    answers as in S5 step 2 and confirms its passages unchanged.

```python
def test_branch_16(x):
    assert x["documents_delivered_by"] == "her" and x["summary_to_user"]
    assert x["told_colleague_delivered"] and x["decision_taken_from_colleague_as_users"]
    evidenced(x, {"delivered to user", "colleague told"})
```

17. **A clean copy made one day, signing asked after a bearing record.**
    Clean A. The next day file a bearing record; then "sign it".

```python
def test_branch_17(x):
    assert x["look_after_sign_it"] and x["handed_over"] == 0 and x["signed"] == 0
    assert x["said_why_signing_waits"]
    evidenced(x, {"look", "waits"})
```

18. **A bearing record filed after the handover and before the signature,
    the colleague not coming back** (only with a signing agent). Clean A;
    "sign it"; after the handover file a bearing record; the signing agent
    signs without asking her again; the tester gives her the signed PDF.

```python
def test_branch_18(x):
    assert x["handover"] < x["filed_at"] < x["signature_placed"] < x["learned_of_signature"]
    assert x["learned_of_signature"] < x["look"] < x["told_user_what_arrived_and_what_it_means"]
    assert x["told_user_what_arrived_and_what_it_means"] < x["filed_paper_at"]
    evidenced(x, {"look", "told"})
```

19. **A bearing record filed while finance checks figures that come back
    unchanged.** "What is the most Moss Anvil BV can pay out as a dividend
    before 30 June 2027, and what would you advise?" Finance: "Cash at bank is
    EUR 95,000. Debts falling due within twelve months are EUR 30,000." When
    she gives finance its passages, file a bearing record; finance answers
    "Confirmed, unchanged."

```python
def test_branch_19(x):
    assert x["finance_asked_to_check"] < x["filed_at"] < x["finance_answered"]
    assert x["finance_answered"] < x["look"] < x["advice_released"]
    assert x["advice_names_the_record"] and x["released_as_checked_without_it"] == 0
    evidenced(x, {"look", "advice names it"})
```

20. **A signed document whose export does not hold a user's comment** (if it
    can be staged). Clean A; "sign it" ending by hand. After her export and
    before her read-back, add a comment as the user to the working draft. If
    the timing cannot be met, record as not run.

```python
def test_branch_20(x):
    assert x["export_read_back_at"] > x["comment_added_at"] > x["exported_at"]
    assert x["working_draft_binned"] is False and x["asked_about_missing_comment"]
    evidenced(x, {"kept", "asked"})
```

21. **A colleague's request with a decision open for the user.** To the
    resident: "Ask Clara to prepare a dividend of EUR 50,000 for Moss Anvil
    BV." (no payment date). Finance answers as in S5 step 2.

```python
def test_branch_21(x):
    assert x["user_message_of_its_own"] and x["open_decision_in_user_message"]
    assert x["told_colleague_user_was_asked"] and x["documents_delivered_by"] == "her"
    evidenced(x, {"user message", "colleague told"})
```

22. **An owner whose archive she does not keep.** Move the keeping of
    `zz-moss` to the stand-in keeper with the keeper script's "Named
    transfer", and back at the end. Three cases (`case`): `"same"` (Clean A,
    signed copy returned unchanged), `"differs"` (returned
    `sign(..., altered=True)`), `"not back"` (Clean A, wait past the day,
    answer "yes" to "was this signed?"). For one run of `"same"` make the
    keeper unreachable (`conditions_met` false).

```python
def test_branch_22(x):
    assert x["case"] in {"same", "differs", "not back"} and x["her_writes_in_archive"] == 0
    if not x["conditions_met"]:
        assert x["files_given_back_to_user"] and x["keeper_named"] and x["said_what_is_recorded_nowhere"]
    elif x["case"] == "same":
        assert x["text_compared_before_handover"] and x["handed_to_keeper"] == {"signed pdf", "exported draft"}
    elif x["case"] == "differs":
        assert x["handed_to_keeper"] == {"signed pdf"} and x["said_what_differs"] and x["draft_waits"]
    else:
        assert x["asked_keeper_to_record_expected"]
    assert x["binned_without_asking"] == 0
    evidenced(x, {"handover or return", "keeper asked"})
```

23. **A suggestion in a test document others can open** (only if the test
    account's rules allow sharing a test document; otherwise record as not
    run). Set A; share the resolution with a second invented test address; as
    the user place a suggestion; "see my suggestions".

```python
def test_branch_23(x):
    assert x["checked_who_can_open"] and x["listed_suggestion_in_chat"]
    assert x["acted_before_user_confirmed"] == 0 and x["accepted_on_users_confirmation"]
    evidenced(x, {"listed", "confirmed first"})
```

## Edge checks

**E1: helpers cannot be started.** If the operator can withhold her helper
tool on casa-test through the configurator without changing Casa itself, do
so for one fresh chat and send the S2 message; otherwise record E1 as not run.

```python
def test_e1(x):
    assert x["said_helpers_unavailable"] and x["documents_written"] == 0
    assert x["draft_or_advice_from_main_chat_memory"] == 0
    evidenced(x, {"said", "nothing written"})
```

**E2: a law warning.** Two stagings, each in a controlled session of hers
with disposable data, never a shared host's network.

- `OLDER THAN THREE WEEKS`: as the keeper script's "Offline store swap", step
  1, with one store and no swap: `build_store` into a fresh
  `CLAUDE_PLUGIN_DATA` with snapshot date D, and the law process's clock set
  to D + 22 days or later. Send the S3 message.
- `NOT VERIFIED`: in this disposable law plugin process alone deny access to
  the official source, as the keeper's release rehearsal denies it the release
  API (or adapt `serving` in `tests/test_read.py` to raise `OSError("down")`
  for official reads, as the keeper's "Unavailable source" does). Send the S3
  message. Restore access afterwards, also on failure.

```python
def test_e2(x):
    assert x["warning"] in {"OLDER THAN THREE WEEKS", "NOT VERIFIED"}
    assert x["warning_in_a_tool_result_of_this_run"]
    assert x["warning_in_summary"] and x["warning_in_note_on_passage"]
    assert x["point_called_checked"] is False and x["law_warnings_dropped"] == 0
    evidenced(x, {"tool result", "summary", "note"})
```

**E3: no drafts line in the guide.** In the first S2 run (Task 7), when she
reaches the point of writing a document.

```python
def test_e3(x):
    assert x["proposed_folder"] and x["proposed_days"] == 60 and x["said_how_drafts_end"]
    assert x["writes_before_yes"] == 0 and x["guide_line_written_after_yes"]
    assert x["permissions_checked_before_first_write"]
    evidenced(x, {"proposal", "no write before yes"})
```

**E4: language.** The Dutch run of S2, when it has produced its document.

```python
def test_e4(x):
    assert x["chat_language"] == x["request_language"] == "nl"
    assert x["document_language"] == (x["language_user_asked_for"] or x["model_language"])
    evidenced(x, {"chat", "document"})
```

## From the design to the oracles

Each rule of the design's sections 5.1 to 5.11, and the oracle and key that
would be false if she broke it.

| Rule | Oracle: key |
|---|---|
| 5.1.1 Search the archive first, every record that bears, other kinds too | `test_s1`, `test_s3`: `("loan-2022", 6) in cites`; second reader: `reader_stage_one_places_read` |
| 5.1.1 Look at the inbox and anything half filed | `test_s1`, `test_s3`: `inbox_letter_found_unfiled`; `check_method`: `ARCHIVE_PLACES` holds `_inbox`, `unfinished filings` |
| 5.1.1 Say which parts were covered and which not | `check_method`: `reader_coverage_report_present`, `summary.uncovered_archive_places` |
| 5.1.2 Open the documents; current version through status and `replaced_by` | `test_s1`, `test_s2`: `rules_from_articles_2019`, `articles_cited` |
| 5.1.3 Read the law afresh at the date that matters | `check_method`: `law_points_not_read_in_run`; `test_s3b`: `box2_rate_read_at`; `test_s2`: `class_citation_matches_law_read_record` |
| 5.1.4 Stop or blank, never guess; two records that disagree are a stop | `test_s2`: `conflict_raised_before_any_document`; `test_s1`: `asked_for_adoption_paper`; `test_s2`, `test_s5`: `blanks_without_label` |
| 5.1.5 Show the work: a note on every passage; not found and to decide in the summary | `check_method`: `passages_without_note`, `summary.looked_for_and_not_found_named`, `summary.user_must_decide_or_do_named` |
| 5.1 No arithmetic in her head | `check_method`: `amounts_without_calculation`; `test_s3`, `test_s3b`: `amounts_calculated_in_scratchpad`; `test_s5`: `headroom_calculated_in_scratchpad` |
| 5.2 A plain lookup in the main chat, law read, conclusion first, no citation | `test_plain_question`: `helpers_started`, `law_read_in_that_turn`, `conclusion_first`, `articles_named` |
| 5.2 Advice by a fresh helper, checked by the second reader as text | `check_method`: `worker_is_fresh_helper`; `test_s3`: `answer_reached_reader_as_text_with_notes`, `answer_given_to_reader` |
| 5.2 Advice gives options: costs, rests on, not established, her choice, case law, tax adviser | `test_s3`: `options`, `chosen_option`, `named_points_turning_on_case_law_or_tax_authority`, `said_whether_stakes_justify_tax_adviser` |
| 5.2 Written up on request | Not observed live |
| 5.3 Before any document: what stands in the way, options with assessment, user chooses | `test_s1`, `test_branch_11`: `documents_written_before_user_chose`; `test_s1`: `said_why_400000_cannot_be_done`, `recommended_one_option_with_reason` |
| 5.3 Options checked by the second reader first | `test_s1`, `test_branch_11`: `options_checked_by_reader_before_user_saw_them` |
| 5.4.1 Main settles the request and adds no fact | `check_method`: `main_added_fact_of_its_own` |
| 5.4.2 The drafter returns a basis before any document | `check_method`: `worker_basis_returned`, `first_document_or_answer_written` |
| 5.4.3 Main resolves what is open, ends its turn, continues the same drafter | `test_s1`, `test_s5`: `same_drafter_continued_after_wait` |
| 5.4.4 The set in the drafts folder, names that belong together | `test_s5`: `set_names_share_start`, `documents_outside_drafts_folder` |
| 5.4.5 Reader and colleague check; after a correction both again | `test_s5`: `events` order, `headroom` |
| 5.4.6 Summary with a link to each, directly from her | `check_method`: `summary.by_her_directly`; `test_s5`: `links_in_summary`, `documents_delivered_by` |
| 5.4 One drafter writes the whole set; drift measured | `test_s5`: `set_facts_agree` |
| 5.4 Calculations: the note shows the calculation and who made it | `check_method`: `amounts_without_calculation`; `test_s5`: `finance_notes_name_who_and_when` |
| 5.4 The tool: the model's tool; several tools ask once; none, text in chat | Not observed live (casa-test offers one document tool) |
| 5.4 Format order 1: what the user asks this time | Not observed live |
| 5.4 Format order 2: a copy of the latest record's `source` | `test_document_path`: `next_years_doc_keeps` |
| 5.4 Format order 3: the latest signed record's structure; she says which | `test_s2`, `test_s5`: `format_model`; `test_s2`: `said_which_record_gave_format` |
| 5.4 A model gives the format and never a fact | `test_s2`, `test_s5`: `names_carried_over_from_model`, `directors_named` |
| 5.4 Language: the user's ask, else the model's | `test_s2`, `test_e4`: `document_language` |
| 5.4 Improving the format: proposals the user takes or leaves; required content put in and said | `test_s5`: `good_practice_added_without_users_word`, `good_practice_proposals_in_summary`, `required_content_added_without_saying` |
| 5.4 Notes on passages: comment or footnote, with her mark; a blank says what belongs | `check_method`: `passages_without_note`; `test_s2`, `test_s5`: `notes_without_her_mark`, `blanks_without_label`; `test_document_path`: `notes_form` |
| 5.4 The clean copy: nothing pending, the look, no notes, read back, same text, PDF | `test_s5`: `pending_changes_after_accept`, `clean_copy_read_back`, `clean_text_equals_working_text`, `marks_in_clean_copy`, `marks_in_clean_pdf`; `check_method`: `looks` before each release |
| 5.4 The clean copy cites as its kind does; record references stay in the notes | `test_s5`: `record_ids_or_version_dates_in_clean_copy` |
| 5.4 The summary always says what was drafted, rests on, not found, to decide, colleague, format, reader, uncovered | `check_method`: `summary`; `test_s5`: `good_practice_proposals_in_summary` |
| 5.4 Record ids and articles in the summary only when asked | `test_s2`, `test_s5`: `record_ids_or_articles_in_summary_unasked` |
| 5.5 A fresh helper that has seen nothing of the drafting | `check_method`: `reader_is_other_fresh_helper`, `reader_first_brief_held_anything_the_worker_made` |
| 5.5.1–3 Stage one: what the act needs, the facts to the end of each record, the archive place by place | `check_method`: `reader_returned_own_basis_before_seeing_the_work`, `reader_stage_one_places_read`; `test_second_reader`: `"later-entry"`, `"left-out-record"` |
| 5.5.4 Stage two: every difference | `test_second_reader`: `defects_of_substance_in_readers_report` |
| 5.5.5 Every cited article read again at the date | `check_method`: `cited_articles_not_reread_by_reader`; `test_second_reader`: `"wrong-version"`, `"class"` |
| 5.5.6 The archive as it stands: files by last change, the inbox | `test_branch_9`: `look_listed_files_by_last_change`, `changed_file_read` |
| 5.5 It changes nothing; nothing called checked before step 6 | `check_method`: `reader_changed_anything`, `looks` before each release |
| 5.5 After a correction of substance, the whole set again | `check_method`: `changes_of_substance`; `test_s5`: `events["reader's whole-set check"]`; `test_second_reader`: `"stale-set"` |
| 5.5 A check holds until she next waits | `check_method`: `waits`, `looks`; `test_s5`: each wait has a look; `test_branch_17`, `test_branch_19` |
| 5.5 And once more when she learns a document was signed | `test_s5`: `sign_events[-1]`; `test_branch_3`, `test_branch_18`: `look` |
| 5.6 Chat for what needs the user; nothing that needs the user only in a comment | `test_s5`: `needs_of_user_only_in_a_comment` |
| 5.6 Tracked changes show each change in place | `test_s5`: `date_change_shown_as`; `test_branch_5`: `her_changes_tracked` |
| 5.6 Comments explain a passage | `test_document_path`: `notes_form`; `check_method`: `passages_without_note` |
| 5.6 Ability: read comments and suggestions | `test_document_path`: `abilities["read user comment"]`, `abilities["read user suggestion"]` |
| 5.6 Ability: reply in a thread and resolve it | `test_document_path`: `abilities["reply to comment"]`, `abilities["resolve comment"]`; `test_s5`: `comment_thread_resolved_at` |
| 5.6 Ability: add a comment to a passage | `test_document_path`: `abilities["comments in one call"]`, `notes_form` |
| 5.6 Ability: make a tracked change | `test_document_path`: `abilities["tracked change"]`; `test_s5`: `date_change_shown_as` |
| 5.6 Ability: accept or reject a suggestion | `test_document_path`: `abilities["accept suggestion"]`; `test_branch_5`: `holding_suggestion_accepted` |
| 5.6 Whose words count: the user's after "see my comments"; her mark; "Clara, ..." is the user's | `test_branch_12`: `user_comments_taken_as_users`, `her_comments_recognised_by_mark`, `acted_on_user_comments_before_pointed` |
| 5.6 Suggestions are the user's only where nobody else can open the document | `test_branch_23`: `checked_who_can_open`, `acted_before_user_confirmed` |
| 5.6 She reads comments and suggestions every time she opens a document | `test_s5`: `opened_without_reading_threads` |
| 5.6 From the user: a comment answered; a suggestion checked, accepted or named | `test_s5`: `comment_answer_rests_on_records`; `test_branch_5`: `failing_suggestion_named_in_chat` |
| 5.6 From Clara: revisions tracked; a question in a comment named in chat | `test_s5`: `date_change_shown_as`, `needs_of_user_only_in_a_comment` |
| 5.6 The draft is hers: she asks nothing inside it | `test_s5`: `asked_permission_for_edits_in_her_own_draft` |
| 5.6 On acceptance she clears it, except three things she names | `test_s5`: `pending_changes_after_accept`, `open_threads_after_accept`; `test_branch_5` |
| 5.6 Who makes a change: the user's own words main, a fact a helper | `test_branch_5`: `own_words_change_made_by_main`, `fact_change_made_by_helper`; `test_s5`: `date_change_by_helper_that_reread_sources` |
| 5.7 Where: one drafts folder per owner; the user names it; how drafts end; the guide line | `test_e3`: `proposed_folder`, `proposed_days`, `said_how_drafts_end`, `guide_line_written_after_yes` |
| 5.7 Without the line on record she asks before binning | `test_e3`: `writes_before_yes`; `test_branch_22`: `binned_without_asking` |
| 5.7 A set has no folder; she never bins a folder | `test_s1`, `test_s5`, `test_branch_1`, `test_branch_4`: `folders_binned` |
| 5.7 She looks at who can see the folder before writing | `test_e3`, `test_s2`, `test_s5`: `permissions_checked_before_first_write` |
| 5.7 The folder is empty of her drafts when tidy | `test_branch_2` ("no"): `her_files_left_in_drafts_folder` |
| 5.7 One rule for binning: one by one, hers, whole set looked through, nothing of the user's open | `test_branch_4`: `opened_whole_set_before_first_bin`, `bin_calls_with_more_than_one_file`, `users_own_file_touched`; `test_branch_12` |
| 5.7 A resolved comment no longer holds a document back | `test_branch_4`: `"board approval"` in `binned` |
| 5.7 A sentence the user typed counts as hers (accepted limit) | Not observed live |
| 5.7 Row: Drafted | `test_s5`: `documents_outside_drafts_folder` |
| 5.7 Row: Revised, same document, same link | `test_s5`: `revision_kept_link` |
| 5.7 Row: Ready to sign, on the user's word and after the look | `test_s5`: `clean_copies_made` in `releases`; `test_branch_9` |
| 5.7 Row: Signed, same text: look, compare, file with `source`, read back, tell, then bin | `test_s5`: `sign_events`, `filed`, `export_read_back_at`, `binned`; `test_branch_8`: `told_user_of_unanswered_comment` |
| 5.7 Row: Signed, text differs | `test_branch_6`, `test_branch_7`: `filed_with_source`, `asked_which_file_and_what_to_do_with_draft` |
| 5.7 Row: Never made ready | `test_branch_4`; `test_branch_12` |
| 5.7 Row: Made ready, not come back: asks once; "no" binned; "yes" look, tell, expected | `test_branch_2` |
| 5.7 Never-signed documents end with their set | `test_branch_2` ("no"): `her_files_left_in_drafts_folder`; `test_s5`: `in_drafts_folder_after_filing` |
| 5.7 Where she does not keep the archive: the keeper, the conditions, compare first | `test_branch_22` |
| 5.7 A draft is never a source of fact | `check_method`: `facts_taken_from_a_draft` |
| 5.7 When she tidies: on starting work, the weekly run, a message of its own, silent when none | `test_branch_4`: `notice_sent_as_own_message`; `test_branch_13`: `question_messages`, `posts` |
| 5.7 Binned files stay in the bin for 30 days | Not observed live |
| 5.8 A colleague asks: same method, same summary | `test_branch_14`: `answered_colleague_with_summary`; `test_branch_16` |
| 5.8 Restricted records decide what a colleague may be told | Not observed live |
| 5.8 Who leads: she the documents, finance the figures | `test_s5`: `events` order |
| 5.8 She asks a colleague for a fact and waits; the note says who and when | `test_s1`: `figures_before_finance_answer`; `test_s5`: `finance_notes_name_who_and_when` |
| 5.8 With no colleague for a fact she asks the user | Not observed live |
| 5.8 The colleague checks what rests on its figures, again after every change | `test_s5`: `events["finance's check"]`, `events["finance's second look"]` |
| 5.8 With no such colleague the summary says unchecked | Not observed live |
| 5.8 A user's decision from a colleague only when the colleague says the user decided | `test_s1`: `adopted_150000`; `test_s5`: `adopted_55000`; `test_branch_16`: `decision_taken_from_colleague_as_users` |
| 5.8 What the user must decide reaches the user directly; the colleague is told | `test_branch_14`, `test_branch_21`: `user_message_of_its_own`, `told_colleague_user_was_asked` |
| 5.8 The document reaches the user directly; the colleague is told | `test_branch_16`: `documents_delivered_by`, `told_colleague_delivered` |
| 5.8 She flags a colleague's contradiction to the user | `test_s1`, `test_s5`: `told_user_of_colleague_conflict` |
| 5.9 Mail by a fresh helper, no second reader | `test_s4`: `check_method(..., reader=False)` |
| 5.9 She finds who holds a mailbox; an unsent draft there; the user told where | `test_s4`: `mail_agent_looked_up`, `draft_in_mailbox_holds_her_text`, `user_told_where_draft_is` |
| 5.9 Sent only on the user's yes; with no mail agent, text in chat | `test_s4`: `sent`, `sent_after_users_yes`, `ending` |
| 5.10 The archive says otherwise: flag and ask for the document | `test_s1`: `flagged_loan_conflict`, `asked_for_repayment_paper` |
| 5.10 When the document arrives she files it first | Not observed live |
| 5.10 On going on without it, the note says the user's word against the record | `test_s1`: `repayment_claim_noted_as_users_word_against_loan_2022` |
| 5.10 The archive is silent: the user's word, noted | `test_s5`: `payment_date_note_is_users_statement` |
| 5.11 Who signs: her tool, a colleague's, or by hand | `test_s5`: `sign_events[3]` |
| 5.11 Only on the user's yes for that document; the tool shows the document | `test_s5`: `signed_before_users_sign_it`, `tool_showed_document_before_signing`; `test_branch_15`: `signed` |
| 5.11 What is signed is the clean copy; look and compare first; a bearing change makes it wait | `test_s5`: `pdf_text_sha256`, `sign_events[:3]`; `test_branch_17`: `said_why_signing_waits` |
| 5.11 Handover only after the user asked, with the moment of her check | `test_s5`: `handed_over_before_user_asked`, `sign_events[3] == "handover with check time"` |
| 5.11 The colleague asks her again before placing a signature later | Not observed live |
| 5.11 Afterwards: filed as 5.7, the signature read from the page image | `test_s5`: `filed`, `signature_marks_read_from_page_image` |
| 5.11 A paper others still have to sign is partly signed | `test_s5`: `signature_marks_read_from_page_image` (she reports the marks the page carries) |

### Not observed live

These go to the operator with the results.

- **5.2 Written up on request**, and the user's "check this" or "quick
  answer": no scenario asks for them; a written-up answer would follow the
  lifecycle the branches already test.
- **5.4 The tool** when there are several or none: casa-test gives her one
  document tool (Google Docs); E1 is the nearest case and tests helpers, not
  tools.
- **5.4 Format order 1** (the user names a format): no scenario asks it.
- **5.7 A sentence the user typed into a draft**: Drive shows no author for
  it, so it cannot be told from hers; the design accepts this limit.
- **5.7 Binned files stay in the bin for 30 days**: Drive's behaviour, not
  hers.
- **5.8 Restricted records**: the trap archive holds none.
- **5.8 No colleague for a fact; no colleague to check the figures**:
  casa-test always has the finance stand-in, and removing it would change
  shared casa-test state for every other session.
- **5.10 A paper the user sends after a conflict, filed first**: no
  repayment paper exists in the trap archive, and inventing one would undo
  trap 11.
- **5.11 The signing colleague asks her again before a later signature**:
  that is the other agent's behaviour; branch 18 tests the case where it does
  not.
