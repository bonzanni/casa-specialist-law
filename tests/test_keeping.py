"""Offline discovery checks. Live behaviour is exercised in e2e/keeper.md."""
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
