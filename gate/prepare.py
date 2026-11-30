"""Put back the harness from the main branch and the locked files of a lock.

This runs in the checkout of a change, before its checks run. A change then
runs its tests with the main branch's test settings and with the locked tests
unchanged.

A change may need its own harness change, such as a new library in the dependency list.
With harness_from, a harness file that the change's commits change since the newest main
they hold keeps the change's version, so the checks run with that change. Such a change
is tier 4: it needs a passed review, and a person's approval before it merges. Tollgate's
own files (.tollgate/ and the pre-commit config, which holds the checks) always come from
main, and so does a harness file that differs only in the work tree.
"""

import argparse
import sys
from pathlib import Path, PurePosixPath

from gate import settings as st
from gate.gitio import changed_files, git, show_bytes
from gate.paths import matches

# Tollgate's own files: the settings, the checks, and the config that runs the checks.
# A change never brings its own version of them to its checks.
TOLLGATE_DIR = ".tollgate/"
CHECKS_CONFIG = ".pre-commit-config.yaml"


def _tree(repo, ref) -> list:
    return git(repo, "ls-tree", "-r", "--name-only", ref).splitlines()


def own_harness(repo, base: str, head: str, settings: dict) -> list:
    """The harness files that the commits of head change since the newest main they hold
    (a three-dot diff), less Tollgate's own files. In a task, that holds the harness
    changes of the earlier tickets that head builds on and that are not on main yet."""
    return sorted(
        p
        for p in changed_files(repo, base, head)
        if matches(p, settings["harness"])
        and not p.startswith(TOLLGATE_DIR)
        and PurePosixPath(p).name != CHECKS_CONFIG
    )


def restore(
    repo,
    base: str,
    freeze_commit: str | None = None,
    manifest=None,
    keep_harness: bool = False,
    harness_from: str | None = None,
) -> list:
    """Return the paths it rewrote or removed. harness_from names the commit whose own
    harness changes stay (see own_harness): each such file is put back as that commit has
    it, and every other harness file as main has it."""
    repo = Path(repo)
    settings = st.load_from_ref(str(repo), base)
    touched = []
    if not keep_harness:
        on_disk = [
            str(p.relative_to(repo))
            for p in repo.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(repo).parts
        ]
        paths = {p for p in on_disk + _tree(repo, base) if matches(p, settings["harness"])}
        own = set(own_harness(repo, base, harness_from, settings)) if harness_from else set()
        paths |= own
        for path in sorted(paths):
            data = show_bytes(repo, harness_from if path in own else base, path)
            target = repo / path
            if data is None:
                if target.exists():
                    target.unlink()
                    touched.append(path)
            elif not target.exists() or target.read_bytes() != data:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                touched.append(path)
    if manifest and freeze_commit:
        for path in manifest["files"]:
            if matches(path, settings["harness"]):
                continue  # the harness from the main branch wins
            data = show_bytes(repo, freeze_commit, path)
            target = repo / path
            if data is not None and (not target.exists() or target.read_bytes() != data):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                touched.append(path)
    return touched


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="tollgate prepare", description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", default="main")
    parser.add_argument(
        "--project", help="the project whose state folder holds the lock; the default is --repo"
    )
    parser.add_argument("--ticket", help="put back the locked files of this ticket's lock")
    parser.add_argument("--keep-harness", action="store_true")
    args = parser.parse_args(argv)
    freeze_commit = manifest = None
    if args.ticket:
        from gate import freeze

        lock = freeze.read_lock(args.project or args.repo, args.ticket)
        if lock:
            freeze_commit, manifest = lock["commit"], lock["manifest"]
    for path in restore(args.repo, args.base, freeze_commit, manifest, args.keep_harness):
        print(f"put back: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
