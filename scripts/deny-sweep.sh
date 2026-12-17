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


def excluded(path):
    return any(part in {".git", ".venv"} for part in pathlib.PurePath(path).parts)


def scan(path, data, blob=None):
    if excluded(path) or b"\0" in data:
        return False
    result = subprocess.run(["grep", "-En", "-f", str(deny)], input=data,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode > 1:
        sys.exit("deny-sweep: could not evaluate denylist")
    for line in result.stdout.split(b"\n"):
        if not line:
            continue
        number = line.split(b":", 1)[0].decode("ascii")
        print(f"{path}:{number}" + (f":{blob}" if blob else ""))
    return result.returncode == 0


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
                        hit |= scan(str(path), path.read_bytes())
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
        seen = set()
        for record in git("rev-list", "--objects", *sys.argv[2:]).split(b"\n"):
            object_id, separator, raw_path = record.partition(b" ")
            if not separator or object_id in seen:
                continue
            seen.add(object_id)
            if git("cat-file", "-t", os.fsdecode(object_id)).strip() != b"blob":
                continue
            path = os.fsdecode(raw_path)
            short = git("rev-parse", "--short", os.fsdecode(object_id)).decode("ascii").strip()
            hit |= scan(path, git("cat-file", "blob", os.fsdecode(object_id)), short)
    else:
        sys.exit("usage: deny-sweep.sh staged | tree [directory] | range revision [revision ...]")
    sys.exit(1 if hit else 0)
except (IndexError, OSError, subprocess.CalledProcessError):
    sys.exit("deny-sweep: could not scan requested content")
