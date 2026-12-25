import hashlib
from pathlib import Path
import re

import pytest

import law_server as srv

SERVER = Path(srv.__file__).parent
BASE = SERVER.parent / "base/base.docx"


def test_vendored_handoff_matches_record():
    record = (SERVER / "VENDORED.md").read_text()
    digest = hashlib.sha256((SERVER / "casa_handoff.py").read_bytes()).hexdigest()
    assert f"| `casa_handoff.py` | `casa-plugin-gmail/server/casa_handoff.py` | `cbf628b` | `{digest}` |" in record


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("CASA_HANDOFF_DIR", str(tmp_path))
    monkeypatch.delenv("CLAUDE_PLUGIN_DATA", raising=False)
    monkeypatch.setattr(srv, "_store_state", lambda: pytest.fail("unexpected law store access"))
    return tmp_path


def call(**args):
    result = srv._handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                          "params": {"name": "base_document", "arguments": args}})["result"]
    text = result["content"][0]["text"]
    assert text.endswith("\nlaw_store: not used")
    return text, result["isError"]


def test_each_call_publishes_a_fresh_copy_without_a_store(root):
    paths = set()
    for _ in range(2):
        text, error = call()
        assert not error
        path, description, _ = text.splitlines()
        assert all(term in description for term in ("empty body", "clauses", "recitals", "base file"))
        published = Path(path)
        assert published.parent.parent == root / "law"
        assert re.fullmatch(r"\d{13}-[0-9a-f]{16}", published.parent.name)
        assert published.name == "base.docx"
        assert published.read_bytes() == BASE.read_bytes()
        paths.add(published)
    assert len(paths) == 2


def test_missing_folder_is_an_ordinary_refusal(root, monkeypatch):
    monkeypatch.setenv("CASA_HANDOFF_DIR", str(root / "missing"))
    text, error = call()
    assert not error
    assert text.startswith("Not done: ") and "does not exist" in text
    assert not list(root.iterdir())


def test_arguments_are_refused_before_publishing(root):
    text, error = call(filename="other.docx")
    assert error
    assert text.startswith("invalid arguments for 'base_document'")
    assert not list(root.iterdir())
