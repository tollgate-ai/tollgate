"""Where Tollgate keeps its state: outside the project, where no AI role can write.

    state_dir(project)   ~/.local/state/tollgate/<name>-<hash>/  (Linux)
                         ~/Library/Application Support/tollgate/<name>-<hash>/  (macOS)
    key_dir()            ~/.config/tollgate/   (this machine's secret)

The state folder holds:

    locks/<ticket>.json                a lock of a ticket's tests
    plans/<task>.json                  a lock of an approved plan
    passes/<commit>.json               a record that a commit passed the gate
    approvals/<commit>.json            your approval of a tier 3 or 4 change
    questions/<n>.json                 a question for you, and your answer
    builders/<ticket>/                 the builder's copy of the project
    logs/  reports/  lessons/  run/    the driver's logs, reports, lessons, run locks
    run/started/<key>.json             when the subagent of a waiting step started

TOLLGATE_STATE and TOLLGATE_KEYS override the two roots, for tests.
"""

import hashlib
import hmac
import json
import os
import re
import sys
from pathlib import Path

KINDS = (
    "locks",
    "plans",
    "passes",
    "approvals",
    "questions",
    "builders",
    "logs",
    "reports",
    "lessons",
    "run",
)


def _root() -> Path:
    if os.environ.get("TOLLGATE_STATE"):
        return Path(os.environ["TOLLGATE_STATE"])
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "tollgate"
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "tollgate"


def key_dir() -> Path:
    """The folder of this machine's secret. No role may read it."""
    if os.environ.get("TOLLGATE_KEYS"):
        return Path(os.environ["TOLLGATE_KEYS"])
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "tollgate"


def state_dir(project: str) -> Path:
    """The state folder of one project. Two projects with the same name get two folders."""
    real = os.path.realpath(project)
    tag = hashlib.sha256(real.encode()).hexdigest()[:10]
    return _root() / f"{Path(real).name}-{tag}"


def path(project: str, kind: str, *parts: str) -> Path:
    """A path in the state folder. kind is one of KINDS. The folder is created."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind of state: {kind}")
    folder = state_dir(project) / kind
    folder.mkdir(parents=True, exist_ok=True)
    return folder.joinpath(*parts)


def dumps(record: dict) -> bytes:
    """The exact bytes of a record: JSON with sorted keys and a final newline."""
    return (json.dumps(record, sort_keys=True, indent=1) + "\n").encode()


class RecordError(RuntimeError):
    """A record is missing or cannot be read. The message says why."""


def write_record(path: Path, record: dict) -> None:
    """Write record to path."""
    path.write_bytes(dumps(record))


def read_record(path: Path) -> dict:
    """Return the record at path. Raise RecordError when it is missing or not a record."""
    try:
        record = json.loads(path.read_bytes())
    except OSError:
        raise RecordError(f"{path.name} is missing") from None
    except ValueError:
        raise RecordError(f"{path.name} is not a record") from None
    if not isinstance(record, dict):
        raise RecordError(f"{path.name} is not a record")
    return record


def machine_secret() -> bytes:
    """This machine's secret: random bytes in key_dir(), made on first use. The driver
    uses it to check that a saved answer is its own."""
    path = key_dir() / "secret"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(path.parent, 0o700)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(os.urandom(32))
    return path.read_bytes()


STEP_KEY = re.compile(r"^[0-9a-f]{64}$")
# The last line of a step's prompt as next prints it. The hook finds the step by it.
STEP_LINE = "Tollgate step: "


def _start_mac(found_key: str, at: float) -> str:
    secret = hashlib.sha256(b"tollgate-started\0" + machine_secret()).digest()
    return hmac.new(secret, f"{found_key}\0{at!r}".encode(), hashlib.sha256).hexdigest()


def start_path(project: str, found_key: str) -> Path:
    """The mark of when the subagent of the waiting step `found_key` started."""
    if not STEP_KEY.match(found_key):
        raise ValueError(f"not a step key: {found_key!r}")
    folder = path(project, "run", "started")
    folder.mkdir(exist_ok=True)
    return folder / f"{found_key}.json"


def mark_start(project: str, found_key: str, at: float) -> None:
    """Note that the step's subagent started at `at`. The hook writes it, and only the
    hook: no role may write the state folder. It carries a code made with the machine
    secret, so a mark that a role writes some other way counts for nothing."""
    at = float(at)
    target = start_path(project, found_key)
    tmp = target.with_name(f".{target.name}.{os.getpid()}")
    tmp.write_bytes(dumps({"key": found_key, "started_at": at, "mac": _start_mac(found_key, at)}))
    os.replace(tmp, target)


def read_start(project: str, found_key: str) -> float | None:
    """When the step's subagent started, or None: no mark, or one whose code does not
    verify."""
    try:
        found = json.loads(start_path(project, found_key).read_bytes())
        at = found["started_at"]
        if (
            isinstance(at, (int, float))
            and not isinstance(at, bool)
            and hmac.compare_digest(str(found["mac"]), _start_mac(found_key, float(at)))
        ):
            return float(at)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def drop_start(project: str, found_key: str) -> None:
    if STEP_KEY.match(found_key):
        start_path(project, found_key).unlink(missing_ok=True)
