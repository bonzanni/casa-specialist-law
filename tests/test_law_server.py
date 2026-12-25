from datetime import date
import hashlib
import json
import re
import sqlite3
import ssl
import subprocess
import sys
from types import SimpleNamespace
from urllib.error import URLError

import pytest

import law_server as srv
import store as store_mod
from helpers import BW2, FIX, MANIFEST, RULE, MANIFEST_LONG, VERSION_CURRENT, build_long_store, build_store, manifest_for
from test_read import outline_rows_of, serving
from test_store import word_only_in


@pytest.fixture
def not_installed(tmp_path):
    # The file replacement test undoes its own monkeypatch mid-test.
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLAUDE_PLUGIN_DATA", str(tmp_path))
        patch.setattr(srv, "_today", lambda: date(2026, 12, 16))
        store_mod.reset()
        yield tmp_path
        store_mod.reset()


def snapshot(**options):
    @pytest.fixture
    def fixture(not_installed):
        build_store(not_installed, **options)
        return not_installed
    return fixture


installed = snapshot()
installed_with_six_alike = snapshot(alike=[
    (f"BWBR000001{n}", f"Regeling voorbeeld {n}", "beleidsregel" if n == 6 else "ministeriele-regeling")
    for n in range(1, 7)
])
installed_with_formula = snapshot(formula=True)
installed_with_spent = snapshot(spent_on={"BWBR0003045": "2026-10-01"})
installed_with_nested = snapshot(nested=True)
installed_with_treaty_taking_effect = snapshot(treaty=True, treaty_takes_effect="2027-01-01")
installed_with_starts_later = snapshot(starts_later=True)
installed_with_lone_start = snapshot(lone_start=True)
installed_with_future_version = snapshot(extra_future_version="2027-01-01_0")


@pytest.fixture
def installed_with_long_regulation(not_installed):
    build_long_store(not_installed)
    return not_installed


def replace_store(directory, *, snapshot_date, marker):
    path = build_store(directory / "replacement", snapshot_date=snapshot_date)
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE regulation SET title=? WHERE bwb_id='BWBR0003045'", (marker,))
        conn.execute("INSERT INTO regulation_fts(regulation_fts) VALUES('rebuild')")
    conn.close()
    path.replace(directory / "law.sqlite")


def make_newer(directory):
    with sqlite3.connect(directory / "law.sqlite") as conn:
        conn.execute("UPDATE meta SET value='2' WHERE key='schema_version'")
    conn.close()


def call(name, **args):
    return srv._handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
def text(name, **args): return call(name, **args)["content"][0]["text"]

def test_tools_list_names_and_required():
    tools = {t["name"]: t for t in srv._handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
    assert set(tools) == {"search_law", "get_article", "get_regulation", "law_info", "update_law", "setup_law", "base_document"}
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


def test_installer_is_lazy_and_called(not_installed, monkeypatch):
    calls = []

    def setup(args, data_dir):
        calls.append((args, data_dir))
        build_store(data_dir)
        return "setup complete"

    def update(args, data_dir):
        calls.append((args, data_dir))
        return "update complete"

    monkeypatch.setitem(sys.modules, "install", SimpleNamespace(setup=setup, update=update))
    assert text("setup_law").startswith("setup complete\nlaw_store: snapshot 2026-12-14")
    assert text("update_law", install=True).startswith("update complete\n")
    assert text("update_law").startswith("update complete\n")
    assert calls == [({}, not_installed), ({"install": True}, not_installed), ({}, not_installed)]


def test_setup_can_repair_damaged_store(installed, monkeypatch):
    (installed / "law.sqlite").write_bytes(b"<html>")
    monkeypatch.setitem(sys.modules, "install", SimpleNamespace(setup=lambda args, data_dir: "setup complete"))
    assert "setup complete" in text("setup_law")


@pytest.mark.parametrize("name,args", [
    ("search_law", {"query": "x", "limit": n}) for n in (0, 9, True)
] + [
    ("search_law", {"query": "x", "upcoming": 1}),
    ("get_article", {"regulation": "BWBR0003045", "article": "1", "through": 2}),
    ("get_article", {"regulation": "BWBR0003045", "offset": -1}),
    ("get_regulation", {"regulation": "BWBR0003045", "after": []}),
    ("law_info", {"query": "x"}),
    ("update_law", {"install": 1}),
    ("setup_law", {"install": True}),
])
def test_bad_arguments_are_rejected_before_dispatch(name, args, not_installed, monkeypatch):
    monkeypatch.setattr(srv, "_execute", lambda *a: pytest.fail("dispatched tool"))
    monkeypatch.setattr(srv, "_install", lambda *a: pytest.fail("called installer"))
    assert call(name, **args)["isError"] is True


@pytest.mark.parametrize("name", ["search_law", "get_article", "get_regulation"])
def test_invalid_date_before_dispatch(name, not_installed, monkeypatch):
    monkeypatch.setattr(srv, "_execute", lambda *a: pytest.fail("dispatched tool"))
    args = {"query": "x"} if name == "search_law" else {"regulation": "BWBR0003045"}
    assert text(name, **args, date="20261216").splitlines()[0] == "date must be YYYY-MM-DD"


def test_search_note_on_errors(installed):
    (installed / "law.sqlite").write_bytes(b"<html>")
    for args in ({}, {"query": "x"}, {"query": "x", "date": "bad"}):
        assert text("search_law", **args).splitlines()[-2] == srv.SEARCH_NOTE


@pytest.mark.parametrize("name, args", [
    ("search_law", {"query": "rechtspersoonlijkheid"}),
    ("get_article", {"regulation": "BWBR0003045", "article": "1"}),
    ("get_regulation", {"regulation": "BWBR0003045"}),
    ("law_info", {}),
    ("update_law", {}),
    ("setup_law", {}),
])
def test_malformed_store_build_time(installed, serving, monkeypatch, name, args):
    import install

    def offline(repo):
        raise OSError("down")

    serving({})
    monkeypatch.setattr(install, "latest_release", offline)
    path = installed / "law.sqlite"
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE meta SET value=? WHERE key='built_at'", ("2026-12-14\n03:00:00Z",))
    conn.close()
    (installed / install.DIGEST_NAME).write_text(hashlib.sha256(path.read_bytes()).hexdigest())

    out = text(name, **args)
    if name == "get_article":
        assert "bezitten rechtspersoonlijkheid" not in out
    assert out.count("law_store:") == 1
    assert out.splitlines()[-1] == "law_store: damaged; ask for setup_law"


def test_invalid_snapshot_date_returns_damage_sentence(installed):
    with sqlite3.connect(installed / "law.sqlite") as conn:
        conn.execute("UPDATE meta SET value='invalid' WHERE key='snapshot_date'")
    conn.close()
    assert "damaged; ask for setup_law" in text("law_info")


@pytest.mark.parametrize("name,args", [
    ("nope", {}), ("get_article", {}), ("search_law", {"query": "x", "date": "bad"}),
])
def test_rejected_call_reports_snapshot(installed, name, args):
    assert text(name, **args).splitlines()[-1] == "law_store: snapshot 2026-12-14, built 2026-12-14T03:00:00Z"


def test_unusable_store_lines(installed, monkeypatch):
    make_newer(installed)
    assert text("law_info").endswith("\nlaw_store: written by a newer version of the specialist")
    (installed / "law.sqlite").write_bytes(b"<html>")
    assert text("get_article").endswith("\nlaw_store: damaged; ask for setup_law")

    def unreadable():
        raise srv.schema.StoreUnreadable("denied")

    monkeypatch.setattr(store_mod, "current", unreadable)
    assert text("law_info") == "the law store could not be read: denied\nlaw_store: could not be read"


@pytest.mark.parametrize("name", ["setup_law", "update_law"])
def test_installer_reports_damage_after_action(installed, monkeypatch, name):
    def action(args, data_dir):
        with sqlite3.connect(data_dir / "law.sqlite") as conn:
            conn.execute("UPDATE meta SET value='invalid' WHERE key='snapshot_date'")
        conn.close()
        return "kept the snapshot of invalid"

    monkeypatch.setitem(sys.modules, "install", SimpleNamespace(setup=action, update=action))
    assert text(name) == "kept the snapshot of invalid\nlaw_store: damaged; ask for setup_law"


def test_damage_during_search_changes_source_line(installed, monkeypatch):
    def broken(*args, **kwargs):
        raise srv.schema.StoreError("broken index")

    monkeypatch.setattr(store_mod.Store, "search", broken)
    assert text("search_law", query="x").endswith("\nlaw_store: damaged; ask for setup_law")


@pytest.mark.parametrize("blank", ["", " \t\n"])
@pytest.mark.parametrize("name,key", [
    ("search_law", "query"), ("search_law", "kind"), ("search_law", "authority"),
    ("get_article", "regulation"), ("get_article", "article"), ("get_article", "stam_id"),
    ("get_article", "through"), ("get_article", "same"), ("get_regulation", "regulation"),
    ("get_regulation", "part"), ("get_regulation", "after"), ("get_regulation", "same"),
])
def test_blank_content_rejected_before_dispatch(not_installed, monkeypatch, name, key, blank):
    monkeypatch.setattr(srv, "_execute", lambda *a: pytest.fail("dispatched tool"))
    args = {"query": "x"} if name == "search_law" else {"regulation": "BWBR0003045"}
    args[key] = blank
    result = call(name, **args)
    assert result["isError"] is True
    assert result["content"][0]["text"].splitlines()[0] == f"invalid arguments for '{name}'"


@pytest.mark.parametrize("query", ["***", "___"])
def test_wordless_query_is_a_plain_answer(installed, query):
    result = call("search_law", query=query)
    assert result["isError"] is False
    assert result["content"][0]["text"].splitlines() == [
        "the query holds no word to search for", srv.SEARCH_NOTE,
        "law_store: snapshot 2026-12-14, built 2026-12-14T03:00:00Z",
    ]


def test_deep_request_does_not_end_stdio_loop(not_installed):
    nested = "[" * 100_000 + "0" + "]" * 100_000   # deep enough that every supported Python refuses to decode it
    request = ('{"jsonrpc":"2.0","id":1,"method":"tools/call","params":'
               '{"name":"search_law","arguments":{"query":' + nested + '}}}')
    child = subprocess.run(
        [sys.executable, srv.__file__], capture_output=True, text=True,
        input=request + '\n{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n',
    )
    assert child.returncode == 0, child.stderr
    error, reply = map(json.loads, child.stdout.splitlines())
    assert error["id"] is None and error["error"]["code"] == -32700
    assert reply["id"] == 2 and len(reply["result"]["tools"]) == len(srv.TOOLS)


def test_first_installer_call_imports_install(not_installed):
    script = """
import sys
import law_server as srv

assert "install" not in sys.modules
srv._tool_call_result({"name": "law_info"})
assert "install" not in sys.modules

real_import = srv.importlib.import_module
def offline_import(name):
    module = real_import(name)
    if name == "install":
        module.setup = lambda args, data_dir: "setup complete"
    return module

srv.importlib.import_module = offline_import
message, error = srv._tool_call_result({"name": "setup_law"})
assert "install" in sys.modules
assert not error and message.startswith("setup complete")
"""
    child = subprocess.run([sys.executable, "-c", script], cwd="plugins/law/server",
                           capture_output=True, text=True)
    assert child.returncode == 0, child.stderr


@pytest.mark.parametrize("name,args", [
    ("search_law", {"query": "rechtspersoonlijkheid"}),
    ("get_article", {"regulation": "BWBR0003045", "article": "1"}),
    ("get_regulation", {"regulation": "BWBR0003045"}),
    ("law_info", {}),
    ("update_law", {}),
    ("setup_law", {}),
])
def test_unreadable_store_hides_path(not_installed, monkeypatch, name, args):
    import install

    folder = not_installed / "MarkerFolder"
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(folder))
    monkeypatch.setattr(install, "_urlopen", lambda *a: pytest.fail("unexpected request"))
    path = build_store(folder)
    (folder / install.DIGEST_NAME).write_text(hashlib.sha256(path.read_bytes()).hexdigest())

    def denied(path, mode):
        raise PermissionError(13, "Permission denied", path)

    monkeypatch.setattr(srv.schema, "open", denied, raising=False)
    monkeypatch.setattr(install, "open", denied, raising=False)
    result = json.dumps(call(name, **args))
    assert "Permission denied" in result and "MarkerFolder" not in result


@pytest.mark.parametrize("name", ["setup_law", "update_law"])
def test_unwritable_data_folder_hides_path(not_installed, monkeypatch, name):
    import install

    folder = not_installed / "MarkerFolder"
    folder.mkdir()
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(folder))
    monkeypatch.setattr(install, "_urlopen", lambda *a: pytest.fail("unexpected request"))

    def denied(path, mode):
        raise PermissionError(13, "Permission denied", path)

    monkeypatch.setattr(type(folder), "open", denied)
    result = json.dumps(call(name, **({"install": True} if name == "update_law" else {})))
    assert "Permission denied" in result and "MarkerFolder" not in result


@pytest.mark.parametrize("reason", ["Permission denied", None])
def test_tool_error_hides_path(not_installed, monkeypatch, reason):
    def denied(*args):
        raise PermissionError(13, reason, not_installed / "MarkerFolder")

    monkeypatch.setattr(srv, "_execute", denied)
    out = text("law_info")
    assert out.startswith(f"tool error: {reason or 'PermissionError'}\n")
    assert "MarkerFolder" not in out


def test_store_stat_hides_path(not_installed, monkeypatch):
    folder = not_installed / "MarkerFolder"
    monkeypatch.setenv("CLAUDE_PLUGIN_DATA", str(folder))
    original = type(folder).stat

    def stat(path, **kwargs):
        if path == folder / "law.sqlite":
            raise PermissionError(13, "Permission denied", path)
        return original(path, **kwargs)

    monkeypatch.setattr(type(folder), "stat", stat)
    out = text("law_info")
    assert "Permission denied" in out and "MarkerFolder" not in out


@pytest.mark.parametrize("name, args", [
    ("get_article", {"article": "1"}),
    ("get_regulation", {}),
])
@pytest.mark.parametrize("stage", ["manifest", "version"])
@pytest.mark.parametrize("kind", ["url", "ssl"])
def test_official_failure_hides_path(not_installed, serving, name, args, stage, kind):
    path = str(not_installed / "MARKER" / "x")
    if kind == "url":
        expected = "No such file or directory"
        error = URLError(FileNotFoundError(2, expected, path))
    else:
        expected = "SSLError"
        error = ssl.SSLError(path)
    if stage == "manifest":
        serving({MANIFEST: error})
    else:
        serving({MANIFEST: (FIX / "manifest_bw2.xml").read_bytes(), VERSION_CURRENT: error})

    result = call(name, regulation="BWBR0003045", **args)
    assert "MARKER" not in json.dumps(result)
    out = result["content"][0]["text"]
    if stage == "manifest":
        assert "NOT VERIFIED" in out and "the official source could not be reached" in out
    else:
        assert f"could not be read from the official source: {expected}" in out
