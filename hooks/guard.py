#!/usr/bin/env python3
"""The PreToolUse hook: refuse a tool call that breaks Tollgate's rules.

Claude Code runs it before each tool call and sends the call as JSON on
standard input. Exit 0 lets the call run. Exit 2 refuses it, and Claude Code
shows the reason on standard error to the session.

    python3 hooks/guard.py [--role builder] [--copy <folder>] [--project <folder>]

With no role, it guards your own session in the project.

It refuses an edit (Edit, Write, MultiEdit, NotebookEdit) of:

- a file in the lock of any ticket, but see below for a ticket that merged,
- a file under `.tollgate/` (a planner, or your own session, may write plans,
  tickets, and roadmaps there; your own session may also write the request of a
  task under `.tollgate/requests/`),
- a file in the state folder, except in the role's own copy,
- a file in the key folder,
- any file at all, for a reviewer, the advisor, or the analyst,
- a file outside the role's own copy, for a role.

A ticket has merged when its lock commit is on main. Then a test file of its lock that
kept_tests can read test by test is no longer locked whole: the hook works out the file
after the edit, and refuses the edit only when it changes, removes, or renames a test
that is on main. A test that the ticket of the role's copy lists under `adapts:` may
change. New tests may go next to the old ones. Every other file of the lock stays
locked whole.

It refuses a Bash command that merges into main, uses `--no-verify`, or
changes `core.hooksPath`. A role never pushes. Your own session may push a
branch for review, but never main.

For a role, it also refuses a Read, Grep, or Glob of the key folder, or of the
state folder outside the role's own copy; a Bash command whose text names the
key folder, the state folder, or a `.git` folder; an edit under the copy's
`.git`; and a plain run of a Tollgate command that changes its state, such as
`python3 -m driver.step`.

The threat model: this hook stops a role's mistakes and shortcuts, not a role
that deliberately attacks your machine. A role and the code it writes run as you
and can reach your machine secret, for example from a command that hides a path.
Background mode with a container is the mode for that. A command can still hide a path, for
example by building it from parts, so this rule is one layer, not a wall.

A call from one of Tollgate's subagents carries its agent type, such as
"tollgate:builder". The hook applies that role's rules, as if the driver had
named the role. A call from any other subagent gets your own session's rules.
In session mode no driver names the copy, so the hook reads it from the waiting
steps, one file a step under run/steps/<run>/ in the state folder (or the older
run/step.json): the step of that same role whose copy holds the paths of the call,
and its working folder. For a command, those are its words that name a path in a
waiting step's copy, resolved after each `cd`; with none, its working folder. Several tasks may wait at once; a path in no step's copy is
refused as before. The hook keeps a role's plain edits, reads, and commands out of the
state folder. As defense in depth, the step file holds only a hash of the nonce
that `answer` needs, and saved answers carry a code made with the machine secret.

When your own session starts one of Tollgate's subagents (an Agent or Task call),
the hook notes when it started, for the waiting step that the call names, in
run/started/<key>.json in the state folder. A try's time counts from that mark, not
from when the step was asked. The call names a step when its prompt, or a file the
prompt names, holds the step's key in the line `Tollgate step: <key>` that next
prints, or the step's whole prompt, and its subagent type is the step's agent. A call
that names no step, or more than one, gets no mark. The first start of a step's ask
keeps its mark. A call from a subagent never marks. The hook never refuses such a call.

This hook is one layer. The gate and the records hold even when a role
gets past it, for example by writing a file from a Bash command.
"""

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gate import state, tickets
from gate.gitio import show_bytes
from setup import kept_tests

EDITS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
AGENTS = {"Agent", "Task"}  # the tool that starts a subagent, by its new and its old name
READS = {"Read", "Grep", "Glob"}
GLOB_CHARS = re.compile(r"[*?\[{]")
READ_ONLY = ("reviewer", "advisor", "analyst")  # the one list; policy and roles read it
# What a planner, and your own session, may write under .tollgate/.
DRAFTS = (".tollgate/plans/", ".tollgate/tickets/", ".tollgate/roadmaps/")
# What only your own session may also write: the request of a task (step 2 of /tollgate:task).
SESSION_DRAFTS = (".tollgate/requests/",)
MAIN = {"main", "master", "refs/heads/main", "refs/heads/master"}
MAIN_REF = "refs/heads/main"
# The roles a Tollgate subagent can be. The plugin names them "tollgate:<role>".
ROLES = ("analyst", "test_writer", "builder", "reviewer", "advisor", "planner")
SPLIT = re.compile(r"\|\||&&|[;&|\n()`]|\$\(")
# Short options of git commit that take a value, so "-m -n" is a message, not --no-verify.
TAKES_VALUE = {"-m", "-F", "-C", "-c", "-t", "--author", "--message", "--file", "--date"}


def _real(path: str, cwd: str) -> Path:
    return Path(os.path.realpath(os.path.join(cwd or ".", os.path.expanduser(path))))


def _under(path: Path, folder: Path) -> bool:
    return path == folder or path.is_relative_to(folder)


def merged(project: str, record: dict) -> bool:
    """True when the ticket of a lock has merged: its lock commit is on main. The lock
    commit reaches main only in the merge of the ticket's change, since a ticket that
    builds on it may merge only after it (check_merge.check_start)."""
    commit = record.get("commit")
    if not isinstance(commit, str) or not commit:
        return False
    done = subprocess.run(
        ["git", "-C", project, "merge-base", "--is-ancestor", commit, MAIN_REF],
        capture_output=True,
        check=False,
    )
    return done.returncode == 0


def _locks(project: str) -> tuple:
    """({path: ticket} of the files locked whole, {path: ticket} of the files kept test by
    test). A file of an unmerged lock is locked whole. A file of a merged lock is kept test
    by test when kept_tests can read its tests on main, and locked whole when it cannot."""
    whole, kept = {}, {}
    folder = state.state_dir(project) / "locks"
    for lock in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            record = json.loads(lock.read_text())
            paths = list(record["manifest"]["files"])
            ticket = record.get("ticket", lock.stem)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        done = merged(project, record)
        for path in paths:
            if done and kept_tests.reads_tests(path, show_bytes(project, MAIN_REF, path)):
                kept[path] = ticket
            else:
                whole[path] = ticket
    return whole, {p: t for p, t in kept.items() if p not in whole}


def locked_files(project: str) -> dict:
    """{path: ticket} for each file that the lock of a ticket locks whole."""
    return _locks(project)[0]


def kept_files(project: str) -> dict:
    """{path: ticket} for each test file of a merged ticket whose tests are kept one by
    one."""
    return _locks(project)[1]


def edited(tool: str, data: dict, before: bytes | None) -> bytes | None:
    """The file after an Edit, MultiEdit, or Write, or None when the hook cannot tell, such
    as for an old_string that the file does not hold: the tool refuses that edit too."""
    if tool == "Write":
        return str(data.get("content") or "").encode()
    if tool not in ("Edit", "MultiEdit"):
        return None
    text = before.decode(errors="replace") if before is not None else ""
    for edit in (data.get("edits") or []) if tool == "MultiEdit" else [data]:
        if not isinstance(edit, dict):
            return None
        old, new = str(edit.get("old_string") or ""), str(edit.get("new_string") or "")
        if not old or old not in text:
            return None
        text = text.replace(old, new) if edit.get("replace_all") else text.replace(old, new, 1)
    return text.encode()


def adapts_of(copy: Path | None) -> list:
    """The tests that the ticket of a role's copy lists under adapts:. A copy is named for
    its ticket. [] with no copy, or a ticket that cannot be read."""
    if copy is None:
        return []
    try:
        return tickets.parse((copy / f".tollgate/tickets/{copy.name}/ticket.md").read_text()).adapts
    except (OSError, ValueError):
        return []


def check_kept_tests(
    rel: str, target: Path, ticket: str, tool: str, data: dict, project: str, copy: Path | None
) -> str:
    """The reason to refuse an edit of a test file of a merged ticket, or "": the edit
    changes, removes, or renames a test that is on main and that the file still holds as
    it is there."""
    before = target.read_bytes() if target.is_file() else None
    after = edited(tool, data or {}, before)
    if after is None:
        return (
            f"{rel} holds the tests of ticket {ticket}, one by one, and the hook cannot "
            "tell what this edit changes"
        )
    found = kept_tests.broken_tests(
        rel, show_bytes(project, MAIN_REF, rel), before, after, adapts_of(copy)
    )
    return found[0] if found else ""


def check_edit(
    path: str,
    cwd: str,
    role: str,
    copy: str,
    project: str,
    tool: str = "",
    data: dict | None = None,
) -> str:
    """The reason to refuse an edit of path, or "" to let it run. tool and data are the
    call, for a test file whose tests are kept one by one."""
    if role in READ_ONLY:
        return f"the {role} reads only; it may not edit {path}"
    target = _real(path, cwd)
    if _under(target, Path(os.path.realpath(state.key_dir()))):
        return f"{target} is in the key folder"
    own = Path(os.path.realpath(copy)) if copy else None
    in_copy = own is not None and _under(target, own)
    root = Path(os.path.realpath(state.state_dir(project).parent))
    if _under(target, root) and not in_copy:
        return f"{target} is in the state folder, outside the role's own copy"
    if role and not in_copy:
        return f"{target} is outside the role's own copy"
    if role and _under(target, own / ".git"):
        return f"{target} is in the copy's .git folder; git there must run no role's code"
    base = own if in_copy else Path(os.path.realpath(project))
    if not _under(target, base):
        return ""
    rel = target.relative_to(base).as_posix()
    allowed = DRAFTS + SESSION_DRAFTS if role == "" else DRAFTS
    if (rel.startswith(".tollgate/") or rel == ".tollgate") and not (
        role in ("planner", "") and rel.startswith(allowed)
    ):
        return f"{rel} is under .tollgate/; only the driver writes there"
    whole, kept = _locks(project)
    ticket = whole.get(rel)
    if ticket and not writes_own_lock(role, own, ticket, rel):
        return f"{rel} is locked by ticket {ticket}; no role may change it"
    if rel in kept:
        return check_kept_tests(
            rel, target, kept[rel], tool, data, project, own if in_copy else None
        )
    return ""


def writes_own_lock(role: str, copy: Path | None, ticket: str, rel: str = "") -> bool:
    """True when the role may change a file that a ticket locked:
    - the test writer, in the copy of that ticket. It runs after the lock only for the
      one replacement lock, which exists to fix a locked test.
    - the planner, for the ticket file under .tollgate/tickets/. It changes a locked
      ticket only in an amend, in the task's copy, and the store locks the plan again.
    The store checks each new lock as it checked the first."""
    if role == "test_writer":
        return copy is not None and copy.name == ticket
    return role == "planner" and rel.startswith(".tollgate/tickets/")


def _places(project: str) -> list:
    """(name, folder) for the two places no role may read: the key folder and the state
    folders of every project."""
    return [
        ("key folder", Path(os.path.realpath(state.key_dir()))),
        ("state folder", Path(os.path.realpath(state.state_dir(project).parent))),
    ]


def check_read(path: str, cwd: str, copy: str, project: str) -> str:
    """For a role: the reason to refuse a read of path, a file or a folder, or ""."""
    target = _real(path or ".", cwd)
    own = Path(os.path.realpath(copy)) if copy else None
    if own is not None and _under(target, own):
        return ""
    for name, folder in _places(project):
        if _under(target, folder):
            return f"{target} is in the {name}, outside the role's own copy"
        if _under(folder, target):
            return f"{target} holds the {name}"
    return ""


def call_paths(tool: str, data: dict) -> list:
    """The paths a call names: the files it reads or edits. A command names none here."""
    if tool in READS:
        return read_target(tool, data)
    if tool in EDITS:
        return [data.get("file_path") or data.get("notebook_path") or ""]
    return []


def read_target(tool: str, data: dict) -> list:
    """The paths a Read, Grep, or Glob call touches."""
    if tool == "Read":
        return [data.get("file_path") or ""]
    paths = [data.get("path") or "."]
    pattern = str(data.get("pattern") or "")
    if tool == "Glob" and pattern.startswith(("/", "~")):
        # The part of an absolute pattern before its first wildcard is a folder it reads.
        fixed = GLOB_CHARS.split(pattern, 1)[0]
        paths.append(
            fixed if fixed.endswith("/") or fixed == pattern else os.path.dirname(fixed) or "/"
        )
    return paths


def _forms(*folders) -> list:
    """The ways a command may write one folder, given in any of its spellings, such as
    its real path and a path through a link (/tmp and /private/tmp on macOS): each
    spelling, and from home with ~ or $HOME."""
    forms = set()
    home = Path(os.path.realpath(Path.home()))
    for folder in {Path(f) for f in folders if f}:
        forms.add(str(folder))
        for base in {home, Path.home()}:
            if _under(folder, base) and folder != base:
                rel = folder.relative_to(base).as_posix()
                forms |= {f"~/{rel}", f"$HOME/{rel}", f"${{HOME}}/{rel}"}
    return sorted(forms, key=len, reverse=True)


def _spellings(folder: Path, project: str) -> list:
    """The spellings of a folder in the state folder: its real path, and the same path
    under the state folder as Tollgate names it, which may pass through a link."""
    real = Path(os.path.realpath(folder))
    named = state.state_dir(project).parent
    found = [folder, real]
    root = Path(os.path.realpath(named))
    if _under(real, root):
        found.append(named / real.relative_to(root))
    return found


REDIRECT = re.compile(r"^\d*[<>]+&?")


def command_paths(command: str, cwd: str):
    """(word, path) for each word of a command that may be a path, resolved from the
    folder it runs in. A `cd` moves the folder for the words after it."""
    here = cwd or "."
    for part in SPLIT.split(command):
        words = _words(part)
        for word in words:
            word = REDIRECT.sub("", word)
            word = word.split("=", 1)[1] if word.startswith("-") and "=" in word else word
            if not word or word.startswith("-") or "://" in word:
                continue
            yield word, _real(word, here)
        if len(words) >= 2 and words[0] == "cd":
            here = str(_real(words[1], here))


def check_paths(command: str, cwd: str, copy: str, project: str) -> str:
    """For a role: the reason to refuse a command with a path word that, resolved from
    the role's folder, lands in the key folder, or in the state folder outside the
    role's copy and the copies' folder; or "". A `cd` moves the folder for the words
    after it. A folder that holds the copy, as `cd ..` reaches, is not refused."""
    own = Path(os.path.realpath(copy)) if copy else None
    keys = Path(os.path.realpath(state.key_dir()))
    root = Path(os.path.realpath(state.state_dir(project).parent))
    copies = Path(os.path.realpath(state.state_dir(project))) / "builders"
    for word, target in command_paths(command, cwd):
        if _under(target, keys):
            return f"the command names {word}, in the key folder, which no role may reach"
        if (
            _under(target, root)
            and not (own and _under(target, own))
            and not (own and _under(own, target))
            and not _under(target, copies)
        ):
            return (
                f"the command names {word}, in the state folder outside the role's "
                "own copy, which no role may reach"
            )
    return ""


def check_names(command: str, copy: str, project: str) -> str:
    """For a role: the reason to refuse a command whose text names the key folder or the
    state folder, or "". The role's own copy may be named."""
    text = command
    if copy:
        for own in _forms(*_spellings(Path(copy), project)):
            text = text.replace(own, " ")
    named = {"key folder": state.key_dir(), "state folder": state.state_dir(project).parent}
    for name, folder in _places(project):
        for form in _forms(folder, named[name]):
            if form in text:
                return f"the command names the {name}, which no role may reach"
    return ""


# Tollgate's commands that change its state: they answer steps, record your answers,
# lock, sign, and merge. Only your own session runs them. The hook refuses them as a
# role would write them plainly; it is not a wall against a role that hides one.
STATEFUL = (
    "driver.step",
    "driver.task",
    "driver.brainstorm",
    "driver.driver",
    "driver.roadmap",
    "driver.retro",
    "driver.report",
    "setup.merge",
    "setup.inbox",
    "setup.init",
    "setup.home",
    "setup.sync_rules",
    "gate.store",
    "gate.gate",
)
_RUN_FILE = re.compile(r"(.*/)?(" + "|".join(m.replace(".", "/") for m in STATEFUL) + r")\.py")
GIT_FOLDER = re.compile(r"(\./)?\.git(/|$)")


def check_tollgate(command: str) -> str:
    """For a role: the reason to refuse a plain run of a Tollgate command that changes
    its state, such as `python3 -m driver.step answer`, or "". It reads the words of
    each part of the command, so a commit message that mentions one is not a run."""
    for part in SPLIT.split(command):
        words = _words(part)
        python = any(Path(w).name.startswith("python") for w in words)
        for n, word in enumerate(words):
            module = words[n + 1] if word == "-m" and n + 1 < len(words) else ""
            if (python and module in STATEFUL) or (python and _RUN_FILE.fullmatch(word)):
                return "the command runs a Tollgate command; only your own session runs it"
    return ""


def check_git_folder(command: str) -> str:
    """For a role: refuse a command with a path into a .git folder, to read or to write
    it, since a hook or a config line there would run code when the driver calls git.
    git's own commands, such as git log, read git's state."""
    for part in SPLIT.split(command):
        for word in _words(part):
            if GIT_FOLDER.match(REDIRECT.sub("", word)) or "/.git/" in word:
                return (
                    "the command reads or writes a .git folder; no role works there. "
                    "Use git's own commands, such as git log or git show, to read it"
                )
    return ""


def steps_of(project: str) -> list:
    """Every step that waits for your session: one file a step under run/steps/<run>/,
    so that several tasks can wait at once, and the older run/step.json."""
    run = state.state_dir(project) / "run"
    found = []
    for path in [*sorted(run.glob("steps/*/*.json")), run / "step.json"]:
        try:
            step = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(step, dict):
            found.append(step)
    return found


def step_of(project: str, role: str = "", paths=()) -> dict:
    """The waiting step of this role that the call works in, or {}: the one whose copy
    holds every path the call names. With one step of the role, that one. A call whose
    paths are in no step's copy gets {}, so it is refused as outside the role's copy."""
    mine = [s for s in steps_of(project) if not role or s.get("role") == role]
    targets = [Path(os.path.realpath(p)) for p in paths if p]
    for step in mine:
        copy = str(step.get("copy") or "")
        if copy and targets and all(_under(t, Path(os.path.realpath(copy))) for t in targets):
            return step
    return mine[0] if len(mine) == 1 else {}


# A word of a prompt that may name a file: it holds a slash.
PATH_WORD = re.compile(r"[^\s`'\"<>()\[\]]*/[^\s`'\"<>()\[\]]+")
MAX_PROMPT_FILES = 20
MAX_PROMPT_BYTES = 1 << 20


def _named_files(prompt: str, cwd: str) -> str:
    """The text of the files a prompt names, as when your session hands a subagent a
    line that points to the file of its prompt."""
    found = []
    for word in PATH_WORD.findall(prompt)[:MAX_PROMPT_FILES]:
        target = _real(word.rstrip(".,:;"), cwd)
        try:
            if target.is_file() and target.stat().st_size <= MAX_PROMPT_BYTES:
                found.append(target.read_text(errors="replace"))
        except OSError:
            continue
    return "\n".join(found)


def started_step(call: dict, project: str) -> dict:
    """The waiting step that an Agent call of your own session starts, or {}: the one
    step of the call's subagent type whose key, in next's last line, or whose whole
    prompt is in the call's prompt, or else in a file the prompt names."""
    data = call.get("tool_input") or {}
    agent = str(data.get("subagent_type") or "")
    prompt = str(data.get("prompt") or "")
    mine = [
        s
        for s in steps_of(project)
        if agent
        and s.get("agent") == agent
        and isinstance(s.get("key"), str)
        and state.STEP_KEY.match(s["key"])
    ]
    if not mine or not prompt:
        return {}
    found = _named_in(mine, prompt) or _named_in(mine, _named_files(prompt, call.get("cwd") or ""))
    return next(iter(found.values())) if len(found) == 1 else {}


def _named_in(steps: list, text: str) -> dict:
    """{key: step} for each step whose key line or whole prompt is in text."""
    return {
        s["key"]: s
        for s in steps
        if f"{state.STEP_LINE}{s['key']}" in text
        or (isinstance(s.get("prompt"), str) and s["prompt"] and s["prompt"] in text)
    }


def note_start(call: dict, project: str) -> None:
    """Mark when the subagent of the step this call names starts. The first start of the
    step's ask keeps its mark, so a second start, such as a retry, does not move it; a
    mark from before the step was asked again is replaced."""
    step = started_step(call, project)
    if not step:
        return
    try:
        asked = float(step.get("asked_at") or 0)
    except (TypeError, ValueError):
        asked = 0.0
    old = state.read_start(project, step["key"])
    if old is not None and old >= asked:
        return
    state.mark_start(project, step["key"], time.time())


def _words(part: str) -> list:
    try:
        return shlex.split(part)
    except ValueError:
        return part.split()


def _branch(cwd: str) -> str:
    done = subprocess.run(
        ["git", "-C", cwd or ".", "symbolic-ref", "-q", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stdout.strip()


def _remotes(cwd: str) -> set:
    try:
        out = subprocess.run(
            ["git", "-C", cwd, "remote"], capture_output=True, text=True, check=False, timeout=10
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return set(out.split())


def is_sync(rest: list, cwd: str) -> bool:
    """True when a merge only brings a remote's main up to date here: --ff-only, and
    every target is a remote's main, such as origin/main or @{u}. A fast-forward
    creates no commit, so it brings in only what the remote already has."""
    if "--ff-only" not in rest:
        return False
    targets = [w for w in rest if not w.startswith("-")]
    if not targets:
        return False
    remotes = _remotes(cwd)
    for target in targets:
        if target in ("@{u}", "@{upstream}") or re.fullmatch(
            r"(main|master)@\{(u|upstream)\}", target
        ):
            continue
        found = re.fullmatch(r"(?:refs/remotes/)?([^/\s]+)/(main|master)", target)
        if not found or found.group(1) not in remotes:
            return False
    return True


def role_of(call: dict, role: str = "") -> str:
    """The role the driver named, or else the role of the Tollgate subagent that
    made the call, or "" for your own session and for any other subagent."""
    if role:
        return role
    name = str(call.get("agent_type") or "").removeprefix("tollgate:")
    return name if name in ROLES else ""


def pushes_main(rest: list, cwd: str) -> bool:
    """rest follows "git push". True when it would update main on the remote."""
    if {"--all", "--mirror"} & set(rest):
        return True
    targets = [w for w in rest if not w.startswith("-")][1:]  # after the remote
    if not targets:
        return _branch(cwd) in MAIN  # git push, or git push <remote>: the current branch
    for target in targets:
        dest = target.lstrip("+").split(":")[-1]
        if (_branch(cwd) if dest == "HEAD" else dest) in MAIN:
            return True
    return False


def check_git(words: list, cwd: str, on_main: bool = False, role: str = "") -> str:
    """words start at a git command. on_main is true when an earlier part of the
    command checked out main. The reason to refuse it, or ""."""
    i, configs = 1, []
    while i < len(words) and words[i].startswith("-"):
        if words[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace"):
            if words[i] == "-c" and i + 1 < len(words):
                configs.append(words[i + 1])
            i += 2
        else:
            if words[i].startswith("-c") and len(words[i]) > 2:
                configs.append(words[i][2:])
            i += 1
    if any(c.lower().startswith("core.hookspath") for c in configs):
        return "the command changes core.hooksPath"
    sub, rest = (words[i], words[i + 1 :]) if i < len(words) else ("", [])
    lowered = [w.lower() for w in rest]
    if sub == "push" and role:
        return "no role pushes; the store merges a ready change"
    if sub == "push" and pushes_main(rest, cwd):
        return "the push would change main; main changes only through a reviewed pull request"
    if sub == "config" and any(w.startswith("core.hookspath") for w in lowered):
        return "the command changes core.hooksPath"
    into_main = MAIN & set(rest) or on_main or _branch(cwd) in MAIN
    if sub == "merge" and into_main and not is_sync(rest, cwd):
        return "only the store merges into main"
    if sub == "commit":
        for n, w in enumerate(rest):
            if w == "--":
                break
            prev = rest[n - 1] if n else ""
            if prev in TAKES_VALUE:
                continue
            if re.fullmatch(r"-[a-zA-Z]*n[a-zA-Z]*", w):
                return "git commit -n skips the checks before a commit"
    return ""


def check_bash(command: str, cwd: str, role: str = "") -> str:
    """The reason to refuse a Bash command, or ""."""
    if "--no-verify" in command:
        return "--no-verify skips the checks before a commit or a push"
    if re.search(r"core\.hookspath", command, re.IGNORECASE):
        return "the command changes core.hooksPath"
    on_main = False
    for part in SPLIT.split(command):
        words = _words(part)
        for n, word in enumerate(words):
            if Path(word).name == "git":
                reason = check_git(words[n:], cwd, on_main, role)
                if reason:
                    return reason
                if set(words[n + 1 : n + 2]) & {"checkout", "switch"}:
                    on_main = bool(MAIN & set(words[n + 2 :]))
                break
    return ""


def decide(call: dict, role: str = "", copy: str = "", project: str = "") -> str:
    """The reason to refuse the tool call, or "" to let it run."""
    tool = call.get("tool_name", "")
    data = call.get("tool_input") or {}
    named = role
    role = role_of(call, role)
    cwd = call.get("cwd") or os.getcwd()
    project = project or os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    if role and not named and not copy:
        # Session mode: the copy of the waiting step of this role that the call works in.
        # Several tasks may wait at once, each with its own copy.
        paths = [_real(p, cwd) for p in call_paths(tool, data)]
        if tool == "Bash":
            # The command's paths in the copy of a waiting step tell which step it works
            # in. Its other words, such as python3, a path in the project, or `cd ..`,
            # do not; the checks below still refuse them where they must.
            copies = [
                Path(os.path.realpath(s["copy"]))
                for s in steps_of(project)
                if isinstance(s.get("copy"), str) and s["copy"]
            ]
            paths = [
                t
                for _, t in command_paths(str(data.get("command") or ""), cwd)
                if any(_under(t, c) for c in copies)
            ]
        step = step_of(project, role, paths or [_real(".", cwd)])
        if step.get("role") == role:
            copy = str(step.get("copy") or "")
            if role == "builder" and step.get("policy") == "planner":
                role = "planner"
    if tool in AGENTS and not role and not call.get("agent_type"):
        # Your own session starts a subagent: time its step. A mark that cannot be
        # written leaves the try timed from when the step was asked; the call still runs.
        try:
            note_start(call, project)
        except (OSError, ValueError, TypeError):
            pass
        return ""
    if tool in READS and role:
        for path in read_target(tool, data):
            reason = check_read(str(path), cwd, copy, project)
            if reason:
                return reason
        return ""
    if tool in EDITS:
        path = data.get("file_path") or data.get("notebook_path") or ""
        if not path:
            return f"{tool} names no file"
        return check_edit(path, cwd, role, copy, project, tool, data)
    if tool == "Bash":
        if role in READ_ONLY:
            return f"the {role} reads only; it may not run commands"
        if role:
            command = data.get("command", "")
            reason = (
                check_tollgate(command)
                or check_git_folder(command)
                or check_names(command, copy, project)
                or check_paths(command, cwd, copy, project)
            )
            if reason:
                return reason
        return check_bash(data.get("command", ""), cwd, role)
    return ""


def main(argv=None, stdin=None) -> int:
    parser = argparse.ArgumentParser(
        prog="tollgate guard",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--role", default=os.environ.get("TOLLGATE_ROLE", ""))
    parser.add_argument("--copy", default=os.environ.get("TOLLGATE_COPY", ""))
    parser.add_argument("--project", default=os.environ.get("TOLLGATE_PROJECT", ""))
    args = parser.parse_args(argv)
    try:
        call = json.loads((stdin or sys.stdin).read())
        if not isinstance(call, dict):
            raise TypeError("not an object")
    except (ValueError, TypeError) as err:
        # A guard that cannot read the call refuses it.
        print(f"tollgate: the hook could not read the tool call: {err}", file=sys.stderr)
        return 2
    reason = decide(call, args.role, args.copy, args.project)
    if reason:
        print(f"tollgate: refused. {reason[:1].upper()}{reason[1:]}.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
