"""List every question that waits for you, and answer one. It reads the store.

    python3 -m setup.inbox [--home .]                         every project of a home
    python3 -m setup.inbox --project .                        one project
    python3 -m setup.inbox --project . answer <n> <decision> [hint]
    python3 -m setup.inbox --project . resume <ticket> [hint]
    python3 -m setup.inbox --project . done <ticket> <commit> [hint]

A question waits until you answer it. The answer's first line is the decision,
one of the question's options, then an optional hint for the role that reads it.

A parked ticket waits for no question. `resume` lets it go on: it adds a `resumed`
event, with the hint, to the ticket's log, and the ticket goes on from where it
stopped the next time its task runs. The hint goes to the next role, and the count of
tries or rejected tests that parked it starts again. A cost stop still holds.

`done` records that main holds a parked ticket's work by a hand merge, such as a
branch you built and merged yourself: it adds `done_by_main`, by a person, with the
commit and the hint, to the ticket's log. The commit must be on main. The next time
its task runs, the driver takes the ticket as merged, with no pass record, and the
tickets after it start from main. The report shows it as done by a hand merge.
"""

import argparse
import sys
from pathlib import Path

from driver import history
from driver.log import Log, LogBusy, read
from gate import state
from gate.gitio import GitError, commit_of, git
from gate.plan import ID
from gate.store import MAIN, Store, StoreError
from setup.home import HomeError, load


def projects(home: str | None, project: str | None) -> list:
    if project:
        return [str(Path(project).resolve())]
    return [str(Path(home, p["path"]).resolve()) for p in load(home)["projects"]]


def inbox(paths: list, store=Store) -> list:
    """[{project, n, title, options}] for each open question."""
    out = []
    for path in paths:
        try:
            questions = store(path).open_questions()
        except (StoreError, OSError) as err:
            out.append({"project": path, "n": None, "title": f"cannot read: {err}", "options": []})
            continue
        for n, q in sorted(questions.items()):
            out.append(
                {
                    "project": path,
                    "n": n,
                    "title": q.get("title", ""),
                    "options": q.get("options") or [],
                }
            )
    return out


def answer(path: str, n: int, decision: str, hint: str = "", store=Store) -> None:
    question = store(path).open_questions().get(n)
    if question is None:
        raise StoreError(f"question {n} is not open")
    options = question.get("options") or []
    if options and decision not in options:
        raise StoreError(f"{decision} is not an option. The options: {', '.join(options)}")
    store(path).answer(n, f"{decision} {hint}".strip())


def resume(path: str, ticket: str, hint: str = "") -> None:
    """Append `resumed`, with the hint, to the log of a parked ticket. It takes the
    log's lock, as the driver does, so it fails while a driver runs the ticket."""
    if not ID.match(ticket or ""):
        raise StoreError(f"not a valid ticket id: {ticket!r}")
    log_path = str(state.path(path, "logs", f"{ticket}.jsonl"))
    events = read(log_path)
    if not events:
        raise StoreError(f"ticket {ticket} has no log")
    first = history.replay(events[:1])
    try:
        with Log(log_path, ticket=first.ticket or ticket, task=first.task) as log:
            found = history.replay(read(log_path)).state
            if found != "parked":
                raise StoreError(f"ticket {ticket} is not parked: its state is {found}")
            log.add("resumed", by="person", hint=hint)
    except LogBusy:
        raise StoreError(f"a driver runs ticket {ticket} now; resume it when it stops") from None


def done(path: str, ticket: str, commit: str, hint: str = "") -> str:
    """Append `done_by_main`, by a person, with the commit and the hint, to the log of a
    parked ticket whose work main holds by a hand merge. It takes the log's lock, as the
    driver does, so it fails while a driver runs the ticket. It refuses a ticket that is
    not parked, and a commit that is not on main. Return the full commit."""
    if not ID.match(ticket or ""):
        raise StoreError(f"not a valid ticket id: {ticket!r}")
    log_path = str(state.path(path, "logs", f"{ticket}.jsonl"))
    events = read(log_path)
    if not events:
        raise StoreError(f"ticket {ticket} has no log")
    first = history.replay(events[:1])
    try:
        with Log(log_path, ticket=first.ticket or ticket, task=first.task) as log:
            found = history.replay(read(log_path)).state
            if found != "parked":
                raise StoreError(f"ticket {ticket} is not parked: its state is {found}")
            full = commit_of(path, commit) if commit and not commit.startswith("-") else None
            main = commit_of(path, f"refs/heads/{MAIN}")
            if not full:
                raise StoreError(f"{commit!r} names no commit in the project")
            if not main:
                raise StoreError(f"the project has no branch {MAIN}")
            try:
                git(path, "merge-base", "--is-ancestor", full, main)
            except GitError:
                raise StoreError(
                    f"commit {full[:12]} is not on {MAIN}; merge the ticket's work on {MAIN} first"
                ) from None
            log.add("done_by_main", by="person", commit=full, main=main, hint=hint)
            return full
    except LogBusy:
        raise StoreError(f"a driver runs ticket {ticket} now; record it when it stops") from None


def main(argv=None, store=Store) -> int:
    parser = argparse.ArgumentParser(
        prog="inbox", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--home", default=".")
    parser.add_argument("--project")
    sub = parser.add_subparsers(dest="command")
    p = sub.add_parser("answer")
    p.add_argument("n", type=int)
    p.add_argument("decision")
    p.add_argument("hint", nargs="*")
    p = sub.add_parser("resume")
    p.add_argument("ticket")
    p.add_argument("hint", nargs="*")
    p = sub.add_parser("done")
    p.add_argument("ticket")
    p.add_argument("commit")
    p.add_argument("hint", nargs="*")
    args = parser.parse_args(argv)
    try:
        if args.command == "done":
            full = done(
                projects(args.home, args.project or ".")[0],
                args.ticket,
                args.commit,
                " ".join(args.hint),
            )
            print(f"ticket {args.ticket} is done by a hand merge, in {full[:12]}")
            return 0
        if args.command == "resume":
            resume(projects(args.home, args.project or ".")[0], args.ticket, " ".join(args.hint))
            print(f"resumed ticket {args.ticket}")
            return 0
        if args.command == "answer":
            answer(
                projects(args.home, args.project or ".")[0],
                args.n,
                args.decision,
                " ".join(args.hint),
                store,
            )
            print(f"answered question {args.n}")
            return 0
        found = inbox(projects(args.home, args.project), store)
    except (HomeError, StoreError, OSError) as err:
        print(f"inbox: {err}", file=sys.stderr)
        return 1
    if not found:
        print("Nothing waits for you.")
    for item in found:
        options = f"  options: {', '.join(item['options'])}" if item["options"] else ""
        print(f"{item['project']}  question {item['n']}: {item['title']}{options}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
