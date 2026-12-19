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


ADDITIONS = ("coverage", "reading", "unsigned", "anomalies", "preflight", "shared")
GENERAL = ("deeds", "scope", "draft", "fuller", "short", "credentials", "notes", "doubts")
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
        "preflight": Check(("search the text copy", "GUIDE.*sensitive categories", "categories or defaults",
                            "check relevant images", "before naming files or writing.*card",
                            "card or other metadata"), "appendix.*private address.*title"),
        "shared": Check(("completed negative.*dated result", "never predict", "absolute absence",
                         "incomplete.*limit"), "permit.*no match.*future"),
        "deeds": Check(("operative articles", "cite article and page", "recitals.*both citations",
                        "holder.*only if the deed"), "90.*1.*article 4.*80.*5"),
        "scope": Check(("before staging.*evidence.*GUIDE owner.*party or subject", "scope and exclusions",
                        "page_image.*handoff_path.*parties, subject and signature",
                        "if unresolved.*main.*ask the user.*before any upload",
                        "return.*sender.*archive if known.*never file elsewhere"), "affiliate.*lease.*return"),
        "draft": Check(("final is held", "leave drafts unfiled", "existence and evidenced location.*final card"),
                       "April.*tender.*revisions"),
        "fuller": Check(("same record.*signed-copy", "never replace the original", "or redirect its text copy",
                         "verify both files against their inputs", "image.*page.*status and History",
                         "successor.*ask if uncertain", r"\{base\}\.signed-copy\.pdf",
                         r"\{base\}_signed-copy\.pdf", "never rename either without user approval",
                         "distinct text copies.*block"), "licence.*counter.*page"),
        "short": Check(("only in GUIDE-designated sections", "full header", "one or two sentences",
                        "kind, issuer and period", "received without.*books"), "June.*closing balance.*page"),
        "credentials": Check(("never open or card", "keys, authentication certificates, password lists or recovery codes",
                              "privately.*listing alone"), r"vault-backup\.key.*unopened"),
        "notes": Check(("each timeline or other note.*record and page",
                        "gap only when a held paper refers to the absent one", "legal expectations separate"),
                       "kl-bac456.*6.*missing test schedule"),
        "doubts": Check(("unresolved readings", "choice and basis.*`Reading:`", "single operator message"),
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
    assert len({example for _, example in sections.values()}) == 14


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
