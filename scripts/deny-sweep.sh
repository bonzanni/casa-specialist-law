#!/usr/bin/env python3
import os
import pathlib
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


def leaks(data):
    result = subprocess.run(["gitleaks", "stdin", "--config", config, "--redact",
                             "--no-banner", "--log-level", "warn"], input=data)
    if result.returncode not in (0, 1):
        sys.exit(result.returncode)
    return result.returncode == 1


def short_id(oid):
    return git("rev-parse", "--short", oid).decode("ascii").strip()


def scan_message(oid, message):
    if config:
        if leaks(message):
            print(f"{short_id(oid)}:message")
            return True
        return False
    lines = matches(message)
    for number in lines:
        print(f"{short_id(oid)}:message:{number}")
    return bool(lines)


def tag_messages(revisions):
    seen = set()
    for oid in git("rev-parse", "--revs-only", *revisions).splitlines():
        if oid.startswith(b"^"):
            continue
        while oid not in seen and git("cat-file", "-t", oid).strip() == b"tag":
            seen.add(oid)
            header, _, message = git("cat-file", "tag", oid).partition(b"\n\n")
            yield oid, message
            oid = header.splitlines()[0].split()[1]


paths = {}
seen_blobs = set()


def scan(path, data=None, blob=None):
    if path not in paths:
        raw = os.fsencode(path)
        paths[path] = leaks(raw) if config else bool(matches(raw))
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
    label = "[redacted]" if private else path
    if config:
        if not leaks(data):
            return private
        if not private and deny.is_file() and matches(os.fsencode(path)):
            label = "[redacted]"
        print(f"{label}:{short_id(blob)}")
        return True
    lines = matches(data)
    if lines:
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
        for oid, message in tag_messages(sys.argv[2:]):
            hit |= scan_message(oid, message)
        for commit in git("rev-list", *sys.argv[2:]).splitlines():
            message = git("cat-file", "commit", commit).partition(b"\n\n")[2]
            hit |= scan_message(commit, message)
            for record in git("ls-tree", "-r", "-z", commit).split(b"\0"):
                if not record:
                    continue
                metadata, path = record.split(b"\t", 1)
                _, kind, oid = metadata.split()
                hit |= scan(os.fsdecode(path), blob=oid if kind == b"blob" else None)
    else:
        sys.exit("usage: deny-sweep.sh staged | tree [directory] | range revision [revision ...]")
    sys.exit(1 if hit else 0)
except (IndexError, OSError, subprocess.CalledProcessError):
    sys.exit("deny-sweep: could not scan requested content")
