"""The review of a try: the reviewer reads the change with the review lens, and
from tier 3 with the security lens too. It reads the change as text and runs
none of it.

The driver calls `review` with its own way to run the reviewer, then hands the
verdict to the gate as a fact. Tier 1 passes at once. A finding counts only when
it points to a file and a line inside the change: the rest are dropped, so a
reviewer cannot fail a try on a guess.
"""

import re

from gate.gitio import git

LENSES_BY_TIER = {1: (), 2: ("review",), 3: ("review", "security"), 4: ("review", "security")}
DIFF_LIMIT = 120000
LEVELS = ("blocking", "major", "minor")  # the worst first
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def diff(repo, base: str, head: str, leave_out=(), cut: bool = True) -> str:
    """The change as text, cut to DIFF_LIMIT characters unless cut is False. leave_out
    names files that the text does not show."""
    paths = ["--", ".", *(f":(exclude,literal){p}" for p in leave_out)] if leave_out else []
    text = git(repo, "diff", f"{base}...{head}", *paths)
    return text[:DIFF_LIMIT] if cut else text


def files(repo, base: str, head: str) -> list:
    """The paths that the change from base to head adds, changes, or removes."""
    out = git(repo, "diff", "--name-only", "-z", "--no-renames", f"{base}...{head}")
    return [p for p in out.split("\0") if p]


def changed_lines(change: str) -> dict:
    """{path: set of line numbers} that each hunk of the diff covers on the new side."""
    out, path = {}, None
    for line in change.splitlines():
        if line.startswith("+++ "):
            name = line[4:].strip()
            path = None if name == "/dev/null" else name.removeprefix("b/")
            if path:
                out.setdefault(path, set())
        elif path and (m := HUNK.match(line)):
            start, count = int(m[1]), int(m[2] if m[2] is not None else 1)
            out[path].update(range(start, start + max(count, 1)))
    return out


def in_change(finding: dict, lines: dict) -> bool:
    line = finding.get("line")
    return finding.get("file") in lines and isinstance(line, int) and line in lines[finding["file"]]


def lens_inputs(level: int, ticket: str, change: str, lenses=None, files=None) -> list:
    """[(lens, inputs)] for each lens of a review: the roles to ask. They read the same
    change and do not depend on one another, so they may run at once.

    The diff in the inputs is cut to DIFF_LIMIT characters. When the change is longer,
    the inputs say so with diff_cut, and files lists every path of the change: the
    reviewer's copy holds the change, so the reviewer reads the rest there."""
    lenses = LENSES_BY_TIER[level] if lenses is None else lenses
    inputs = {"ticket": ticket, "diff": change[:DIFF_LIMIT], "tier": level}
    if len(change) > DIFF_LIMIT:
        inputs["diff_cut"] = True
    if files:
        inputs["files"] = list(files)
    return [(lens, dict(inputs)) for lens in lenses]


def unread_of(data: dict) -> list:
    """The parts of the change that a reviewer's answer says it did not read, under
    `unread`: a list of paths or parts, or one line."""
    found = data.get("unread")
    if isinstance(found, str):
        return [found] if found.strip() else []
    return [str(u) for u in found if str(u).strip()] if isinstance(found, list) else []


def judge(level: int, change: str, answers: list) -> tuple:
    """Return (passed, findings, text) from [(lens, answer)], each answer
    {verdict, findings: [{level, text, file, line}], unread}. A "fail" verdict with no
    blocking finding at all still fails, and so does an answer whose unread lists a part
    of the change that the reviewer did not read: that finding carries the list under
    unread."""
    if not answers:
        return True, [], f"Not needed for tier {level}."
    lines = changed_lines(change)
    findings, dropped = [], 0
    for lens, data in answers:
        found = data.get("findings", [])
        kept = [f for f in found if in_change(f, lines)]
        dropped += len(found) - len(kept)
        findings += [{**f, "lens": lens} for f in kept]
        if data.get("verdict") == "fail" and not any(f.get("level") == "blocking" for f in found):
            findings.append({"lens": lens, "level": "blocking", "text": "the reviewer failed it"})
        unread = unread_of(data)
        if unread:
            # A review of part of the change is no pass, whatever its verdict.
            findings.append(
                {
                    "lens": lens,
                    "level": "blocking",
                    "text": "the reviewer did not read all of the change: " + ", ".join(unread),
                    "unread": unread,
                }
            )
    findings.sort(
        key=lambda f: LEVELS.index(f.get("level")) if f.get("level") in LEVELS else len(LEVELS)
    )
    blocking = [f for f in findings if f.get("level") == "blocking"]
    out = [
        f"- {f.get('level')} ({f['lens']}): {f.get('text', '')}"
        + (f" {f['file']}:{f.get('line', '')}" if f.get("file") else "")
        for f in findings
    ]
    if dropped:
        out.append(f"The review dropped {dropped} finding(s) that point outside the change.")
    title = (
        f"Passed. Tier {level}."
        if not blocking
        else f"Failed: {len(blocking)} blocking finding(s). Tier {level}."
    )
    return not blocking, findings, "\n".join([title, *out])


def review(level: int, ticket: str, change: str, run_role, lenses=None) -> tuple:
    """Return (passed, findings, text).

    run_role(lens, inputs) runs the reviewer and returns its answer:
    {verdict, findings: [{level, text, file, line}]}. A "fail" verdict with no
    blocking finding at all still fails. `lenses` replaces the tier's lenses, for
    the review of a whole task. To ask the lenses at once, use lens_inputs and judge.
    """
    asked = lens_inputs(level, ticket, change, lenses)
    return judge(level, change, [(lens, run_role(lens, inputs)) for lens, inputs in asked])
