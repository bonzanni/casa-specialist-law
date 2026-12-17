#!/usr/bin/env python3
import os
import pathlib
import subprocess
import sys

root = pathlib.Path.cwd()
deny = pathlib.Path(os.environ.get("CASA_LAW_DENYLIST", "~/.config/casa-law/denylist.txt")).expanduser()
if not deny.is_file():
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


def short_id(oid):
    return git("rev-parse", "--short", oid).decode("ascii").strip()


paths = {}
seen_blobs = set()


def scan(path, data=None, blob=None):
    if path not in paths:
        paths[path] = bool(matches(os.fsencode(path)))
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
    lines = matches(data)
    if lines:
        label = "[redacted]" if private else path
        suffix = f":{short_id(blob)}" if blob else ""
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
        for raw in git("diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z").split(b"\0"):
            if raw:
                path = os.fsdecode(raw)
                hit |= scan(path, git("show", ":" + path))
    elif mode == "range" and len(sys.argv) >= 3:
        for commit in git("rev-list", *sys.argv[2:]).splitlines():
            message = git("cat-file", "commit", commit).partition(b"\n\n")[2]
            for number in matches(message):
                print(f"{short_id(commit)}:message:{number}")
                hit = True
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
