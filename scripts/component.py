"""Pin or verify the staged law bundle offline using the operator's Casa checkout."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CASA = os.environ.get("CASA_ROOT")
if not CASA or not (Path(CASA) / "specialist_install.py").is_file():
    raise SystemExit("Set CASA_ROOT to the Casa Python source directory")
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(CASA).resolve()))

from canonical_bytes import canonical_text, checksum_bytes, checksum_json, reject_forbidden_markers
from jsonschema import ValidationError
from persona_pack import load_persona_pack
from plugin_store import content_checksum, strip_bytecode_derivatives
from prompt_compiler import compile_projection_set
from role_slot import materialize_role
from specialist_component import compute_component_checksum, load_specialist_component
import specialist_install

PATHS = ("role", "persona", "plugins", "manifest.json", "config-schema.json")
GENERATED = ("persona/manifest.json", "manifest.json")
COMPONENT = ("role/role.yaml", "role/doctrine.md", "config-schema.json")
PACK = ("avatar.jpg", "persona.md", "persona.yaml")
AVATAR = "avatar.jpg"
PLUGIN = "plugins/law"
SKILLS = ("keeping", "answering", "drafting")
PLUGIN_FILES = (
    *(f"skills/{name}/SKILL.md" for name in SKILLS),
    ".claude-plugin/plugin.json", ".mcp.json", "__init__.py",
    "base/base.docx", "server/casa_handoff.py", "server/VENDORED.md",
    "server/__init__.py", "server/install.py", "server/law_server.py",
    "server/read.py", "server/store.py", "server/lawcore/__init__.py",
    "server/lawcore/bwbxml.py", "server/lawcore/official.py",
    "server/lawcore/reasons.py", "server/lawcore/schema.py", "server/lawcore/versions.py",
)
AUTHORED = {*COMPONENT, *("persona/pack/" + name for name in PACK),
            *(PLUGIN + "/" + name for name in PLUGIN_FILES)}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def export_index(tree, *, writing=False):
    """Export exact blobs, without checkout filters, ignored data or local caches."""
    if (git("diff", "--name-only", "--", *PATHS)
            or git("ls-files", "--others", "--exclude-standard", "--", *PATHS)):
        raise ValueError("unstaged package changes, stage package paths first")
    remaining = AUTHORED.union(GENERATED)
    for row in git("ls-files", "--stage", "-z", "--", *PATHS).split(b"\0")[:-1]:
        fields, name = row.decode().split("\t", 1)
        mode, oid, stage = fields.split()
        if name not in remaining or stage != "0" or mode not in ("100644", "100755"):
            raise ValueError(f"unexpected package entry: {name}")
        remaining.remove(name)
        dest = tree / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(git("cat-file", "blob", oid))
        dest.chmod(int(mode, 8) & 0o777)
    if writing:
        remaining.difference_update(GENERATED)
    if remaining:
        raise ValueError(f"missing staged files: {sorted(remaining)}")


def persona_manifest(tree):
    rows = []
    for name in sorted(PACK):
        path = tree / "persona/pack" / name
        # Casa reads the avatar as raw bytes and every other pack file as canonical text.
        data = path.read_bytes() if name == AVATAR else canonical_text(path.read_text(encoding="utf-8")).encode()
        rows.append(dict(path=name, type="file", executable=False, checksum=checksum_bytes(data)))
    manifest = dict(api_version="casa.persona.manifest/v1", files=rows)
    manifest["checksum"] = checksum_json(manifest)
    return manifest


def component_manifest(tree, persona_pin):
    ref = "casa/clara@0.2.0"
    return dict(
        api_version="casa.specialist-component/v1", component_id="casa/law", version="0.2.0",
        default_persona=dict(ref=ref, checksum=persona_pin),
        dependencies=[
            dict(kind="persona", identifier=ref, digest=persona_pin),
            dict(kind="plugin/implementation", identifier="law",
                 digest="sha256:" + content_checksum(tree / PLUGIN),
                 source=dict(type="bundled", path=PLUGIN)),
        ],
        checksum=compute_component_checksum({p: (tree / p).read_bytes() for p in COMPONENT}),
    )


def write_pins(tree):
    def save(name, value):
        (tree / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    persona = persona_manifest(tree)
    save("persona/manifest.json", persona)
    strip_bytecode_derivatives(tree / PLUGIN)
    save("manifest.json", component_manifest(tree, persona["checksum"]))


def projections(component, persona):
    scoped = {"text": "one result message per handover", "voice": "Keep spoken answers short",
              "restricted_webhook": "Omit private records and identity"}
    shared = ('yours="keeper"', "immediately before the first write", "after any pause",
              "owner and archive scope", "explicit user approval", "get_file_permissions",
              "excludeContentSnippets=true", "ultimate audience", "checked page-marked text",
              "snapshot date", "build timestamp", "restart")
    models = []
    for options in ({}, {"primary_agent_model": "sonnet"}, {"primary_agent_model": "haiku"}):
        role = materialize_role(source=component.role, options=options)
        models.append(role.resolved_model.effective)
        compiled = compile_projection_set(role=role, persona=persona,
                                          platform_frame="Frame.", safety_kernel="Kernel.")
        surfaces = {key: value.system_prompt for key, value in compiled.items()}
        if set(surfaces) != {*scoped, "guest"}:
            raise ValueError("unexpected projection set")
        for surface, prompt in surfaces.items():
            for phrase in shared:
                if phrase not in prompt:
                    raise ValueError(f"{surface} lost safeguard: {phrase}")
            for target, phrase in scoped.items():
                if (phrase in prompt) != (target == surface):
                    raise ValueError(f"{surface} mis-scoped instruction: {phrase}")
    if models != ["opus", "sonnet", "haiku"]:
        raise ValueError(f"unexpected resolved models: {models}")
    return dict(accepted=True, models=models, surfaces=surfaces)


def validate(tree):
    """Run Casa's local admission gates on a disposable export, never an install."""
    try:
        for name in SKILLS:
            if not (tree / PLUGIN / f"skills/{name}/SKILL.md").is_file():
                return dict(accepted=False, category=f"missing_{name}", detail=f"skills/{name}/SKILL.md")
        persona = load_persona_pack(tree / "persona/pack", tree / "persona/manifest.json")
        component = load_specialist_component(tree, tree / "manifest.json")
        if component.slug != "law":
            raise ValueError("expected the law role")
        specialist_install._validate_untrusted_bytes(component)
        # Also cover inline YAML comments, invisible in the parsed role.
        reject_forbidden_markers((tree / "role/role.yaml").read_text(encoding="utf-8"))
        detail, _ = specialist_install._validate_sourced_plugin_tree(
            tree / PLUGIN, slug="law", identifier="law")
        if detail:
            return dict(accepted=False, category="plugin_validation", detail=detail)
        if f"{persona.persona_id}@{persona.version}" != component.default_persona_ref:
            raise ValueError("persona reference mismatch")
        expected = component_manifest(tree, persona.checksum)
        actual = json.loads((tree / "manifest.json").read_text(encoding="utf-8"))
        if len(component.dependencies) != 2:
            raise ValueError("expected persona and law dependencies")
        if component.default_persona_checksum != persona.checksum:
            raise ValueError("default persona pin mismatch")
        if component.dependencies[0].digest != persona.checksum:
            raise ValueError("persona dependency pin mismatch")
        if component.dependencies[1].digest != expected["dependencies"][1]["digest"]:
            raise ValueError("plugin pin mismatch")
        if actual != expected:
            raise ValueError("unexpected component manifest")
        return projections(component, persona)
    except specialist_install.SpecialistInstallError as exc:
        return dict(accepted=False, category=exc.kind, detail=str(exc))
    except (ValueError, ValidationError, OSError) as exc:
        categories = {
            "Core body must contain 300–500 characters": "core_length",
            "persona manifest does not match admitted files": "persona_pin",
            "specialist component checksum does not match its manifest": "component_pin",
            "default persona pin mismatch": "default_persona_pin",
            "persona dependency pin mismatch": "persona_dependency_pin",
            "plugin pin mismatch": "plugin_pin",
            "template, include, HTML, or delimiter detected": "marker",
            "specialist role declares casa-framework tools outside the consumer-safe ceiling": "grant",
        }
        category = next((v for k, v in categories.items() if str(exc).startswith(k)), "validation")
        return dict(accepted=False, category=category, detail=str(exc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        tree = Path(directory)
        try:
            export_index(tree, writing=args.write)
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc
        if args.write:
            write_pins(tree)
        result = validate(tree)
        if not result["accepted"]:
            raise SystemExit(f"{result['category']}: {result['detail']}")
        if args.write:
            for name in GENERATED:
                target = ROOT / name
                if target.is_symlink() or (target.exists() and target.stat().st_nlink != 1):
                    raise SystemExit(f"refusing linked manifest: {name}")
                target.write_bytes((tree / name).read_bytes())
    print("component verified")


if __name__ == "__main__":
    main()
