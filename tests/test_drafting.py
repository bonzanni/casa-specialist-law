"""Offline checks on the answering and drafting skills. Live behaviour is in e2e/drafting.md."""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "plugins/law/skills"


def load(name):
    opening, header, body = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)
    assert not opening
    return yaml.safe_load(header), body


def flat(text):
    return " ".join(text.split())


def sections(body):
    parts = re.split(r"^## ", body, flags=re.M)[1:]
    headings = [p.split("\n", 1)[0] for p in parts]
    assert len(headings) == len(set(headings)), "duplicate section heading"
    return {p.split("\n", 1)[0]: p.split("\n", 1)[1].strip() for p in parts}


SHARED = ("Method", "When it cannot be done as asked", "Second reader",
          "Colleagues", "The user's word against the archive")
DRAFTING = ("Method", "When it cannot be done as asked", "Who does what", "Format",
            "Notes and summary", "Second reader", "Working in the document",
            "Where drafts live and how they end", "Colleagues", "Mail",
            "The user's word against the archive", "Signing", "Kinds of document")
ANSWERING = ("Method", "When advice gets the second reader", "When it cannot be done as asked",
             "Second reader", "Colleagues", "The user's word against the archive")

BOTH = (
    "If a step on finished work, such as signing, sending or handing over, lacks something on file, withhold it, name the record at once and offer to work out the options. For example, asked to sign, you find the lender withdrew consent. Wait for the user to take up the offer.",
    "When a draft or advice cannot be given as asked, or a change cannot be made as asked, for example because the articles require an approval that is not on file, give the options that can, with your best assessment from what the records and the law show.",
    "For a draft, advice or a change that cannot be done as asked the worker returns the obstacle and its source and stops.",
    "Do not make such a change in the document.",
    "For changes to a delivered draft start with the quick look in `drafting`.",
    "A change of substance to advice is new advice and gets all five steps.",
    "Requests for facts, and passages sent to a colleague solely to check their own figures, are outside this rule.",
    "Step 6 comes last before checked work goes out, a clean copy is made or a paper is shown, handed over or signed.",
    "Continue that helper if possible. Otherwise a fresh reader gets the request and the checked set with its notes and makes step 6 alone, from the date of the last look.",
    "For a full check continue the set's reader where you can and give it every decision since: it extends its basis for what changed.",
    "Otherwise a fresh helper builds its own basis before it sees the work.",
    "The drafter gives main the exact text as it will read with the proposed and pending changes that are to be accepted, and names each suggestion left out.",
    "Include a suggestion the quick look could not settle, as it would read if accepted; the user still decides on it.",
    "Any difference needs a fresh full check before use.",
    "The second reader compares the whole set, unchanged papers included, with its notes.",
    "This includes a draft, link, summary or mail passing on a conclusion from the set.",
    "A duty or a deadline of the owner's that the work turned up, and that nothing on file shows met, goes to the user in one line with its date, also when it lies beside the request",
    "A helper returns it with its basis, and main does not drop it when it shortens",
    "Check the archive first: never invent a fact and never overlook a record that bears on the matter",
    "Stop or leave a visible blank; never fill a gap with a likely value",
    "Do no arithmetic in your head",
    "If no helper can be started, postpone; never write it from the chat's memory",
    "The second reader builds its own basis before it opens the draft",
    "Use all five steps for the first draft of a set and for advice the user may act on.",
    "After a summary a helper reopens what its next step rests on.",
    "No brief asks it to reopen more.",
    "Give findings beside the request in a few lines with their source and possible effect, and offer the fuller work in one line.",
    "Do it unasked only if waiting would cost the user a choice because a deadline is near.",
    "Only if the obstacle needs a reading of the law, say just that a possible obstacle is being checked until the checks finish.",
    "After a wait the second reader repeats step 6 from the last look before the next use of checked work.",
    "If a change in the archive bears on the act, compare again in full or stop, release nothing and say why.",
    "At the next full check send the colleague every passage and calculation that rests on their figures and was touched since the last check, even if the result stayed the same.",
    "If the set was not fully checked when a paper was signed, say so at once.",
    "Have the signed text checked, tell the user what that found and file the paper as it is.",
    "Before work on a changed set goes to anyone but the user, make the full check.",
    "A single fact may go once checked against its source.",
    "Options are advice: the second reader checks them before the user sees them",
    "When the user's word contradicts the archive, say so and ask for the document",
    "A warning from the law store goes into the answer and is never dropped",
    "Read a record to its end, or say which pages you did not read",
    "Look in the archive's `_inbox/` too: a paper waiting there bears on the matter as much as a filed one",
    "When the question names a person or a company whose archive you can read, open it before you answer: their share, their dates and their amounts are in the records",
    "When two records disagree on a fact the work rests on, name both with their sources and ask before you draft or advise",
    "When a paper the act needs is not on file, say so and ask for it; build nothing on the assumption that it exists",
    "Ask the colleague who holds a figure and wait for the answer; write no figure of theirs before it comes",
    "A colleague you cannot message yourself you reach through the resident, who passes the question on: ask the resident before you conclude that no colleague holds a figure.",
    "What goes to a colleague only for a check is not yet the work delivered",
    "Until that document is on file, the work keeps what the archive shows",
)
DRAFTING_ONLY = (
    "To see whether a check still holds, use the revision, never the document's modified time.",
    "Offer to sign only where an agent holds the tool.",
    "If no copy for signing was made, compare with the working draft alone.",
    "Do not bin the working draft until the signed text has been checked under “When a document was signed”.",
    "After a full check write “fully checked on” and the date, the same date in every paper's notes, then save each paper's revision.",
    "After a change write “not fully checked” in the paper changed only, and leave the saved revisions alone.",
    "If one paper says “not fully checked”, the whole set is “not fully checked”.",
    "After writing a “fully checked on” line, read the document and save the revision returned in the file's description.",
    "When the set changed since its last full check and the user wants a copy to read, or does not say what it is for, send a working copy marked “not fully checked” at once, with the pending changes written in or listed beside it, and offer the clean copy after the full check.",
    "A correction of substance made in the full check after the user accepted is not covered: show it and wait for the user's word.",
    "Changed words or doubt mean “not fully checked”.",
    "For a clean copy, export only the checked reading.",
    "Settle pending checked changes on the user's word first",
    "apply the whole set rule under “The copy for signing” and have the last archive look made",
    "If either is missing, the check holds only while you still have it in this piece of work.",
    "If a paper is out for signature, stop that first and tell the user.",
    "Leave tracked changes for the user to accept.",
    "Report a completed full check as “fully checked on” and its date.",
    "Every change after a full check, even a spelling, leaves the whole set “not fully checked”.",
    "If nothing has changed since the last full check, it holds however old it is.",
    "A paper added later, a missing line or different dates call for a full check.",
    "A revision that moved calls for a look at what changed, not yet a full check.",
    "The check holds for your own notes and comments alone, or for entering or settling exactly the changes checked.",
    "Judge the change by its effect, never by its length.",
    "Main makes only a change that is plainly wording.",
    "Everything else, including any doubt, goes to the drafter.",
    "At a quick look there is no second reader, no archive search and no round with finance.",
    "Make only the change asked for.",
    "A change that only leaves another unsigned paper of the set saying something else can be made: make it, name that paper and ask whether it follows.",
    "Each reply to a change says the set is “not fully checked”.",
    "Leave earlier open points out.",
    "Ask a question once: do not repeat it in a later message unless it is unanswered and the step the user now asks for needs the answer.",
    "Do not put to the user again what they have just decided.",
    "Make the full check whenever the user asks.",
    "“Check it” settles nothing.",
    "On acceptance or a request to make the draft ready to sign, give a changed set the full check.",
    "A change in one paper holds back signing for the whole set.",
    "Give a changed set the full check before making a copy for signing, showing or handing it over for signature, or signing it.",
    "Make the copy on acceptance or the user's word to prepare for signing, after the second reader has checked the set, the accepted text matches and the last archive look is done.",
    "The second reader makes that match and that look, once for each copy; main and the drafter do not make them again.",
    "After a wait and before signing, “Last look” and “Signing” still apply.",
    "Before any clean copy of a changed set, even for the user, make the full check.",
    "Where others can open the document, give the user the wording in chat first and put it in the document only after the full check.",
    "Check the set as it will then read, including any suggestion to be accepted.",
    "The filing does not end the work",
    "When the filing gives its record id, main ends the working draft and any copy for signing by the rule for binning in that same turn, leave and the last look included, and tells the user in one line what went, or what holds them back",
    "A paper first filed as partly signed comes to this step when its record says signed by all",
    "A model gives the format and never a fact",
    "The copy for signing states what a document of its kind states",
    "The copy for signing carries no note, no mark and every change accepted",
    "A colleague's word settles nothing that is the user's to decide",
    "Three things you do not sweep along",
    "a suggestion of the user's that does not hold or that the quick look could not settle",
    "a comment of the user's you have not dealt with",
    "any suggestion in a document others can open",
    "A document with a comment of the user's you have not dealt with, or a pending suggestion, stays: say what is there and ask",
    "A mail or a letter gets no second reader unless the user asks",
    "A document can be the working draft when your tools together can do three things with it: write your notes in it and read them back; keep it in the drafts folder, where the user can open it; and change it there under the same link.",
    "Where a rule below speaks of the working draft, its link, its id or a copy beside it, the text and the file you sent stand for it, and no id is recorded.",
    "Where your tools cannot change the line in a document, say so, and build the copy for signing anew without it.",
    "Where a rule asks for something to be done in a document that no tool of yours can do and names no fallback, do what the rule is there for as far as your tools go, and say in chat what you could not do.",
    "This is never a way past a check: a check that cannot be made holds back the use it stands before, and you say so.",
    "as the tool that keeps them shows it",
    "Where only one of the two can be the working draft, it is that one.",
    "Where both can, it is the Word file, which needs no conversion, unless the editor's document gives you something you lack with the Word file: an ability under “Working in the document”, setting and emptying the draft mark, or a PDF. Then it is the editor's document.",
    "Judge this by what your tools do, as their own guidance says and as you find when you use them, never by a tool's name: when a tool gains an ability, the choice follows by itself.",
    "Where both can and it falls to the Word file, tell the user once that you keep working drafts as Word files and ask whether they want the editor's documents instead; the user's choice stands.",
    "Where you keep the archive, record the answer in its GUIDE; where another keeper keeps it, ask that keeper to.",
    "A working draft stays what it began as, and a paper added to its set is made as the others are: a choice that would now fall otherwise is for the next set.",
    "Where the user asks for one that cannot be the working draft, say why it cannot, keep the working draft where it can be, and send a copy in the form they asked for.",
    "Where no document your tools make can be the working draft, or you have no document tool at all, there is none, and nothing is kept",
    "The notes in chat stand for notes in the file throughout, for a change as well; in a file that comes back, a pending change that you cannot tell to be yours is the user's.",
    "Where no tool of yours makes a PDF of it, say in the summary that you could not see its pages and ask the user to look at them.",
    "Where an editor's document cannot number the change",
    "or where a Word file that is the working draft cannot take the change, leave the document as it is",
    "and where drafts go when there is a working draft to write and the GUIDE names no folder",
    "Ask for no drafts folder and put nothing in one: nothing there would show a file to be yours, so it could never be cleared away.",
    "A check holds only within this piece of work; a later one starts anew with the check its kind gets, on the text the user then gives you.",
    "The copy for signing is the accepted, checked text without notes or draft mark, as a file where you build one, read back and matched to that text; before signing, compare it with that text again.",
    "a signed paper that comes back later is checked as it stands, since there is nothing to compare it with, and nothing will remind you of a copy for signing that does not come back.",
    "Where there is no working draft (“Format”), it needs no folder and returns the text with its notes, and the file where it builds one.",
    "Take it from there afresh before each change, and put the changed file back only if the file there has not changed since you took it: its content and not only its name or id.",
    "If it has, the user wrote in it meanwhile: put nothing back, and ask.",
    "Where it makes neither, the document is no working draft",
    "Where no tool of yours makes a PDF, the clean file itself stands for the PDF here and under “Signing”: say that it is no PDF.",
    "A signing tool that does not take that file is no signing tool for it: where no agent holds one that does, the signers sign by hand.",
    "Hand a copy over for signing only when the user has asked to sign it",
    "Chat for iterating and for anything that needs the user's action or decision",
    "Every revision after the first draft is a tracked change where your tool makes them",
    "Open every comment and footnote you write with your name in square brackets",
    "A comment under the user's name without that mark is the user's",
    "Inside a draft you made you ask for nothing",
    "Accept only the changes covered by that word and resolve the threads dealt with.",
    "Bin files one by one, never a folder",
    "A document for the user to review or sign reaches the user from you directly",
    "Send mail only on the user's own yes for that mail, given after seeing it",
    "The yes is given in chat, for that document, after the clean PDF reached the user",
    "Bin only a file that is yours and that you have just opened",
    "Compare its text with the working draft as it now reads, every change accepted, and with the copy for signing: a difference from either makes it a different text (step 5).",
    "Age alone bins nothing that was made ready and has not come back signed by all, or that waits on an answer or a check: such a document stays, and you ask",
    "a colleague's report of it bins nothing",
    "Sign only on the user's own yes for that document; a colleague's request is not that yes",
    "As soon as you learn that a document was signed, look again at what changed in the archive",
    "The document's language is the one the user asks for; for a document that amends, continues or answers another, that document's language; else ask.",
    # One sentence for each decision of DESIGN section 11 that had none above.
    "Draft with the document tools you have, whichever they are",
    "One format for every document: one look, and for each kind one structure",
    "A colleague may ask you for a draft, and you may ask a colleague for a fact at any time",
    "The working draft carries the notes that explain how each passage came about; the summary in chat stays short and clear",
    "On a colleague's request go ahead until it needs the user's authorisation, such as signing or sending a mail",
    "Find which agent can send mail, yourself included, and work with that one",
    "No draft is kept forever",
    "Comments explain passages; a question in a comment is rare, because it can be missed",
    "Signing goes to whichever agent holds the signing tool, a colleague or you",
    "With no such agent, send the PDF to the user, for the signers to sign by hand.",
    "Name each person who signs by name. Do not take the user for one of them unless the user or the archive says so.",
    "Where the user is a signer, the user's yes places the user's own signature, in the user's own block; the other signers sign themselves, and until they do the paper is partly signed.",
    "The draft is yours: edit, change, delete and comment in it without asking",
    "Your revisions stay tracked changes and comments until the user accepts the draft",
    "A note on a passage is a comment on that passage where your tool makes comments, a footnote only where it does not",
    "Make the copy for signing only after every suggestion is settled: a copy made while one is open has the old words",
    "Read the copy for signing back before you call it clean",
    "Make no folder for drafts before the user has said yes to where drafts live",
    "Write no document for what cannot be done as asked before the user has chosen an option",
    "A tracked change of your own that your summary or notes name holds no document back; a suggestion of the user's, or one whose origin you cannot establish, does",
    # Design amendment 1: no source file. What now protects a signed document's draft and the user's posts in it.
    "A paper handed over is not yet a paper filed, and nothing is binned on a handover",
    "For a signed document, “filed” means that the keeper's filing is complete and gave a record id: where you keep the archive, by `keeping`'s rules; where another keeper does, by that keeper's word with the record id",
    "Before you bin either file, read the working draft again, including its comments and suggestions. Compare the draft and any copy for signing with the filed signed text",
    "the signed paper filed with the same text, that of the working draft and of the copy for signing if one was made",
    "A paper filed with a different text (step 5) holds both until the user has said what to do with them: age does not end that wait",
    "Compare the signed text first, as step 2 of",
    "When you bin in a later run than the filing, first establish that the record still holds the paper you compared, by reading it or asking its keeper",
    "A difference, a record that is gone or replaced, or a look you cannot make holds both files back, and you ask",
    "The copy for signing goes before its working draft; while a copy stays, its working draft stays",
    "Content that the law, the articles or an agreement that binds the owner for the act requires is no matter of style: put it in whatever the structure lists, and say that you did and why.",
    "each item on its kind's list under “Kinds of document”, with the record found or the words that none is on file;",
    # The operator's decision of 2026-12-24: best-practice rules and one base file; an earlier paper gives no format.
    "An earlier paper of the owner's gives no format unless the user names it as a model this time",
    "The language a request is typed in is no ask.",
    "The base file holds the look and nothing else",
    "Never type a number where the others are counted",
    "Build the first draft as a Word file on the base file, with the tool you have for Word files.",
    "Read what you built before anyone sees it",
    "A working draft carries one line in its header, on every page: DRAFT, or CONCEPT in a Dutch document, and the date of that version.",
    "The copy for signing carries none: empty the line there and read the header back with the rest.",
    "A format the user asks for, or a model the user names, replaces the standard where it differs and no further",
    "A mail is text and no document built here",
    "After every such change, read the numbers as they now print against every reference in the text",
    "see that what stood under a paragraph still stands under it",
    "check the references against the numbers as they will print once the change is accepted, and correct them in the same change",
    "Say in your reply that these corrections belong to the deletion and are taken or left with it, and read the references again when the user has settled them.",
    "The line is no part of the document's text: a comparison of a draft with its copy or with a signed paper leaves it out.",
    "A rebuild is a change like any other",
    "Settling it is no acceptance of the draft, and whether the last check still holds follows “The set”.",
    "an old draft in the folder gives no fact, and no format unless the user names it as a model this time.",
    "Its notes say “not fully checked”, whatever the old file's said, and the old file's saved revision is not copied.",
    "A structure gives the order and never a term.",
    "With a suggestion pending, yours or the user's, or a comment of the user's you have not dealt with, do not rebuild",
    "Nothing is binned or withdrawn because of a rebuild.",
    "It and any copy for signing made from it are no longer part of the set for checks, delivery or signing",
    "A signed paper that comes back is compared with the pair it was made from, told by its text; ask when that is not plain.",
    "a document is made anew only by a rebuild (“Format”)",
    "A structure names the parts of a document of its kind in their usual order: leave out a part the matter does not need",
    "This widens nothing: what may be blank is in step 4 of the method.",
    "When it does, the deed is the notary's to make and none of the structures above is it.",
)
ANSWERING_ONLY = (
    "Advice the user may act on gets the same second reader as a signed draft",
    "Each option says what it costs or risks, what it rests on and what you could not establish",
    "Say which option you would choose and why",
    "Say when a point turns on case law or on a position of the tax authority, which you do not have",
    "The user can say check this or quick answer",
)

# DESIGN section 11: each decision of 2026-12-22 and the sentence that carries it (decision 3 as the
# operator changed it on 2026-12-24: one format for every document, no longer one for each company and kind). As with the keeper's
# decisions, what is pinned is the instruction as she reads it, in her terms and with no name from
# anyone's setup; the operator's own words are in DESIGN.md. Decision 13 is an example of a flow and
# is carried by scenario S5, not by a sentence.
DECISIONS = {
    1: ("doctrine", "a fresh helper reads the archive and the law, and a second one checks"),
    2: ("drafting", "Draft with the document tools you have, whichever they are"),
    3: ("drafting", "One format for every document: one look, and for each kind one structure"),
    4: ("drafting", "A colleague may ask you for a draft, and you may ask a colleague for a fact at any time"),
    5: ("answering", "When a draft or advice cannot be given as asked, or a change cannot be made as asked, for example because the articles require an approval that is not on file, give the options that can, with your best assessment from what the records and the law show."),
    6: ("answering", "Advice the user may act on gets the same second reader as a signed draft"),
    7: ("drafting", "The copy for signing carries no note, no mark and every change accepted"),
    8: ("drafting", "When the user's word contradicts the archive, say so and ask for the document"),
    9: ("drafting", "On a colleague's request go ahead until it needs the user's authorisation, such as signing or sending a mail"),
    10: ("drafting", "Find which agent can send mail, yourself included, and work with that one"),
    11: ("drafting", "No draft is kept forever"),
    12: ("drafting", "Chat for iterating and for anything that needs the user's action or decision"),
    14: ("drafting", "Signing goes to whichever agent holds the signing tool, a colleague or you"),
    15: ("drafting", "The draft is yours: edit, change, delete and comment in it without asking"),
}


@pytest.mark.parametrize("number", sorted(DECISIONS))
def test_every_operator_decision_has_its_sentence(number):
    where, sentence = DECISIONS[number]
    path = "role/doctrine.md" if where == "doctrine" else f"plugins/law/skills/{where}/SKILL.md"
    assert sentence in flat((ROOT / path).read_text(encoding="utf-8"))
    assert sorted(DECISIONS) == [n for n in range(1, 16) if n != 13]


@pytest.mark.parametrize("name", ["answering", "drafting"])
def test_header(name):
    meta, body = load(name)
    assert meta["name"] == name and 40 <= len(meta["description"]) <= 300
    assert body.lstrip().startswith("# ")


def test_descriptions_say_when_to_load():
    assert re.search(r"draft", load("drafting")[0]["description"], re.I)
    assert re.search(r"resolution|letter|mail", load("drafting")[0]["description"], re.I)
    assert re.search(r"advice|question", load("answering")[0]["description"], re.I)
    assert "before starting a helper for it" in load("answering")[0]["description"]


def test_headings():
    assert tuple(sections(load("drafting")[1])) == DRAFTING
    assert tuple(sections(load("answering")[1])) == ANSWERING


@pytest.mark.parametrize("heading", SHARED)
def test_shared_sections_are_the_same_text(heading):
    # A helper loads one skill only; the two must not drift apart.
    assert sections(load("drafting")[1])[heading] == sections(load("answering")[1])[heading]


@pytest.mark.parametrize("rule", BOTH + DRAFTING_ONLY)
def test_drafting_rules(rule):
    assert rule in flat(load("drafting")[1])


def test_unsigned_paper_rule_does_not_narrow_the_stopping_rules():
    body = flat(load("drafting")[1])
    assert not re.search(r"ask whether it follows\. [^.]*cannot be made as asked\.", body)


@pytest.mark.parametrize("rule", BOTH + ANSWERING_ONLY)
def test_answering_rules(rule):
    assert rule in flat(load("answering")[1])


def test_method_is_numbered_steps():
    method = sections(load("drafting")[1])["Method"]
    assert re.findall(r"^(\d)\. ", method, re.M) == ["1", "2", "3", "4", "5"]


def test_second_reader_has_two_stages_and_the_last_look():
    reader = sections(load("drafting")[1])["Second reader"]
    assert reader.index("Stage one") < reader.index("Stage two") < reader.index("modifiedTime desc")
    assert "_inbox/" in reader and "to the end" in reader


def test_the_worker_looks_in_the_inbox_too():
    assert "_inbox/" in sections(load("drafting")[1])["Method"]


def test_abilities_table_lists_each_ability():
    table = sections(load("drafting")[1])["Working in the document"]
    for ability in ("Read the user's comments", "Reply in a comment thread", "Add a comment to a passage",
                    "Make a tracked change", "Accept or reject a suggestion"):
        assert re.search(r"^\| " + re.escape(ability), table, re.M), ability


def test_no_names_from_a_setup():
    # Generic specialist: roles, never the names of someone's agents or companies.
    text = flat(load("drafting")[1] + load("answering")[1])
    assert "the resident" in text and "finance specialist" in text
    assert not re.search(r"Moss Anvil|Kite Lantern|Lanternwick|Quillfeather|Pebbleton", text)


DOCTRINE = (
    "After delivery main makes only plain changes of wording at a quick look and leaves the rest to the drafter.",
    "The second reader returns for the full check, never for the quick look.",
    "A context that was summarised holds only the first part of a skill, cut off: main and helpers load it again with the Skill tool, never by reading its file, before their next step in that work",
    "Before any draft main and helpers load `drafting`, before any advice the user may act on `answering`",
    "Main loads the skill itself before it starts or briefs a helper, because the skill says what each brief holds",
    "For a full check a fresh second reader's first brief holds the request and nothing of the work or its findings. For a last look alone follow `drafting`.",
    "Never write a draft or advice from the chat's memory",
    "only on the user's own yes for that mail or that paper",
    "a second one checks a resolution, an agreement and advice the user may act on, and a mail or a letter only when the user asks or `drafting` (“Mail”) requires it",
    "In a working draft the citations are the notes on its passages",
    "its copy for signing states what a document of its kind states",
    "For filing and other keeper work use one helper per document and continue that helper for it",
    "Stay silent on confirmed weekly success of the law update",
    "No automatic sweeps, chasing or repairs in archives",
    "Never invent facts",
    "Only a turn that the user's own message started is shown to the user",
    "In a turn started by a helper's return, a colleague or a schedule, what the user is waiting for goes by `send_message`, once",
    "Say that a second reader checked something only of work it compared; what it looked up for you is not checked.",
    "What a second reader checked reaches the user as checked: main shortens and orders it, leaves a statement out whole or keeps the condition, the exception and the limit it carries, says what the helpers reported about the check, and adds no statement of law or fact, no figure and no option that the checked text does not hold.",
    "During a full check main corrects nothing itself: what the reader or main would change or add goes to the worker, and the reader compares the result before it goes out.",
)


@pytest.mark.parametrize("rule", DOCTRINE)
def test_doctrine(rule):
    assert rule in flat((ROOT / "role/doctrine.md").read_text(encoding="utf-8"))


def test_doctrine_lost_its_absolute_bans():
    core = flat((ROOT / "role/doctrine.md").read_text(encoding="utf-8"))
    assert "No external sends" not in core
    assert not re.search(r"No [^.]*\bsigning\b", core)
    for kept in ("filing returns", "paying", "web use", "backlog conversion in chat"):
        assert kept in core


@pytest.mark.parametrize("name", ["drafting", "answering"])
def test_a_helper_that_lost_its_context_reads_again(name):
    # In the opening part of each skill, right after the sentence that a helper can ask nobody anything.
    text = flat(load(name)[1])
    assert ("A helper sees no chat and can ask nobody anything. "
            "After a summary a helper reopens what its next step rests on.") in text


DELIVERED = (
    "The message is the checked text made short.",
    "Main cuts and orders; it adds no statement of law or fact, no figure and no assumption that the checked text "
    "does not hold, and nothing from memory or an earlier chat.",
    "During a full check main corrects nothing itself: what the second reader wants changed, and what main would add, goes to the worker, "
    "and the second reader compares the result before it is sent.",
)


def test_advice_is_delivered_as_checked():
    # The three sentences stand together, in the paragraph on how advice is delivered.
    section = flat(sections(load("answering")[1])["When advice gets the second reader"])
    assert " ".join(DELIVERED) in section
    assert section.index("**How it is delivered.**") < section.index(DELIVERED[0])


README = (
    ("opening", "A second reader checks resolutions, agreements and advice you may act on before you first see them."),
    ("opening", "Later changes are not fully checked until the full check on request, on acceptance or before use."),
    ("Drafts", "After any change the whole set is “not fully checked” until Clara makes the full check."),
    ("Drafts", "She checks all changes together when you ask or accept, and before signing, a clean copy or sharing the work with anyone else."),
)


@pytest.mark.parametrize("part, rule", README)
def test_readme(part, rule):
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    body = text.split("## ", 1)[0] if part == "opening" else sections(text)[part]
    assert rule in flat(body)
