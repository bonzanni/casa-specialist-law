"""Offline discovery checks. Live behaviour is exercised in e2e/keeper.md."""
import re
from collections import namedtuple
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def skill():
    text = (ROOT / "plugins/law/skills/keeping/SKILL.md").read_text(encoding="utf-8")
    opening, header, body = text.split("---\n", 2)
    assert not opening
    return yaml.safe_load(header), body


@pytest.fixture
def meta(skill):
    return skill[0]


@pytest.fixture
def body(skill):
    return skill[1]


@pytest.fixture
def core():
    doctrine = (ROOT / "role/doctrine.md").read_text(encoding="utf-8")
    return doctrine.split("# Core doctrine\n", 1)[1].split("\n## ", 1)[0]


OPERATOR_DECISIONS = (
    ("role/doctrine.md", "name law, article and version date only when the user asks for the source"),
    ("role/doctrine.md", "Every draft you write cites them"),
    ("role/doctrine.md", "Require compatible archive v0.3.0 or later on every copy including the resident’s"),
    ("role/doctrine.md", "Except for those duplicates, taking an already filed original or other record out needs explicit user approval"),
    ("role/doctrine.md", "One instruction from the operator in chat suffices"),
    ("persona/pack/persona.md", "no record taken out without the operator's word, exact duplicates aside"),
    ("plugins/law/skills/keeping/SKILL.md", "give law, article and version date only when asked"),
    ("plugins/law/skills/keeping/SKILL.md", "Register the keeper the operator chose, with that agent's role and name"),
    ("plugins/law/skills/keeping/SKILL.md", "When `corrections` joins two records this covers the spare's card and matching text too"),
    # Live miss, 2026-12-21: a gap answer skipped the law although a held paper showed a BV's closed year.
    ("plugins/law/skills/keeping/SKILL.md", "the legal check below is part of every gap answer, not an extra to offer"),
    ("plugins/law/skills/keeping/SKILL.md", "A held paper showing a company and its year is grounds enough"),
    ("plugins/law/skills/keeping/SKILL.md",
     "Say a paper absent here may be held elsewhere, and name any legal "
     "deadline still running and, before it, any already past that nothing "
     "on file shows met."),
    ("plugins/law/skills/drafting/SKILL.md", "Check the archive first: never invent a fact and never overlook a record that bears on the matter"),
    ("plugins/law/skills/drafting/SKILL.md", "Inside a draft you made you ask for nothing"),
    ("plugins/law/skills/drafting/SKILL.md", "Chat for iterating and for anything that needs the user's action or decision"),
)


@pytest.mark.parametrize(("path", "rule"), OPERATOR_DECISIONS)
def test_operator_decisions(path, rule):
    # The operator's 2026-12-19 decisions, word for word, wherever Clara loads them.
    text = " ".join((ROOT / path).read_text(encoding="utf-8").split())
    assert rule in text


def test_keeper_discovery(meta, body, core):
    assert meta["name"] == "keeping" and "archive" in meta["description"].lower()
    assert all(s in core for s in ("keeping", "archive", "get_file_permissions"))
    assert all(s in body for s in ("specialist:law", "GUIDE.md", "archive",
                                    "register", "define-archive"))


def test_gap_tools(body):
    assert all(t in body for t in ("law_info", "search_law", "get_regulation",
                                    "get_article", "NOT VERIFIED", "OLDER THAN THREE WEEKS"))


def test_worker_brief(body):
    assert all(t in body for t in ("share_inbound_file", "handoff_path", "law-worker",
                                    "SendMessage", "send_message", "_inbox/", "Reading:"))


def test_worker_decisions(body):
    working = " ".join(body.split("## Working together")[1].split("## Open items")[0].split())
    for phrase in ("one worker per document", "send filing doubts to the main for doubts below",
                   "confirm keeper again before inbox intake", "same worker by id"):
        assert phrase in working.lower()


ADDITIONS = ("coverage", "reading", "unsigned", "anomalies", "preflight", "shared")
GENERAL = ("deeds", "scope", "draft", "changes", "fuller", "short", "credentials", "notes", "doubts")
Check = namedtuple("Check", "required example")
FLAGS = re.I | re.S


@pytest.fixture
def checks():
    return {
        "coverage": Check(("partial long scan", "first and last", "all pages with figures or signature blocks",
                           "unchecked pages in `Reading:`"), r"14 pages.*totals.*8.*block.*12"),
        "reading": Check(("whole document.*only after reading every page image",
                          "list exactly the pages read", "still requires"), "1, 4 and 9 only"),
        "unsigned": Check(("no one signed only after", "every page image", "including annexes"),
                          "blank.*signed annex.*7"),
        "anomalies": Check(("odd or incomplete", "once.*operator", "record id, page and observation",
                            "alone never change status"), "kl-ace123.*3.*treasurer"),
        "preflight": Check(("before naming files or writing metadata", "search available text",
                            "check relevant images for GUIDE sensitive categories or defaults",
                            "keep restricted values out of names, History and logs"), "appendix.*private address.*title"),
        "shared": Check(("completed negative.*dated result", "never predict", "absolute absence",
                         "incomplete.*limit"), "permit.*no match.*future"),
        "deeds": Check(("operative articles", "cite article and page", "recitals.*both citations",
                        "holder.*only if the deed"), "90.*1.*article 4.*80.*5"),
        "scope": Check(("match owner and subject to GUIDE scope and exclusions at source",
                        "page_image.*handoff_path.*parties, subject and signature",
                        "choose by content, never folder or label",
                        "only if unreadable at source.*Filing.*after permission and keeper checks",
                        "trash_file.*only that reading copy if unfiled",
                        "return misdirected papers to the sender.*ask the operator with a proposed destination.*never file elsewhere"), "affiliate.*lease.*return"),
        "draft": Check(("leave out without asking only credentials, drafts whose final is held here and exact duplicates here",
                        "partly signed paper is no draft", "evidenced location.*final card",
                        # No source file is filed with a signed paper that was drafted here (design amendment 1).
                        "signed paper that you or main drafted is filed like any other paper, with nothing beside it",
                        "meets in `_inbox/` a signed paper that answers to a draft of yours tells main before it files it",
                        "says was signed and has not handed over is recorded as `missing`, with where the original is"),
                       "April.*tender.*revisions"),
        "changes": Check(("follow `corrections` for moves, renames, card corrections and joins without asking",
                          "without asking, bin only a verified byte duplicate of an original staying here",
                          "History on each affected card and one log line",
                          "any other removal needs one sentence from the operator in chat",
                          "never from a file", "expiry.*propose only",
                          "carry out explicit changes without reconfirmation and report in one line",
                          "trash_file.*`trash` log naming every path.*no trash folder",
                          "several writes.*first.*History.*`under way:`.*each path and Drive id",
                          "log before `done:`.*last card write.*before binning the card",
                          "finish open changes before other edits", "never rely on an open card"),
                         "take th-.*out.*30 days"),
        "fuller": Check((r"before the first swap.*keeper and every reader.*0\.3\.0 or later",
                         "follow `corrections`.*compare parties, terms and signature images",
                         "changed terms.*`replaces`", "same agreement.*all old signatures plus more.*swap under the same id",
                         r"sole locked `original`.*`\{base\}\.pdf`.*`\{base\}\.text\.md`",
                         r"keep the earlier copy as `partly-signed`.*\{base\}\.partly-signed\.pdf",
                         r"\{base\}\.partly-signed\.text\.md.*partly-signed-2",
                         "verify both PDFs against their inputs", "cite new signatures by image and page",
                         "different partial set with a new signature.*stage",
                         "same signatures.*neither swap nor stage.*ask under Doubts and propose leaving it out",
                         "ask about subsets and unclear cases",
                         r"read legacy `\.signed-copy` and `_signed-copy`.*never assign `signed-copy`",
                         "tidy-up.*one batch for operator approval.*leave ambiguous copies alone"),
                        "licence.*counter.*page"),
        "short": Check(("only in GUIDE-designated sections", "full header", "one or two sentences",
                        "kind, issuer and period", "received without.*books"), "June.*closing balance.*page"),
        "credentials": Check(("never open or card", "keys, authentication certificates, password lists or recovery codes",
                              "privately.*listing alone", "never quote secrets"), r"vault-backup\.key.*unopened"),
        "notes": Check(("each timeline or other note.*record and page",
                        "gap only when a held paper refers to the absent one", "legal expectations separate"),
                       "kl-bac456.*6.*missing test schedule"),
        "doubts": Check(("unresolved readings.*choice and basis.*`Reading:`", "never ask to confirm a reading",
                         "leave doubtful items at source.*operator drops in `_inbox/` stay there",
                         "never bring .* to wait.*no holding folder or reminder",
                         "one paper.*main asks privately in the same reply", "ask only about material uncertainty",
                         "bulk.*file what fits first.*one closing message.*filings, exclusions and failures",
                         "name each unfiled item and why", "one yes settles all", "group questions by kind with a proposal per group",
                         "lasting answers only for.*Does not hold",
                         'retention: "review".*only.*belongs here.*term is open',
                         "propose a term at filing.*list open terms with proposals at tidy-up"),
                        "date line.*because.*unclear"),
    }


def parse_rules(body):
    assert body.count("## Keeper supplement\n") == 1
    supplement, batch = body.split("## Keeper supplement\n")[1].split("## Batch self-check\n")
    intro, *parts = re.split(r"^### ", supplement, flags=re.M)
    assert not intro.strip() and not re.search(r"^#", batch, re.M)
    sections = {}
    for part in parts:
        heading, content = part.split("\n", 1)
        assert re.fullmatch(r"[A-Z][a-z]+", heading)
        key = heading.lower()
        assert key not in sections
        rule, example = content.strip().split("\n\nExample: ")
        assert not re.search(r"^#|\n\s*\n", rule + example, re.M)
        sections[key] = (" ".join(rule.split()), " ".join(example.split()))
    return sections, batch


@pytest.fixture
def sections(body):
    return parse_rules(body)[0]


@pytest.fixture
def batch(body):
    return parse_rules(body)[1]


@pytest.mark.parametrize("key", ADDITIONS + GENERAL)
def test_keeper_rule(key, sections, checks):
    rule, example = sections[key]
    assert rule.strip() and example.strip()
    for pattern in checks[key].required:
        assert re.search(pattern, rule, re.I | re.S), (key, pattern)
    assert re.search(checks[key].example, example, re.I | re.S)


def test_rule_inventory(sections, checks):
    assert set(sections) == set(checks) == set(ADDITIONS + GENERAL)
    assert len({example for _, example in sections.values()}) == len(checks)


def test_rule_deletions(body, sections, checks):
    for key, (rule, example) in sections.items():
        changes = [("", example), (rule, "")]
        for pattern in checks[key].required:
            match = re.search(pattern, rule, FLAGS)
            assert match
            changes.append((rule[:match.start()] + rule[match.end():], example))
        for changed in changes:
            with pytest.raises(AssertionError):
                test_keeper_rule(key, {key: changed}, checks)
        with pytest.raises(AssertionError):
            test_rule_inventory({k: v for k, v in sections.items() if k != key}, checks)
    for extra in ("stray paragraph", "### Coverage\n\nRepeated.\n\nExample: Again."):
        with pytest.raises((AssertionError, ValueError)):
            parse_rules(body.replace("## Batch self-check", extra + "\n\n## Batch self-check"))


def test_unclassified_text(body):
    for text in ("unassigned paragraph", "## Surprise", "### Coverage"):
        with pytest.raises((AssertionError, ValueError)):
            parse_rules(body.replace("### Reading", text + "\n\n### Reading"))


def test_batch_check(batch):
    for term in ("page", "article", "figure", "party", "restricted", "10%",
                 "at least 10", "sections", "long", "more than 20%", "all"):
        assert term in batch.lower()
    assert "min(n, max(10, ceil(n/10)))" in batch
    assert "three of ten" in batch and "decimal points" in batch


@pytest.fixture
def forbidden():
    return {
        "register": (r"call .?change_keeper.?(?: again)? with identical arguments",
                     r"repeat the same keeper (?:call|request)", r"repeat(?:s)? the identical arguments", r"make exactly the same call again"),
        "finding aid": (r"card is (?:only )?a finding aid", r"reopen the source before relying"),
        "scan": (r"(?:read )?(?:each|every) figure twice", r"check each number two times"),
        "signature": (r"signatures come from the page image", r"only images prove signing"),
        "outside source": (r"what comes from outside the document is marked", r"label every external fact"),
        "restriction": (r"restricted (?:needs|requires) one short sentence", r"give the restriction reason by category"),
        "shared search": (r"fullText contains .?\{sha256\}", r"search both roots by full hash"),
        "edit": (r"one exact piece at a time", r"edit one fragment per call"),
        "reread": (r"read the card once more against the page images", r"compare the saved card to page images"),
        "parties and date": (r"parties come from the parties clause", r"use the signing line for the date"),
        "filing": (r"file and lock the original", r"move the pdf then lock it"),
        "recipient": (r"where you cannot tell, it is someone else", r"unknown audience counts as someone else"),
    }


def test_no_plugin_rules(body, forbidden):
    assert set(forbidden) == {"register", "finding aid", "scan", "signature",
        "outside source", "restriction", "shared search", "edit", "reread",
        "parties and date", "filing", "recipient"}
    body = " ".join(body.replace("`", "").replace("**", "").split())
    for topic, patterns in forbidden.items():
        assert patterns and not any(re.search(p, body, re.I | re.S) for p in patterns), topic


def test_plugin_mutations(body, forbidden):
    instructions = {
        "register": ("make exactly the same call again", "call change_keeper again with identical arguments"),
        "finding aid": ("A card is a finding aid", "Reopen the source before relying on a detail"),
        "scan": ("every figure twice", "read each figure twice", "Check each number two times"),
        "signature": ("Signatures come from the page image", "Only images prove signing"),
        "outside source": ("What comes from outside the document is marked", "Label every external fact"),
        "restriction": ("`restricted` needs one short sentence", "Give the restriction reason by category"),
        "shared search": ("fullText contains '{sha256}'", "Search both roots by full hash"),
        "edit": ("one exact piece at a time", "Edit one fragment per call"),
        "reread": ("Read the card once more against the page images", "Compare the saved card to page images"),
        "parties and date": ("Parties come from the parties clause", "Use the signing line for the date"),
        "filing": ("File and lock the original", "Move the PDF then lock it"),
        "recipient": ("where you cannot tell, it is someone else", "Unknown audience counts as someone else"),
    }
    assert set(instructions) == set(forbidden)
    for topic, pair in instructions.items():
        for instruction in pair:
            for altered in (instruction + "\n" + body, body.replace("Example: ", "Example: " + instruction + ". ", 1)):
                with pytest.raises(AssertionError, match=topic):
                    test_no_plugin_rules(altered, forbidden)


@pytest.fixture
def readme():
    return (ROOT / "README.md").read_text(encoding="utf-8")


def test_setup_path(readme):
    for term in ("bonzanni/casa-specialist-law", "not a substitute for a real lawyer",
                 "amd64", "0.401.1", "0.3.0", "edit", "unassign", "to: law",
                 "setup_law", "law_info", "update_law", "register_archive", "change_keeper", "_inbox/"):
        assert term in readme

    assert "Casa 0.401.1 or later" in readme and "archive v0.3.0 or later" in readme

    assert re.search(r"every.*resident's.*before Clara's first swap", readme.split("## Set up Clara")[0], FLAGS)

    steps = (("Install the component", "Install the law specialist from"),
             ("Open Clara's chat", "Create"),
             ("Assign the plugins", "Give Clara Google Drive with the `edit` profile"),
             ("Connect colleagues", "set delegates for both sides"),
             ("Schedule updates", "to: law"),
             ("Check the law store", "setup_law"),
             ("Choose the keeper", "change_keeper"))
    bodies = re.split(r"^\d\. \*\*", readme.split("## Set up Clara", 1)[1], flags=re.M)[1:]
    assert len(bodies) >= len(steps)
    for (title, phrase), text in zip(steps, bodies):
        assert text.startswith(title) and phrase in text, title

    upgrade = " ".join(bodies[0].split())
    assert "Upgrading from v0.1.0" in upgrade
    assert "step 5's sentence again" in upgrade
    assert "v0.8.0 or later for tracked changes and comments" in upgrade and "assignment carries over" in upgrade
    assert "no drafts folder yet" in upgrade and "four things" in upgrade
    assert "name that in their `purpose` (step 4), or she will not find it" in upgrade

    normalized = " ".join(readme.split())
    assert "signed by some but not all is filed as partly signed" in normalized
    assert "she cannot pass it on, she gives it back to you and says so" in normalized
    assert "Its drafts stay until everyone has signed, unless you tell her to drop them" in normalized
    assert "has an approval of its own, it asks you for that too" in normalized
    assert "look at the PDF Clara sent you before you approve" in normalized
    assert "She does not start again by herself" in normalized

    for term in ("draft", "second reader", "drafts folder", "60 days", "your own yes"):
        assert term in readme
    assert re.search(r"a mail or a letter only when you ask", " ".join(readme.split()))
    assert not re.search(r"each draft (is )?checked|every draft (is )?checked", readme, re.I)
    assert "not a substitute for a real lawyer" in readme
    assert "She does not sign" not in readme and "does no automatic archive sweeps" not in readme
    assert re.search(r"Schedule updates.*tidy.*drafts", readme, FLAGS)
