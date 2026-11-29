"""Read a test file test by test, and find the existing tests a change breaks. Python 3,
standard library only.

Tollgate copies this file into a project as .tollgate/checks/kept_tests.py, next to
check_locked.py, which loads it. The gate's manifest, the guard hook, and check_locked.py
all read tests with it, so there is one parser of each language.

After a ticket's change merges to main, its lock no longer locks a test file whole when
the file's language has an entry in TEST_SOURCES: each test of it is kept by itself. A
later change may add tests next to it, but may not change it, or remove or rename it. A
test that the later ticket lists under `adapts:`, as `file::test`, may change, but not go.
"""

import ast
import re
from pathlib import PurePosixPath


def python_tests(data: bytes | None) -> dict:
    """{test name: the test's source, as its syntax tree} for each test function in a
    Python file, in a class or not. {} for a file that is missing or does not parse."""
    if data is None:
        return {}
    try:
        tree = ast.parse(data.decode())
    except (SyntaxError, UnicodeDecodeError, ValueError):
        return {}
    return {
        n.name: ast.dump(n)
        for n in ast.walk(tree)
        if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and n.name.startswith("test")
    }


# A Go test function: Test, Fuzz, or Example, then a name that does not start in lower
# case. A method of a testify suite that starts with Test is a test too, such as
# `func (s *storeSuite) TestC1Saves(`. A top-level test of the package runs the suite, and
# the report names the method under it: `TestStore/TestC1Saves`. TestMain runs the tests
# of a package and is no test of its own.
GO_TEST = re.compile(
    r"^func\s+(?:\([^)]*\)\s*(?=Test(?![a-z])))?"
    r"((?:Test|Fuzz|Example)(?![a-z])\w*)\s*\(",
    re.MULTILINE,
)


def go_tests(data: bytes | None) -> set:
    """The names of the test functions and suite methods in a Go file. An empty set for a
    missing file."""
    if data is None:
        return set()
    return set(GO_TEST.findall(data.decode(errors="replace"))) - {"TestMain"}


# A line that starts a new top-level declaration of a Go file.
GO_TOP = re.compile(r"^(?:func|type|var|const|import)\b", re.MULTILINE)


def go_test_sources(data: bytes | None) -> dict:
    """{test name: its source} for each test function and suite method of a Go file:
    from its `func` line to the next top-level declaration or the end of the file, less
    the blank and comment lines at its end, which belong to the next declaration. A raw
    string that holds a line `}` does not end it early."""
    if data is None:
        return {}
    text = data.decode(errors="replace")
    found = {}
    for match in GO_TEST.finditer(text):
        end = GO_TOP.search(text, match.end())
        lines = text[match.start() : end.start() if end else len(text)].splitlines()
        while lines and (not lines[-1].strip() or lines[-1].lstrip().startswith("//")):
            lines.pop()
        found[match.group(1)] = "\n".join(lines)
    return found


# The source of each test function of a test file, by the file's suffix: {name: source}.
# A language plugs in here with a function from the file's bytes to that dict. A file of
# another language has no such function, so a test file of it that was there at the
# start must stay unchanged, whole.
TEST_SOURCES = {".py": python_tests, ".go": go_test_sources}


def reads_tests(path: str, data: bytes | None) -> bool:
    """True when a file can be kept test by test: its language has an entry in
    TEST_SOURCES, and it holds at least one test. A file with no test, such as a helper or
    a fixture, stays locked whole."""
    sources = TEST_SOURCES.get(PurePosixPath(path).suffix)
    return sources is not None and bool(sources(data))


def broken_tests(
    path: str, kept: bytes | None, before: bytes | None, after: bytes | None, adapts=()
) -> list:
    """One line for each test of kept that a change from before to after removes or
    changes. kept is the file on main, or at the ticket's start; before and after are the
    file before and after the change. A test of kept that before no longer holds as it was
    is left out: the change did not do that. A test under adapts may change, but not go."""
    sources = TEST_SOURCES[PurePosixPath(path).suffix]
    old, then, now = sources(kept), sources(before), sources(after)
    found = []
    for name, source in sorted(old.items()):
        if then.get(name) != source:
            continue
        if name not in now:
            found.append(
                f"{path}::{name} is an existing test, and the change removes or "
                "renames it, or the file no longer parses. Leave existing tests as "
                "they are, and add new tests next to them"
            )
        elif now[name] != source and f"{path}::{name}" not in adapts:
            found.append(
                f"{path}::{name} is an existing test, and the change changes it. "
                "Leave it as it is, or list it under adapts: in the ticket if the "
                "signature change needs it"
            )
    return found


def adapts_of(ticket: str) -> list:
    """The entries under `adapts:` in the header of a ticket file's text, as `file::test`.
    gate.tickets reads the whole ticket; this reads only that line, for a check with no
    Tollgate code. A test checks that the two agree."""
    lines = ticket.splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in lines[1:]:
        return []
    for line in lines[1 : lines.index("---", 1)]:
        key, sep, value = line.partition(":")
        if sep and key.strip() == "adapts":
            return [v.strip() for v in value.split(",") if v.strip()]
    return []
