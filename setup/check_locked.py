"""Refuse a commit that changes a locked file. Python 3, standard library only.

Tollgate copies this file into a project as .tollgate/checks/check_locked.py.
pre-commit runs it before each commit and each merge:

    python3 .tollgate/checks/check_locked.py

A locked file is one of these:

- a file in the manifest of any lock in the state folder: locks/*.json and plans/*.json;
- a file under .tollgate/: the settings, the plans, the tickets, the checks;
- .pre-commit-config.yaml, which runs these checks.

A ticket has merged when its lock commit is on main. Then a test file of its lock
that kept_tests.py can read test by test is no longer locked whole: a commit may add
tests to it, but may not change, remove, or rename a test that is on main. A test that
the ticket of the branch (tg/<ticket>) lists under `adapts:` may change. Every other file
of the lock stays locked whole.

A merge may change them when the commit it merges passed the gate, or is on
main. Every other commit may not. It reads the locks without checking their
signatures: a forged lock can only lock more files.

It needs check_merge.py and kept_tests.py in the same folder. It ends with 0 when the
commit may go on, and 1 with one line for each locked file or kept test it changes.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

PROTECTED_DIRS = (".tollgate/",)
PROTECTED_FILES = (".pre-commit-config.yaml",)


def _sibling(name):
    sys.dont_write_bytecode = True  # a cache file in .tollgate/checks/ would be a change
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cm = _sibling("check_merge")
kt = _sibling("kept_tests")
BRANCH_PREFIX = "tg/"


def show(root, ref: str, path: str):
    """The bytes of path at ref, or None. ref "" is the index: the staged file."""
    proc = subprocess.run(
        ["git", "show", f"{ref}:{path}"], cwd=root, capture_output=True, check=False
    )
    return proc.stdout if proc.returncode == 0 else None


def merged(root, record: dict) -> bool:
    """True when the ticket of a lock has merged: its lock commit is on main."""
    commit = record.get("commit")
    return (
        isinstance(commit, str)
        and bool(commit)
        and cm.git(root, "merge-base", "--is-ancestor", commit, f"refs/heads/{cm.MAIN}")[0] == 0
    )


def lock_files(project: str, root=".") -> tuple:
    """(the paths locked whole, the paths kept test by test). A path in a plan lock or an
    unmerged lock is locked whole. A path of a merged lock is kept test by test when
    kept_tests can read its tests on main."""
    folder = cm.state_dir(project)
    whole, kept = set(), set()
    for path in sorted(folder.glob("locks/*.json")) + sorted(folder.glob("plans/*.json")):
        try:
            record = json.loads(path.read_text())
            files = (record.get("manifest") or {}).get("files", {})
        except (OSError, ValueError, AttributeError):
            continue
        whole.update(record.get("files", {}))
        done = merged(root, record)
        for name in files:
            main = show(root, f"refs/heads/{cm.MAIN}", name) if done else None
            (kept if done and kt.reads_tests(name, main) else whole).add(name)
    return whole, kept - whole


def adapts(root) -> list:
    """The tests that the ticket of the branch lists under adapts:, from the staged ticket."""
    code, branch = cm.git(root, "symbolic-ref", "-q", "--short", "HEAD")
    ticket = branch[len(BRANCH_PREFIX) :] if code == 0 and branch.startswith(BRANCH_PREFIX) else ""
    if not ticket or "/" in ticket:
        return []
    data = show(root, "", f".tollgate/tickets/{ticket}/ticket.md")
    return kt.adapts_of(data.decode(errors="replace")) if data is not None else []


def staged(root) -> list:
    code, out = cm.git(root, "diff", "--cached", "--name-only", "--no-renames", "-z")
    return [p for p in out.split("\0") if p] if code == 0 else []


def merge_allowed(root) -> bool:
    """True when a merge is in progress and each commit it merges passed, or is on main."""
    heads = cm.merge_heads(root)
    return bool(heads) and all(
        cm.git(root, "merge-base", "--is-ancestor", head, f"refs/heads/{cm.MAIN}")[0] == 0
        or not cm.check_commit(root, head)
        for head in heads
    )


def check(root) -> list:
    locked, kept = lock_files(cm.project_root(root), root)
    found = []
    for name in staged(root):
        if name in locked:
            found.append(f"{name} is locked: its tests are frozen. Change the code, not the tests.")
        elif name in kept:
            found += kt.broken_tests(
                name,
                show(root, f"refs/heads/{cm.MAIN}", name),
                show(root, "HEAD", name),
                show(root, "", name),
                adapts(root),
            )
        elif name.startswith(PROTECTED_DIRS) or name in PROTECTED_FILES:
            found.append(f"{name} is Tollgate's file. Only a merge by /tollgate:merge changes it.")
    if found and merge_allowed(root):
        return []
    return found


def main() -> int:
    root = cm.git(".", "rev-parse", "--show-toplevel")[1] or "."
    found = check(root)
    for line in found:
        print(f"check_locked: {line}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
