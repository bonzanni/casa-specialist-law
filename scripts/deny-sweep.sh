#!/usr/bin/env python3
import os
import pathlib
import re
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


def scan(path, data):
    if excluded(path) or b"\0" in data:
        return False
    result = subprocess.run(["grep", "-En", "-f", str(deny)], input=data,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode > 1:
        sys.exit("deny-sweep: could not evaluate denylist")
    for line in result.stdout.splitlines():
        number = line.split(b":", 1)[0].decode("ascii")
        print(f"{path}:{number}")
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
    elif mode == "range" and len(sys.argv) == 3:
        for commit in git("rev-list", sys.argv[2]).splitlines():
            commit = commit.decode("ascii")
            short = git("rev-parse", "--short", commit).decode("ascii").strip()
            paths = git("diff-tree", "--root", "-m", "--no-commit-id", "--name-only",
                        "--diff-filter=ACMRT", "--no-renames", "-r", "-z", commit)
            for raw in set(paths.split(b"\0")) - {b""}:
                path = os.fsdecode(raw)
                if excluded(path):
                    continue
                patch = git("show", "--format=", "--root", "-m", "--no-renames",
                            "--unified=0", commit, "--", path)
                added, numbers = [], []
                number = 0
                in_hunk = False
                for line in patch.splitlines(keepends=True):
                    match = re.match(rb"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
                    if match:
                        number = int(match.group(1))
                        in_hunk = True
                    elif line.startswith(b"diff --git "):
                        in_hunk = False
                    elif in_hunk and line.startswith(b"+"):
                        added.append(line)
                        numbers.append(number)
                        number += 1
                    elif in_hunk and line.startswith(b" "):
                        number += 1
                if added:
                    result = subprocess.run(["grep", "-En", "-f", str(deny)], input=b"".join(added),
                                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    if result.returncode > 1:
                        sys.exit("deny-sweep: could not evaluate denylist")
                    for line in result.stdout.splitlines():
                        index = int(line.split(b":", 1)[0]) - 1
                        print(f"{short}:{path}:{numbers[index]}")
                    hit |= result.returncode == 0
    else:
        sys.exit("usage: deny-sweep.sh staged | tree [directory] | range revision-range")
    sys.exit(1 if hit else 0)
except (IndexError, OSError, subprocess.CalledProcessError):
    sys.exit("deny-sweep: could not scan requested content")
