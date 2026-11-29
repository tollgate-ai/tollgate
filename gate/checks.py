"""Run the checks of a project and collect their results.

A check names a hook of the project's .pre-commit-config.yaml, and runs as

    pre-commit run <hook> --all-files --hook-stage <stage>

in the folder of the copy, at the stage the hook runs at (see
gate.precommit_config.run_stage). The project's commands stay in the project's own
config, so the project works without Tollgate. The writing check is Tollgate's own, so
it keeps its command in the settings, under `run`.
"""

import argparse
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath

from gate import junit
from gate import precommit_config as pc
from gate import settings as st


@dataclass
class CheckResult:
    name: str
    passed: bool
    timed_out: bool = False
    output: str = ""  # the last lines, to show
    # All the check said. A reader that looks for a file or an error in the output reads
    # this: a long run, such as a compile error in many packages, scrolls past the tail.
    full: str = ""

    @property
    def text(self) -> str:
        return self.full or self.output


@dataclass
class Results:
    checks: list = field(default_factory=list)
    tests: dict = field(default_factory=dict)  # test id -> {"status", "file"}

    def failed_checks(self):
        return sorted(c.name for c in self.checks if not c.passed)

    def to_json(self) -> str:
        return json.dumps(
            {"checks": [asdict(c) for c in self.checks], "tests": self.tests}, indent=2
        )

    @classmethod
    def from_json(cls, text: str) -> "Results":
        data = json.loads(text)
        return cls([CheckResult(**c) for c in data["checks"]], data["tests"])


# The project's own commands get no secret by default. Their code may be written by the AI.
SECRET_ENDINGS = ("_TOKEN", "_API_KEY", "_SECRET", "_PASSWORD")
# Without these, the AI's code cannot reach your SSH agent or Tollgate's key and state.
DROPPED = st.DROPPED_NAMES


def project_env(keep=()) -> dict:
    """The environment for the project's own commands: without Tollgate's import path,
    so Tollgate's modules cannot shadow the project's, and without any secret. keep names
    the variables a check's `env` lets through, such as the token of a test server that
    integration tests need: you set it, and only that check gets it."""
    return {
        k: v
        for k, v in os.environ.items()
        if k not in DROPPED and (k in keep or not k.upper().endswith(SECRET_ENDINGS))
    }


def _tail(text: str, lines: int = 40) -> str:
    return "\n".join(text.splitlines()[-lines:])


def command_of(check: dict, workdir) -> tuple:
    """(command, problem) for a check. The command is a list for a hook, and a string for
    a shell to run for the writing check. problem says why the check cannot run."""
    if "hook" not in check:
        return check["run"], ""
    config = Path(workdir, pc.CONFIG)
    text = config.read_text(errors="replace") if config.is_file() else ""
    stage = pc.run_stage(text, check["hook"])
    if stage is None:
        return None, f"the hook {check['hook']} is not in {pc.CONFIG}"
    return [
        "pre-commit",
        "run",
        check["hook"],
        "--all-files",
        "--hook-stage",
        stage,
        "--color",
        "never",
    ], ""


def test_checks(settings: dict) -> list:
    """The checks that run tests: `tests`, and each check that writes a test report, such
    as an `integration` check for the tests a build tag or marker keeps out of `tests`."""
    return [
        name for name, check in settings["checks"].items() if name == "tests" or check.get("report")
    ]


def run(settings: dict, workdir, only=None) -> Results:
    """Run each check in the folder and read each test report it names.

    A check that runs longer than its limit counts as failed.
    """
    results = Results()
    for name, check in settings["checks"].items():
        if only and name not in only:
            continue
        minutes = check.get("minutes", settings["check_minutes"])
        report = Path(workdir, check["report"]) if check.get("report") else None
        if report and report.exists():
            report.unlink()
        command, problem = command_of(check, workdir)
        if problem:
            result = CheckResult(name, False, False, problem)
        else:
            try:
                proc = subprocess.run(
                    command,
                    shell=isinstance(command, str),
                    cwd=workdir,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=minutes * 60,
                    env=project_env(check.get("env", ())),
                )
                said = proc.stdout + proc.stderr
                result = CheckResult(name, proc.returncode == 0, False, _tail(said), said)
            except subprocess.TimeoutExpired:
                result = CheckResult(name, False, True, f"ran longer than {minutes} minutes")
            except OSError as err:
                result = CheckResult(name, False, False, f"the check cannot start: {err}")
        results.checks.append(result)
        if report and report.exists():
            for test_id, test in junit.read(report).items():
                results.tests[test_id] = {"status": test.status, "file": test.file}
    return results


# A compile or type error about a name that is not there yet, or about the arguments,
# return values, or methods of a name whose signature the ticket changes, in Go,
# TypeScript, mypy, pyright, and Rust. Each pattern gives the parts of the name, the
# qualifier first; a group that did not match gives no part. A Go generic type drops its
# type arguments: `flow.Spec[testParams]` is `flow.Spec`. In a call such as `j.Notice`,
# the qualifier may be a variable, so the pattern gives only the name, `Notice`. An error
# that names no function, such as Go's `too many return values`, is not here.
MISSING_NAME = [
    (re.compile(p), order)
    for p, order in (
        (r"undefined: ([\w.]+)", (1,)),  # Go
        (r"\S+ undefined \(type \*?([\w.]+)(?:\[.*\])? has no (?:field or )?method (\w+)", (1, 2)),
        (r"unknown field '?(\w+)'? in struct literal of type \*?([\w.]+)", (2, 1)),
        (r"assignment mismatch: .* but (?:[\w.]+\.)?(\w+) returns \d+ values?", (1,)),
        (
            r"does not implement \*?([\w.]+)(?:\[.*?\])? \((?:wrong type for|missing) method (\w+)\)",
            (1, 2),
        ),
        (r"(?:not enough|too many) arguments in call to (?:[\w.]+\.)?(\w+)", (1,)),
        # A seam whose return type changes: `cannot use stop(ctx) (value of interface type
        # error) as int value in return statement`.
        (r"cannot use (?:[\w.]+\.)?(\w+)\(.*\) \(value of .*\) as .+ value in", (1,)),
        (
            r"Property '([\w$]+)' is missing in type '[^']*' but required in type '([\w$.]+)'",
            (2, 1),
        ),  # TypeScript
        (r"has no exported member (?:named )?'([\w$]+)'", (1,)),
        (r"Cannot find name '([\w$]+)'", (1,)),
        (r"Property '([\w$]+)' does not exist on type", (1,)),
        (r'Module "([\w.]+)" has no attribute "(\w+)"', (1, 2)),  # mypy
        (r'Name "(\w+)" is not defined', (1,)),
        (
            (
                r'(?:Too (?:few|many) arguments|Unexpected keyword argument "\w+") for "(\w+)"'
                r'(?: of "(\w+)")?'
            ),
            (2, 1),
        ),
        (r'Missing positional arguments? .* in call to "(\w+)"(?: of "(\w+)")?', (2, 1)),
        (r'"(\w+)" has no attribute "(\w+)"', (1, 2)),
        (r'"(\w+)" is not a known attribute of module "([\w.]+)"', (2, 1)),  # pyright
        (r'"(\w+)" is unknown import symbol', (1,)),
        (r"cannot find \w+(?: or \w+)? `(\w+)` in (?:module|crate) `([\w:]+)`", (2, 1)),  # Rust
        (r"cannot find \w+(?: or \w+)? `(\w+)`", (1,)),
        (r"unresolved import `([\w:]+)`", (1,)),
        (r"no method named `(\w+)` found", (1,)),
        (r"no function or associated item named `(\w+)` found for \w+ `([\w:]+)`", (2, 1)),
        (r"not all trait items implemented, missing: `(\w+)`", (1,)),
        (r"method `(\w+)` is not a member of trait `([\w:]+)`", (2, 1)),
    )
]
NOT_A_NAME = {"crate", "self", "super"}
# Lines that name a file but are no error of their own: the Go compiler stops after 10
# errors with "too many errors", and golangci-lint heads a package that does not compile
# with "file:1: : # <package>".
NOT_AN_ERROR = re.compile(r":\d+:\d+: too many errors|:\d+: : # \S")


def _parts(text: str) -> list:
    return [p for p in re.findall(r"[A-Za-z_$][\w$]*", text) if p not in NOT_A_NAME]


# `go test` names a type of another package by its quoted import path, as in
# `"example.com/app/internal/store".Jobs`, where `go vet` and golangci-lint write
# `store.Jobs`. The last element of the path stands for the package, so both read alike.
GO_IMPORT_PATH = re.compile(r'"(?:[\w.~-]+/)*([\w.~-]+)"\.(?=[A-Za-z_])')


def _missing_name(line: str) -> list | None:
    line = GO_IMPORT_PATH.sub(lambda m: m.group(1) + ".", line)
    for pattern, order in MISSING_NAME:
        found = pattern.search(line)
        if found:
            return [p for g in order for p in _parts(found.group(g) or "")]
    return None


def only_missing_seams(output: str, files: list, seams: list, desired=frozenset()) -> bool:
    """True when each line of a check's output that names one of the files is a compile
    or type error about a name that one of the seams names, such as `undefined:
    logging.Cause` for the seam `internal/logging.Cause`, or about the arguments, return
    values, or methods of such a name, as when a seam's signature changes (MISSING_NAME). The name matches when its parts
    end the seam's parts, or end a leading run of them: then it names an owner of the seam,
    such as `ports.JobState` for the seam `internal/ports.JobState.Live`. A Rust error names its file on a later `-->` line, so that line
    counts as the `error` line above it. The Go compiler stops after 10 errors with a line
    `too many errors`, and golangci-lint heads a package that does not compile with a
    line `file:1: : # <package>`. Each names the file but is no error of its own, so it
    is skipped.

    desired holds the names that the ticket's Desired behavior writes
    (tickets.Ticket.desired_names). A missing name counts as a seam's too when the Desired
    behavior writes its last part and the rest of it names a seam's package or owner, such
    as `jobs.SweeperOptions` for the seam `jobs.NewSweeper` and the Desired behavior
    `NewSweeper(o SweeperOptions)`: a type that a seam's signature takes or gives is new
    with the seam. A bare name counts so in a test that sits in such a package's folder.

    Before the build, a new test that calls a seam the builder adds does not compile, so
    a vet, type, or lint check fails on it. That is the test failing for the right reason.
    Any other error on the files, and an output that names none of them, gives False.
    not_seam_errors gives those other errors."""
    return not_seam_errors(output, files, seams, desired) == []


def not_seam_errors(output: str, files: list, seams: list, desired=frozenset()) -> list | None:
    """The errors of a check's output on the files that are not about a seam's name, as
    only_missing_seams reads them, each once and without its file and line number, such
    as `undefined: store.SweepStore`. [] when each error is about a seam, and None when
    no line of the output names one of the files."""
    lines = output.splitlines()
    seam_parts = [_parts(s) for s in seams]
    named, found = 0, []
    for i, line in enumerate(lines):
        # A line names a file when a path of the files comes with a line number, as a
        # compiler writes `file:10:5:` or `file(10,5):`. A test runner also lists the
        # packages of a folder, such as `internal/store/queries` with no tests: that is
        # no error.
        file = next((f for f in files if re.search(re.escape(f) + r"\S*[:(]\d", line)), "")
        if not file or NOT_AN_ERROR.search(line):
            continue
        named += 1
        if line.lstrip().startswith("-->"):
            line = next((x for x in reversed(lines[:i]) if x.lstrip().startswith("error")), "")
        parts = _missing_name(line)
        if parts and len(parts) == 1 and _in_seam_folder(file, seams):
            continue
        if parts and _named_with_a_seam(parts, file, desired, seam_parts):
            continue
        if not parts or not any(_names_seam_or_owner(parts, s) for s in seam_parts):
            # The token that holds the file and line number, such as `a_test.go:9:5:`
            # or `a.ts(9,5):`, is cut. A Rust `error` line holds neither.
            # With nothing left, the line itself is the error, so it still counts.
            error = re.sub(r"\S*" + re.escape(file) + r"\S*\s*", "", line, count=1).strip()
            error = error or lines[i].strip()
            if error not in found:
                found.append(error)
    return found if named else None


def _in_seam_folder(file: str, seams: list) -> bool:
    """True when the file sits right in a folder that a seam names as a whole, such as
    `internal/api/gen/common`: a test inside that package names its members with no
    prefix, as in `undefined: Unauthorized`, and the builder adds them all."""
    folder = str(Path(file).parent) if file else ""
    return bool(folder) and any(
        "/" in s and "." not in s.rsplit("/", 1)[-1] and s.strip("/") == folder for s in seams
    )


def _named_with_a_seam(parts: list, file: str, desired, seam_parts: list) -> bool:
    """True when the ticket's Desired behavior writes the name's last part, and the rest
    of the name is a run of a seam's qualifier: its package or owner, as `jobs` is for the
    seam `jobs.NewSweeper`. A bare name takes the folder of its test file as its package,
    as a test inside the package names the type with no prefix."""
    if parts[-1] not in desired:
        return False
    owner = parts[:-1] or [_folder_name(file)]
    n = len(owner)
    return any(s[:-1][k : k + n] == owner for s in seam_parts for k in range(len(s) - n))


def _folder_name(file: str) -> str:
    """The name of the folder that holds a file, or of the folder itself for an entry
    that ends with a slash, as the freeze names the folder of a Go package."""
    path = PurePosixPath(file)
    return path.name if file.endswith("/") else path.parent.name


def _names_seam_or_owner(parts: list, seam: list) -> bool:
    """True when the parts end the seam's parts, or end a leading run of them: `ports.JobState`
    names the owner of the seam `internal/ports.JobState.Live`, which the builder adds too.
    Also true when a leading run of the parts ends the seam's parts: `flow.Spec.Do` names a
    member of the seam `internal/flow.Spec`, and the builder adds the members of a seam."""
    n = len(parts)
    if any(seam[k - n : k] == parts for k in range(n, len(seam) + 1)):
        return True
    return any(parts[:m] == seam[-m:] for m in range(1, min(n, len(seam) + 1)))


def main(argv=None) -> int:
    from gate import settings as st

    parser = argparse.ArgumentParser(prog="tollgate checks", description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", default="origin/main", help="read the settings from here")
    parser.add_argument("--only", action="append", help="run only this check")
    parser.add_argument("--setup", action="store_true", help="run the setup commands first")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    settings = st.load_from_ref(args.repo, args.base)
    if args.setup:
        for command in settings["setup"]:
            subprocess.run(command, shell=True, cwd=args.repo, check=True, env=project_env())
    results = run(settings, args.repo, args.only)
    with open(args.out, "w") as f:
        f.write(results.to_json())
    for check in results.checks:
        print(f"{check.name}: {'passed' if check.passed else 'failed'}")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
