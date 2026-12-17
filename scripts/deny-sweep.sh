#!/usr/bin/env python3
import bisect
import json
import os
import pathlib
import shutil
import subprocess
import sys

root = pathlib.Path.cwd()
deny = pathlib.Path(os.environ.get("CASA_LAW_DENYLIST", "~/.config/casa-law/denylist.txt")).expanduser()
config = None
if sys.argv[1:2] == ["--gitleaks"]:
    config = sys.argv[2]
    del sys.argv[1:3]
if not config and not deny.is_file():
    sys.exit("deny-sweep: denylist file is missing")


def git(*args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def matches(data):
    result = subprocess.run(["grep", "-aEn", "-f", str(deny)], input=data,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode not in (0, 1):
        sys.exit("deny-sweep: could not evaluate denylist")
    return [line.partition(b":")[0].decode("ascii")
            for line in result.stdout.split(b"\n") if line]


def leak_lines(data):
    rules = config or str(pathlib.Path(__file__).resolve().parents[1] / ".gitleaks.toml")
    result = subprocess.run(["gitleaks", "stdin", "--config", rules, "--redact",
                             "--no-banner", "--log-level", "warn", "--exit-code", "3",
                             "--report-format", "json", "--report-path", "-"],
                            input=data, stdout=subprocess.PIPE)
    if result.returncode == 0:
        return []
    if result.returncode != 3:
        sys.exit(result.returncode)
    lines = [finding["StartLine"] for finding in json.loads(result.stdout)]
    if not lines:
        sys.exit("deny-sweep: missing leak locations")
    return lines


# Keep archive magic away from the start of stdin. A NUL line breaks
# whitespace between items so a key cannot consume the next item's value.
stream = bytearray(b"\n")
separator = b"\n\0\n"
ends = []
sources = []


def enqueue(data, kind, oid=None, path=None):
    stream.extend(data)
    stream.extend(separator)
    ends.append((ends[-1] if ends else 1) + data.count(b"\n") + separator.count(b"\n"))
    sources.append((kind, oid, path))


def report_leaks():
    findings = {sources[bisect.bisect_left(ends, line)] for line in leak_lines(stream)}
    for kind, oid, path in findings:
        if kind == "blob":
            raw = os.fsencode(path)
            private = (deny.is_file() and matches(raw)) or leak_lines(b"\n" + raw)
            label = "[redacted]" if private else path
            print(f"{label}:{short_id(oid)}")
        elif oid:
            print(f"{short_id(oid)}:{kind}")
        else:
            print(f"[redacted]:{kind}")
    return bool(findings)


def short_id(oid):
    return git("rev-parse", "--short", oid).decode("ascii").strip()


def scan_metadata(kind, data, oid=None):
    if config:
        enqueue(data, kind, oid)
        return False
    lines = matches(data)
    for number in lines:
        label = short_id(oid) if oid else "[redacted]"
        print(f"{label}:{kind}:{number}")
    return bool(lines)


def tag_objects(revisions):
    seen = set()
    for oid in git("rev-parse", "--revs-only", *revisions).splitlines():
        if oid.startswith(b"^"):
            continue
        while oid not in seen:
            seen.add(oid)
            kind = git("cat-file", "-t", oid).strip()
            if kind == b"commit":
                break
            if kind != b"tag":
                sys.exit("guard only reads commits")
            data = git("cat-file", "tag", oid)
            yield oid, data
            oid = data.split(b"\n", 1)[0].split()[1]


paths = {}
seen_blobs = set()


def scan(path, data=None, blob=None):
    if path not in paths:
        raw = os.fsencode(path)
        if config:
            enqueue(raw, "path", path=path)
        paths[path] = not config and bool(matches(raw))
        if paths[path]:
            print("[redacted]:path")
    private = paths[path]
    if blob is not None:
        if blob in seen_blobs:
            return private
        seen_blobs.add(blob)
        data = git("cat-file", "blob", blob)
    if data is None:  # A submodule has a path but no blob in this repository.
        return private
    if config:
        enqueue(data, "blob", blob, path)
        return False
    lines = matches(data)
    if lines:
        if not private:
            private = not shutil.which("gitleaks") or leak_lines(b"\n" + os.fsencode(path))
        label = "[redacted]" if private else path
        suffix = f":{short_id(blob)}" if blob and mode == "range" else ""
        for number in lines:
            print(f"{label}:{number}{suffix}")
    return private or bool(lines)


try:
    mode = sys.argv[1]
    if mode in ("staged", "range") or (mode == "tree" and len(sys.argv) == 2):
        root = pathlib.Path(os.fsdecode(git("rev-parse", "--show-toplevel")).strip())
    hit = False
    if mode == "tree" and len(sys.argv) in (2, 3):
        if len(sys.argv) == 3:
            directory = pathlib.Path(sys.argv[2])
            if not directory.is_dir():
                sys.exit("deny-sweep: tree requires a directory")
            for current, dirs, files in os.walk(directory):
                dirs[:] = [d for d in dirs if d not in {".git", ".venv"}]
                for name in files:
                    path = pathlib.Path(current) / name
                    if path.is_file() and not path.is_symlink():
                        hit |= scan(str(path.relative_to(directory)), path.read_bytes())
        else:
            for raw in git("ls-files", "-z").split(b"\0"):
                if raw:
                    path = os.fsdecode(raw)
                    file = root / path
                    if file.is_file() and not file.is_symlink():
                        hit |= scan(path, file.read_bytes())
    elif mode == "staged" and len(sys.argv) == 2:
        records = git("diff", "--cached", "--raw", "--no-abbrev", "--no-renames",
                      "--diff-filter=ACMRT", "-z").split(b"\0")
        for index in range(0, len(records) - 1, 2):
            _, mode_bits, _, oid, _ = records[index].split()
            path = os.fsdecode(records[index + 1])
            hit |= scan(path, blob=None if mode_bits == b"160000" else oid)
    elif mode == "range" and len(sys.argv) >= 3:
        tags = list(tag_objects(sys.argv[2:]))
        if "CASA_LAW_PUSH_REF" in os.environ:
            hit |= scan_metadata("ref", os.environb[b"CASA_LAW_PUSH_REF"])
        for oid, data in tags:
            hit |= scan_metadata("tag", data, oid)
        for commit in git("rev-list", *sys.argv[2:]).splitlines():
            hit |= scan_metadata("commit", git("cat-file", "commit", commit), commit)
            for record in git("ls-tree", "-r", "-z", commit).split(b"\0"):
                if not record:
                    continue
                metadata, path = record.split(b"\t", 1)
                _, kind, oid = metadata.split()
                hit |= scan(os.fsdecode(path), blob=oid if kind == b"blob" else None)
    else:
        sys.exit("usage: deny-sweep.sh staged | tree [directory] | range revision [revision ...]")
    if config and sources:
        hit |= report_leaks()
    sys.exit(1 if hit else 0)
except (IndexError, OSError, subprocess.CalledProcessError):
    sys.exit("deny-sweep: could not scan requested content")
