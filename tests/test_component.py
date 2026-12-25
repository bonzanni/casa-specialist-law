"""Package wiring and offline installation against the configured Casa checkout."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
casa_only = pytest.mark.skipif("CASA_ROOT" not in os.environ, reason="requires CASA_ROOT")


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


@pytest.fixture
def role():
    return yaml.safe_load(read("role/role.yaml"))


@pytest.fixture
def manifest():
    return json.loads(read("manifest.json"))


@pytest.fixture
def plugin():
    return json.loads(read("plugins/law/.claude-plugin/plugin.json"))


@pytest.fixture
def persona():
    return yaml.safe_load(read("persona/pack/persona.yaml"))


@pytest.fixture
def config():
    return json.loads(read("config-schema.json"))


@pytest.fixture
def casa_check():
    def check(**case):
        run = subprocess.run(
            [os.environ.get("CASA_PY", sys.executable), "-B", __file__],
            cwd=ROOT, input=json.dumps(case), text=True, capture_output=True,
        )
        assert run.returncode == 0, run.stderr
        return json.loads(run.stdout)
    return check


def probe(tree, *, core_size=None, alter=None, bad_marker=False,
          bad_grant=False, bad_pin=None, bad_comment=False, missing_skill=False, repin=False):
    from scripts import component
    from markdown_sections import sections

    path = tree / "persona/pack/persona.md"
    if core_size is not None:
        heading = "## Negative space"
        tail = "\n\n" + heading + path.read_text(encoding="utf-8").split(heading)[1].rstrip()
        path.write_text("# Core\n\n" + "a" * (core_size - len(tail)) + tail + "\n", encoding="utf-8")
    if alter:
        change = {".json": "\n", ".md": "\nChanged.\n", ".py": "\n# Changed.\n"}
        with (tree / alter).open("a", encoding="utf-8") as file:
            file.write(change[Path(alter).suffix])
    if bad_marker:
        with (tree / "role/doctrine.md").open("a", encoding="utf-8") as file:
            file.write("\n<aside>Injected</aside>\n")
    if bad_comment:
        role_path = tree / "role/role.yaml"
        source = role_path.read_text(encoding="utf-8")
        role_path.write_text(source.replace("enabled: true", "enabled: true  # {{unsafe}}"), encoding="utf-8")
    if bad_pin:
        manifest = tree / "manifest.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        stale = "sha256:" + "0" * 64
        if bad_pin == "default":
            data["default_persona"]["checksum"] = stale
        else:
            data["dependencies"][0]["digest"] = stale
        manifest.write_text(json.dumps(data), encoding="utf-8")
    if bad_grant:
        role_path = tree / "role/role.yaml"
        source = role_path.read_text(encoding="utf-8")
        role_path.write_text(source.replace("__ask_user", "__send_message"), encoding="utf-8")
    core, = (body.strip() for level, name, body in sections(path.read_text(encoding="utf-8"))
             if level == 1 and name == "Core")
    if missing_skill:
        (tree / "plugins/law/skills" / missing_skill / "SKILL.md").unlink()
    if repin:
        component.write_pins(tree)
    return dict(core=core, measured=len(core), **component.validate(tree))


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from scripts import component

    with tempfile.TemporaryDirectory() as directory:
        tree = Path(directory)
        component.export_index(tree)
        print(json.dumps(probe(tree, **json.load(sys.stdin))))


def test_exact_role(role, manifest, plugin):
    import law_server
    casa = {"ask_user", "search_memory", "browse_memory_day", "open_memory",
            "ack_event", "get_schedule", "send_media"}
    law = {"search_law", "get_article", "get_regulation", "law_info", "update_law", "setup_law", "base_document"}
    assert plugin["version"] == "1.3.0"
    assert set(law_server.TOOLS) == law
    grants = {"mcp__plugin_law_law__" + n for n in law}
    assert grants == set(plugin["casa"]["provides_tools"])
    assert set(role["tools"]["allowed"]) == grants | {"Read", "Skill"} | {
        "mcp__casa-framework__" + n for n in casa}
    assert set(role["tools"]["disallowed"]) == {"Bash", "Write", "Edit", "WebSearch", "WebFetch"}
    assert role["tools"]["skills"] == "all"
    assert (role["id"], role["slot"], role["kind"], role["enabled"]) == (
        "specialist:law", "law", "specialist", True)
    assert role["model"] == dict(source="ha_option", option="primary_agent_model",
                                 default="opus", allowed=["opus", "sonnet", "haiku"])
    assert role["session"]["strategy"] == "ephemeral"
    assert all(role[k] == [] for k in ("channels", "delegates", "executors", "triggers"))
    assert 1 <= len(role["own_chat"]["short_description"]) <= 120
    assert 1 <= len(role["own_chat"]["description"]) <= 512
    assert "not a substitute for a lawyer" in role["own_chat"]["description"]
    assert "draft" in role["own_chat"]["description"].lower()
    assert role["requires"]["plugins"] == ["law"]
    assert role["requires"]["tools"] == ["mcp__plugin_law_law__law_info"]
    assert manifest["component_id"] == "casa/law"
    assert [d["identifier"] for d in manifest["dependencies"]] == ["casa/clara@0.2.0", "law"]
    assert manifest["dependencies"][1]["source"] == dict(type="bundled", path="plugins/law")


def test_character_and_configuration(persona, config):
    assert config == {"required": [], "secret_names": []}
    assert persona["id"] == "casa/clara" and persona["identity"]["display_name"] == "Clara"
    assert persona["identity"]["pronouns"]["subject"] == "she"


def test_avatar_is_a_small_jpeg():
    # Casa refuses a pack avatar that is not a JPEG or is over 1 MiB.
    data = (ROOT / "persona/pack/avatar.jpg").read_bytes()
    assert data[:3] == b"\xff\xd8\xff" and data[-2:] == b"\xff\xd9"
    assert len(data) <= 1048576


@casa_only
def test_core_bounds(casa_check):
    core = casa_check()["core"]
    assert "## Negative space" in core
    assert 300 <= len(core) <= 500 and "I have not read that" in core
    for size in (299, 300, 500, 501):
        result = casa_check(core_size=size, repin=True)
        assert result["measured"] == size
        assert result["accepted"] == (300 <= size <= 500)
        if not result["accepted"]:
            assert result["category"] == "core_length"


@casa_only
def test_install_and_projections(casa_check):
    # Run in a separate interpreter, with real Casa imports, on a clean export.
    result = casa_check()
    assert result["accepted"], result
    assert result["models"] == ["opus", "sonnet", "haiku"]
    surfaces = result["surfaces"]
    assert set(surfaces) == {"text", "voice", "restricted_webhook", "guest"}
    for prompt in surfaces.values():
        assert "immediately before the first write" in prompt and "after any pause" in prompt
        assert "owner and archive scope" in prompt and "before uploading" in prompt
        assert "excludeContentSnippets=true" in prompt and "snippetVerbosity" in prompt
        assert all(t in prompt for t in ('orderBy="modifiedTime desc"', "nextPageToken", "pageToken", "in ancestors", "verified Drive file id"))
        assert all(t in prompt for t in ("snapshot date", "build timestamp", "restart"))
        assert "get_file_permissions" in prompt and "ultimate audience" in prompt
        assert 'yours="keeper"' in prompt and "checked page-marked text" in prompt
        assert "explicit user approval" in prompt and "already filed original" in prompt
        assert "`drafting`" in prompt and "`answering`" in prompt
        assert "chat's memory" in prompt and "user's own yes" in prompt


@casa_only
def test_tampering_is_rejected(casa_check):
    for path, category in (
        ("role/doctrine.md", "component_pin"),
        ("config-schema.json", "component_pin"),
        ("persona/pack/persona.md", "persona_pin"),
        ("plugins/law/server/law_server.py", "plugin_pin"),
    ):
        assert casa_check(alter=path)["category"] == category
    assert casa_check(bad_pin="default")["category"] == "default_persona_pin"
    assert casa_check(bad_pin="dependency")["category"] == "persona_dependency_pin"
    assert casa_check(bad_comment=True, repin=True)["category"] == "marker"
    assert casa_check(bad_marker=True, repin=True)["category"] == "marker"
    assert casa_check(bad_grant=True, repin=True)["category"] == "grant"


@casa_only
@pytest.mark.parametrize("name", ["keeping", "answering", "drafting"])
def test_missing_skill_is_rejected(casa_check, name):
    result = casa_check(missing_skill=name, repin=True)
    assert not result["accepted"] and result["category"] == f"missing_{name}"
