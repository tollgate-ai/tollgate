"""Tests for the guard hook and the role settings files.

The hook is run as Claude Code runs it: a process with the tool call JSON on
standard input. Exit 0 lets the call run; exit 2 refuses it, with the reason on
standard error.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gate import state
from hooks import policy

GUARD = str(Path(__file__).resolve().parent.parent / "hooks" / "guard.py")
HOOKS_JSON = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"


class Env(unittest.TestCase):
    """A project, its state folder with one lock, and a builder's copy."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(os.path.realpath(tmp.name))
        self.env = {"TOLLGATE_STATE": str(root / "state"), "TOLLGATE_KEYS": str(root / "keys")}
        patch = mock.patch.dict(os.environ, self.env)
        patch.start()
        self.addCleanup(patch.stop)
        self.project = root / "project"
        self.project.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.project)], check=True)
        self.copy = state.path(str(self.project), "builders", "T-1")
        self.copy.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "tg/T-1", str(self.copy)], check=True)
        lock = {
            "ticket": "T-1",
            "manifest": {
                "files": {"tests/test_t1.py": "sha256:x", ".tollgate/tickets/T-1/ticket.md": "x"},
                "tests": [],
                "keeps_behavior": [],
            },
        }
        state.path(str(self.project), "locks", "T-1.json").write_text(json.dumps(lock))

    def guard(self, tool, tool_input, role="builder", cwd=None, agent_type=None):
        """Run the hook. Return (exit code, standard error). agent_type is what
        Claude Code sends when the call comes from a subagent."""
        cwd = str(cwd or (self.copy if role else self.project))
        call = {
            "session_id": "s",
            "transcript_path": "/tmp/t.jsonl",
            "cwd": cwd,
            "hook_event_name": "PreToolUse",
            "tool_name": tool,
            "tool_input": tool_input,
        }
        if agent_type:
            call.update(agent_id="a1", agent_type=agent_type)
        args = [sys.executable, GUARD, "--project", str(self.project)]
        if role:
            args += ["--role", role, "--copy", str(self.copy)]
        done = subprocess.run(
            args,
            input=json.dumps(call),
            capture_output=True,
            text=True,
            env={**os.environ, **self.env},
            check=False,
        )
        return done.returncode, done.stderr

    def assertLets(self, *args, **kw):
        code, err = self.guard(*args, **kw)
        self.assertEqual((code, err), (0, ""))

    def assertRefuses(self, words, *args, **kw):
        code, err = self.guard(*args, **kw)
        self.assertEqual(code, 2, err)
        self.assertIn(words.lower(), err.lower())


class EditTest(Env):
    def test_an_edit_in_the_own_copy_runs(self):
        self.assertLets(
            "Edit", {"file_path": str(self.copy / "app.py"), "old_string": "a", "new_string": "b"}
        )
        self.assertLets("Write", {"file_path": "app.py", "content": "x"})

    def test_an_edit_of_a_locked_file_is_refused(self):
        self.assertRefuses(
            "locked by ticket T-1",
            "Write",
            {"file_path": str(self.copy / "tests/test_t1.py"), "content": "x"},
        )
        self.assertRefuses(
            "locked by ticket T-1", "MultiEdit", {"file_path": "tests/test_t1.py", "edits": []}
        )

    def test_the_test_writer_of_the_ticket_may_edit_its_locked_test(self):
        # The one replacement lock runs the test writer to fix a locked test of its ticket.
        self.assertLets(
            "Edit",
            {
                "file_path": str(self.copy / "tests/test_t1.py"),
                "old_string": "a",
                "new_string": "b",
            },
            role="test_writer",
        )
        # The ticket stays the driver's, and the builder may still not edit the test.
        self.assertRefuses(
            "under .tollgate/",
            "Edit",
            {"file_path": str(self.copy / ".tollgate/tickets/T-1/ticket.md")},
            role="test_writer",
        )
        self.assertRefuses(
            "locked by ticket T-1", "Edit", {"file_path": str(self.copy / "tests/test_t1.py")}
        )

    def test_the_planner_may_amend_a_locked_ticket_but_not_a_locked_test(self):
        # An amend changes a locked ticket in the task's copy; the store locks it again.
        ticket = ".tollgate/tickets/T-1/ticket.md"
        self.assertLets(
            "Edit",
            {"file_path": str(self.copy / ticket), "old_string": "a", "new_string": "b"},
            role="planner",
        )
        self.assertRefuses(
            "locked by ticket T-1",
            "Edit",
            {"file_path": str(self.copy / "tests/test_t1.py")},
            role="planner",
        )
        self.assertRefuses(
            "under .tollgate/", "Edit", {"file_path": str(self.copy / ticket)}, role="builder"
        )

    def test_a_test_writer_may_not_edit_a_file_another_ticket_locked(self):
        other = state.path(str(self.project), "builders", "T-2")
        other.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "tg/T-2", str(other)], check=True)
        self.copy = other  # the test writer of T-2, in its own copy
        self.assertRefuses(
            "locked by ticket T-1",
            "Edit",
            {"file_path": str(other / "tests/test_t1.py")},
            role="test_writer",
        )

    def test_an_edit_under_tollgate_is_refused(self):
        self.assertRefuses(
            "under .tollgate/", "Edit", {"file_path": str(self.copy / ".tollgate/settings.json")}
        )

    def test_a_planner_writes_plans_and_tickets_but_not_settings(self):
        self.assertLets(
            "Write", {"file_path": ".tollgate/plans/demo.md", "content": "x"}, role="planner"
        )
        self.assertRefuses(
            "under .tollgate/",
            "Write",
            {"file_path": ".tollgate/settings.json", "content": "x"},
            role="planner",
        )

    def test_your_own_session_writes_the_request_but_not_the_settings(self):
        self.assertLets(
            "Write", {"file_path": ".tollgate/requests/demo.md", "content": "x"}, role=""
        )
        self.assertLets("Write", {"file_path": ".tollgate/plans/demo.md", "content": "x"}, role="")
        for path in (
            ".tollgate/settings.json",
            ".tollgate/checks/x.py",
            ".tollgate/runner/x",
            ".tollgate/lenses/x.md",
        ):
            self.assertRefuses(
                "only the driver writes there",
                "Write",
                {"file_path": path, "content": "x"},
                role="",
            )

    def test_a_planner_does_not_write_requests(self):
        self.assertRefuses(
            "under .tollgate/",
            "Write",
            {"file_path": ".tollgate/requests/demo.md", "content": "x"},
            role="planner",
        )

    def test_an_edit_in_the_state_folder_outside_the_copy_is_refused(self):
        lock = state.path(str(self.project), "locks", "T-1.json")
        self.assertRefuses(
            "in the state folder", "Write", {"file_path": str(lock), "content": "{}"}
        )
        other = state.path(str(self.project), "builders", "T-2", "app.py")
        self.assertRefuses("in the state folder", "Edit", {"file_path": str(other)})

    def test_an_edit_in_the_key_folder_is_refused(self):
        self.assertRefuses(
            "key folder",
            "Write",
            {"file_path": self.env["TOLLGATE_KEYS"] + "/id_ed25519", "content": ""},
        )

    def test_a_role_edits_nothing_outside_its_copy(self):
        self.assertRefuses(
            "outside the role's own copy",
            "Write",
            {"file_path": str(self.project / "app.py"), "content": "x"},
        )

    def test_a_notebook_edit_is_checked_too(self):
        self.assertLets("NotebookEdit", {"notebook_path": str(self.copy / "n.ipynb")})
        self.assertRefuses(
            "locked by ticket T-1",
            "NotebookEdit",
            {"notebook_path": str(self.copy / "tests/test_t1.py")},
        )


GO_KEPT = "internal/components/components_test.go"
GO_TESTS = (
    'package components\n\nimport "testing"\n\n'
    'func TestOld(t *testing.T) {\n\tif 1 != 1 {\n\t\tt.Fatal("one")\n\t}\n}\n'
)
JS_KEPT = "web/ui.test.js"


class MergedLockTest(Env):
    """After a ticket merges, its lock keeps each test of a Go or Python test file by
    itself: a later ticket may add tests next to them, but may not change one, unless it
    lists the test under adapts:. Another file of the lock stays locked whole."""

    def setUp(self):
        super().setUp()
        git = [
            "git",
            "-C",
            str(self.project),
            "-c",
            "user.name=T",
            "-c",
            "user.email=t@t",
            "-c",
            "commit.gpgsign=false",
        ]
        for path, text in ((GO_KEPT, GO_TESTS), (JS_KEPT, "test('old', () => {});\n")):
            (self.project / path).parent.mkdir(parents=True, exist_ok=True)
            (self.project / path).write_text(text)
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "merge s3-8-ready"], check=True)
        merged = subprocess.run(
            [*git, "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        lock = {
            "ticket": "s3-8-ready",
            "commit": merged,
            "manifest": {"files": {GO_KEPT: "x", JS_KEPT: "x"}, "tests": []},
        }
        state.path(str(self.project), "locks", "s3-8-ready.json").write_text(json.dumps(lock))
        # The test writer of a later ticket, in its own copy, which holds the merged files.
        self.copy = state.path(str(self.project), "builders", "T-2")
        self.copy.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "tg/T-2", str(self.copy)], check=True)
        for path in (GO_KEPT, JS_KEPT):
            (self.copy / path).parent.mkdir(parents=True, exist_ok=True)
            (self.copy / path).write_text((self.project / path).read_text())

    def write_ticket(self, adapts=""):
        from tests.helpers import TICKET

        header = f"tests: {GO_KEPT}" + (f"\nadapts: {adapts}" if adapts else "")
        text = TICKET.replace("id: T-1", "id: T-2").replace("tests: tests/test_t1.py", header)
        path = self.copy / ".tollgate/tickets/T-2/ticket.md"
        path.parent.mkdir(parents=True)
        path.write_text(text)

    def edit(self, old, new):
        return {"file_path": str(self.copy / GO_KEPT), "old_string": old, "new_string": new}

    def test_a_new_test_goes_next_to_the_merged_tests(self):
        added = "\t}\n}\n\nfunc TestNew(t *testing.T) {}\n"
        self.assertLets("Edit", self.edit("\t}\n}\n", added), role="test_writer")
        self.assertLets(
            "Write",
            {
                "file_path": str(self.copy / GO_KEPT),
                "content": GO_TESTS + "\nfunc TestNew(t *testing.T) {}\n",
            },
            role="test_writer",
        )
        self.assertLets("Edit", self.edit("\t}\n}\n", added), role="builder")

    def test_a_changed_merged_test_is_refused_without_adapts(self):
        self.write_ticket()
        self.assertRefuses(
            f"{GO_KEPT}::TestOld is an existing test, and the change changes it",
            "Edit",
            self.edit('"one"', '"two"'),
            role="test_writer",
        )

    def test_a_removed_or_renamed_merged_test_is_refused(self):
        self.assertRefuses(
            "removes or renames it", "Edit", self.edit("TestOld", "TestRenamed"), role="test_writer"
        )
        self.assertRefuses(
            "removes or renames it",
            "Write",
            {"file_path": str(self.copy / GO_KEPT), "content": "package components\n"},
            role="test_writer",
        )

    def test_a_merged_test_under_adapts_may_change(self):
        self.write_ticket(f"{GO_KEPT}::TestOld")
        self.assertLets("Edit", self.edit('"one"', '"two"'), role="test_writer")

    def test_an_edit_the_hook_cannot_read_is_refused(self):
        self.assertRefuses(
            "cannot tell what this edit changes",
            "Edit",
            self.edit("not in the file", "x"),
            role="test_writer",
        )

    def test_a_file_the_parser_cannot_read_stays_locked_whole(self):
        self.assertRefuses(
            "locked by ticket s3-8-ready",
            "Edit",
            {
                "file_path": str(self.copy / JS_KEPT),
                "old_string": "});",
                "new_string": "});\ntest('new', () => {});",
            },
            role="test_writer",
        )

    def test_an_unmerged_lock_still_locks_the_whole_file(self):
        lock = state.path(str(self.project), "locks", "s3-8-ready.json")
        record = json.loads(lock.read_text())
        record["commit"] = "0" * 40  # not on main
        lock.write_text(json.dumps(record))
        self.assertRefuses(
            "locked by ticket s3-8-ready",
            "Edit",
            self.edit("\t}\n}\n", "\t}\n}\n\nfunc TestNew(t *testing.T) {}\n"),
            role="test_writer",
        )

    def test_the_policy_denies_only_the_files_locked_whole(self):
        deny = policy.settings_for("test_writer", str(self.copy), str(self.project))["permissions"][
            "deny"
        ]
        here = "/" + os.path.realpath(self.copy)
        self.assertIn(f"Edit({here}/{JS_KEPT})", deny)
        self.assertNotIn(f"Edit({here}/{GO_KEPT})", deny)

    def test_your_own_session_may_add_a_test_but_not_change_one(self):
        self.assertLets(
            "Edit",
            {
                "file_path": str(self.project / GO_KEPT),
                "old_string": "\t}\n}\n",
                "new_string": "\t}\n}\n\nfunc TestNew(t *testing.T) {}\n",
            },
            role="",
        )
        self.assertRefuses(
            "changes it",
            "Edit",
            {
                "file_path": str(self.project / GO_KEPT),
                "old_string": '"one"',
                "new_string": '"two"',
            },
            role="",
        )


class PersonTest(Env):
    """With no role, the hook guards your own session in the project."""

    def test_you_edit_code_and_write_a_ticket(self):
        self.assertLets("Edit", {"file_path": str(self.project / "app.py")}, role="")
        self.assertLets(
            "Write", {"file_path": ".tollgate/tickets/T-9/ticket.md", "content": "x"}, role=""
        )

    def test_you_do_not_edit_a_locked_file_or_the_state_folder(self):
        self.assertRefuses(
            "locked by ticket T-1",
            "Edit",
            {"file_path": str(self.project / "tests/test_t1.py")},
            role="",
        )
        self.assertRefuses(
            "in the state folder", "Edit", {"file_path": str(self.copy / "app.py")}, role=""
        )


class YourPushTest(Env):
    """Your own session may push a branch for review, but never main."""

    def test_you_push_a_branch(self):
        subprocess.run(["git", "-C", str(self.project), "switch", "-q", "-c", "fix-x"], check=True)
        for command in (
            "git push -u origin fix-x",
            "git push",
            "git push origin",
            "git push origin HEAD",
            "git push --force-with-lease origin fix-x",
        ):
            self.assertLets("Bash", {"command": command}, role="")

    def test_you_do_not_push_main(self):
        for command in (
            "git push origin main",
            "git push origin HEAD:main",
            "git push origin fix-x:refs/heads/main",
            "git push --all",
            "git push --mirror",
            "git push origin +main",
        ):
            self.assertRefuses("main", "Bash", {"command": command}, role="")
        # On main, a push with no branch named pushes main.
        self.assertRefuses("main", "Bash", {"command": "git push"}, role="")


class AgentTypeTest(Env):
    """A Tollgate subagent gets its role's rules from the agent type Claude Code sends."""

    def test_a_tollgate_subagent_is_its_role(self):
        for agent_type in ("builder", "tollgate:builder"):
            self.assertRefuses(
                "no role pushes",
                "Bash",
                {"command": "git push origin fix-x"},
                role="",
                agent_type=agent_type,
            )
        self.assertRefuses(
            "reads only", "Bash", {"command": "ls"}, role="", agent_type="tollgate:reviewer"
        )
        self.assertRefuses(
            "reads only",
            "Edit",
            {"file_path": str(self.project / "app.py")},
            role="",
            agent_type="tollgate:analyst",
        )

    def test_another_subagent_keeps_your_session_s_rules(self):
        self.assertLets(
            "Edit", {"file_path": str(self.project / "app.py")}, role="", agent_type="Explore"
        )
        self.assertRefuses(
            "locked by ticket T-1",
            "Edit",
            {"file_path": str(self.project / "tests/test_t1.py")},
            role="",
            agent_type="general-purpose",
        )


class StepFileTest(Env):
    """In session mode a subagent's copy comes from the step file, run/step.json."""

    def write_step(self, role, policy=None, copy=None):
        step = {"role": role, "policy": policy or role, "copy": str(copy or self.copy), "key": "k"}
        state.path(str(self.project), "run", "step.json").write_text(json.dumps(step))

    def edit(self, path="app.py"):
        return "Write", {"file_path": str(self.copy / path), "content": "x"}

    def test_a_subagent_edits_the_copy_the_step_file_names(self):
        self.write_step("builder")
        self.assertLets(*self.edit(), role="", agent_type="tollgate:builder")
        self.assertRefuses(
            "outside the role's own copy",
            "Write",
            {"file_path": str(self.project / "app.py"), "content": "x"},
            role="",
            agent_type="tollgate:builder",
        )

    def test_a_step_for_another_role_gives_no_copy(self):
        self.write_step("test_writer")
        self.assertRefuses(
            "outside the role's own copy", *self.edit(), role="", agent_type="tollgate:builder"
        )

    def test_with_no_step_file_a_subagent_has_no_copy(self):
        self.assertRefuses(
            "outside the role's own copy", *self.edit(), role="", agent_type="tollgate:builder"
        )

    def test_a_builder_that_writes_a_plan_may_write_plans_in_its_copy(self):
        self.write_step("builder", policy="planner")
        self.assertLets(
            *self.edit(".tollgate/plans/demo.md"), role="", agent_type="tollgate:builder"
        )
        self.write_step("builder")
        self.assertRefuses(
            "only the driver writes there",
            *self.edit(".tollgate/plans/demo.md"),
            role="",
            agent_type="tollgate:builder",
        )


class StartMarkTest(Env):
    """Your session starts a step's subagent: the hook marks when, for that step's key,
    so the try's time counts from then and not from when the step was asked."""

    def setUp(self):
        super().setUp()
        self.steps = {}
        for n, (lens, run) in enumerate(
            (("simplicity", "task-one"), ("readiness", "task-one"), ("readiness", "task-two"))
        ):
            found_key = f"{n}" * 64
            step = {
                "agent": "tollgate:reviewer",
                "role": "reviewer",
                "policy": "reviewer",
                "lens": lens,
                "copy": str(self.copy),
                "key": found_key,
                "log": "T-1",
                "task": run,
                "prompt": f"# Role: reviewer\n\n# Lens: {lens}\n\n{run}",
                "asked_at": 1000.0,
            }
            folder = state.path(str(self.project), "run", "steps") / run
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{found_key}.json").write_text(json.dumps(step))
            self.steps[found_key] = step

    def start(self, prompt, agent="tollgate:reviewer", agent_type=None):
        self.assertLets(
            "Agent",
            {"description": "review", "subagent_type": agent, "prompt": prompt},
            role="",
            agent_type=agent_type,
        )

    def marks(self):
        return {
            k: state.read_start(str(self.project), k)
            for k in self.steps
            if state.read_start(str(self.project), k) is not None
        }

    def test_the_line_next_prints_names_the_step(self):
        first = "0" * 64
        self.start(f"Your folder: {self.copy}\n\nanything\n\nTollgate step: {first}\n")
        self.assertEqual(list(self.marks()), [first])
        self.assertGreater(self.marks()[first], 1000.0)

    def test_the_whole_prompt_of_the_step_names_it(self):
        second = "1" * 64
        self.start(f"Your folder: {self.copy}\n\n{self.steps[second]['prompt']}")
        self.assertEqual(list(self.marks()), [second])

    def test_a_line_that_points_to_the_prompt_s_file_names_the_step(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        (folder / "prompt.md").write_text(f"{self.steps['2' * 64]['prompt']}\n")
        self.start(f"Your folder: {self.copy}\n\nRead your prompt in `{folder}/prompt.md`.")
        self.assertEqual(list(self.marks()), ["2" * 64])

    def test_a_call_that_names_no_step_or_two_marks_none(self):
        self.start("Review the plan.")
        self.start(f"Tollgate step: {'9' * 64}")
        self.start(f"Tollgate step: {'0' * 64}\nTollgate step: {'1' * 64}")
        self.assertEqual(self.marks(), {})

    def test_another_subagent_type_or_a_subagent_s_own_call_marks_none(self):
        line = f"Tollgate step: {'0' * 64}"
        self.start(line, agent="general-purpose")
        self.start(line, agent_type="tollgate:builder")
        self.start(line, agent_type="Explore")
        self.assertEqual(self.marks(), {})

    def test_a_second_start_keeps_the_first_mark(self):
        first = "0" * 64
        self.start(f"Tollgate step: {first}")
        mark = self.marks()[first]
        self.start(f"Tollgate step: {first}")
        self.assertEqual(self.marks()[first], mark)

    def test_a_mark_from_before_the_step_was_asked_again_is_replaced(self):
        first = "0" * 64
        state.mark_start(str(self.project), first, 10.0)
        self.start(f"Tollgate step: {first}")
        self.assertGreater(self.marks()[first], 1000.0)

    def test_a_mark_written_by_hand_does_not_verify(self):
        first = "0" * 64
        state.start_path(str(self.project), first).write_text(
            json.dumps({"key": first, "started_at": 5000.0, "mac": "0" * 64})
        )
        self.assertIsNone(state.read_start(str(self.project), first))


class StepsOfTwoTasksTest(Env):
    """Two tasks wait at once, each at a builder step in its own copy, one file a step
    under run/steps/<run>/."""

    def setUp(self):
        super().setUp()
        self.other = state.path(str(self.project), "builders", "T-2")
        self.other.mkdir()
        for run, key, copy in (("task-one", "k1", self.copy), ("task-two", "k2", self.other)):
            folder = state.path(str(self.project), "run", "steps") / run
            folder.mkdir(parents=True)
            (folder / f"{key}.json").write_text(
                json.dumps({"role": "builder", "policy": "builder", "copy": str(copy), "key": key})
            )

    def test_each_builder_edits_its_own_copy(self):
        for copy in (self.copy, self.other):
            with self.subTest(copy=copy.name):
                self.assertLets(
                    "Write",
                    {"file_path": str(copy / "app.py"), "content": "x"},
                    role="",
                    cwd=copy,
                    agent_type="tollgate:builder",
                )

    def test_a_path_in_no_waiting_copy_is_refused(self):
        self.assertRefuses(
            "outside the role's own copy",
            "Write",
            {"file_path": str(self.project / "app.py"), "content": "x"},
            role="",
            agent_type="tollgate:builder",
        )
        self.assertRefuses(
            "state folder",
            "Write",
            {"file_path": str(state.path(str(self.project), "locks", "x.json")), "content": "x"},
            role="",
            agent_type="tollgate:builder",
        )

    def test_a_step_of_another_role_gives_no_copy(self):
        self.assertRefuses(
            "outside the role's own copy",
            "Write",
            {"file_path": str(self.copy / "app.py"), "content": "x"},
            role="",
            agent_type="tollgate:test_writer",
        )


class CommandsWhileSeveralStepsWaitTest(Env):
    """Several steps wait at once, many of the same role, one in the older run/step.json.
    A builder runs commands that name paths in its own copy. The state folder has a space
    in its path, as ~/Library/Application Support has on macOS, and is named by a path
    that is not its real path, as /tmp is on macOS."""

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Not resolved: on macOS the temporary folder is a link into /private.
        spaced = Path(tmp.name) / "Application Support" / "tollgate"
        self.env = {**self.env, "TOLLGATE_STATE": str(spaced)}
        patch = mock.patch.dict(os.environ, self.env)
        patch.start()
        self.addCleanup(patch.stop)
        self.copies = {}
        for ticket in ("T-0", "T-1", "T-2", "T-3"):
            copy = state.path(str(self.project), "builders", ticket)
            (copy / ".tollgate" / "checks").mkdir(parents=True)
            (copy / "docs").mkdir()
            self.copies[ticket] = copy
        self.copy = self.copies["T-1"]
        state.path(str(self.project), "run", "step.json").write_text(
            json.dumps(
                {
                    "role": "builder",
                    "policy": "builder",
                    "copy": str(self.copies["T-0"]),
                    "key": "k0",
                }
            )
        )
        for run, key, role, ticket in (
            ("task-one", "k1", "builder", "T-1"),
            ("task-two", "k2", "builder", "T-2"),
            ("task-two", "k3", "analyst", "T-3"),
        ):
            folder = state.path(str(self.project), "run", "steps") / run
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{key}.json").write_text(
                json.dumps(
                    {"role": role, "policy": role, "copy": str(self.copies[ticket]), "key": key}
                )
            )

    def run_builder(self, command, cwd):
        return self.guard(
            "Bash", {"command": command}, role="", cwd=cwd, agent_type="tollgate:builder"
        )

    def test_a_builder_runs_a_relative_path_from_its_copy(self):
        for ticket in ("T-0", "T-1", "T-2"):
            with self.subTest(ticket=ticket):
                self.assertEqual(
                    self.run_builder(
                        "python3 .tollgate/checks/check_writing.py docs/LAYOUT.md",
                        self.copies[ticket],
                    ),
                    (0, ""),
                )

    def test_a_builder_runs_the_quoted_absolute_path_of_its_copy(self):
        for copy in (self.copies["T-1"], os.path.realpath(self.copies["T-1"])):
            for command in (
                f'python3 "{copy}/.tollgate/checks/check_writing.py" "{copy}/docs/LAYOUT.md"',
                f"cd '{copy}' && python3 .tollgate/checks/check_writing.py docs/LAYOUT.md",
            ):
                for cwd in (self.copies["T-1"], self.project):
                    with self.subTest(command=command, cwd=cwd):
                        self.assertEqual(self.run_builder(command, cwd), (0, ""))

    def test_a_role_cds_into_its_copy_from_the_project(self):
        """A subagent's Bash starts in the project, not in its copy."""
        for run, key, ticket in (("task-three", "k4", "T-4"), ("task-four", "k5", "T-5")):
            copy = state.path(str(self.project), "builders", ticket)
            copy.mkdir()
            self.copies[ticket] = copy
            folder = state.path(str(self.project), "run", "steps") / run
            folder.mkdir(parents=True)
            (folder / f"{key}.json").write_text(
                json.dumps(
                    {"role": "test_writer", "policy": "test_writer", "copy": str(copy), "key": key}
                )
            )
        for copy in (self.copies["T-4"], os.path.realpath(self.copies["T-4"])):
            for command in (f'cd "{copy}"', f'cd "{copy}" && ls tests && python3 -m pytest -q'):
                with self.subTest(command=command):
                    self.assertEqual(
                        self.guard(
                            "Bash",
                            {"command": command},
                            role="",
                            cwd=self.project,
                            agent_type="tollgate:test_writer",
                        ),
                        (0, ""),
                    )
        code, err = self.guard(
            "Bash",
            {"command": f'cd "{self.copies["T-1"]}" && ls'},
            role="",
            cwd=self.project,
            agent_type="tollgate:test_writer",
        )
        self.assertEqual(code, 2, err)
        self.assertIn("state folder", err)

    def test_a_builder_may_not_name_another_copy(self):
        own = self.copies["T-1"]
        for other in ("T-2", "T-3"):
            command = f'cat "{own}/docs/LAYOUT.md" "{self.copies[other]}/app.py"'
            with self.subTest(other=other):
                code, err = self.run_builder(command, own)
                self.assertEqual(code, 2, err)
                self.assertIn("state folder", err)
        code, err = self.run_builder(f'cat "{self.copies["T-3"]}/app.py"', self.project)
        self.assertEqual(code, 2, err)
        self.assertIn("state folder", err)


class DependencyCacheReadTest(Env):
    """A read-only role checks a library's source in a dependency cache, such as Go's
    module cache, or the copy's node_modules or .venv."""

    def test_a_reviewer_reads_the_module_cache_and_the_copy_s_dependencies(self):
        cache = Path(os.path.realpath(tempfile.mkdtemp()))
        self.addCleanup(lambda: __import__("shutil").rmtree(cache, ignore_errors=True))
        lib = cache / "example.com/lib@v1.0.0"
        lib.mkdir(parents=True)
        (lib / "lib.go").write_text("package lib\n")
        folder = state.path(str(self.project), "run", "steps") / "task-one"
        folder.mkdir(parents=True)
        (folder / "k.json").write_text(
            json.dumps(
                {"role": "reviewer", "policy": "reviewer", "copy": str(self.copy), "key": "k"}
            )
        )
        for tool, data in (
            ("Read", {"file_path": str(lib / "lib.go")}),
            ("Grep", {"pattern": "package", "path": str(cache)}),
            ("Glob", {"pattern": f"{cache}/**/*.go"}),
            ("Read", {"file_path": str(self.copy / "node_modules/x/index.js")}),
            ("Read", {"file_path": str(self.copy / ".venv/lib/x.py")}),
        ):
            with self.subTest(tool=tool, data=data):
                self.assertLets(tool, data, role="", agent_type="tollgate:reviewer")


class KeyAndStateReadTest(Env):
    """A role reads neither the key folder nor the state folder outside its copy."""

    def setUp(self):
        super().setUp()
        self.keys = state.key_dir()
        self.keys.mkdir(parents=True, exist_ok=True)
        (self.keys / "id_ed25519").write_text("secret")
        self.lock = state.path(str(self.project), "locks", "T-1.json")

    def test_a_role_cannot_read_the_key_folder_or_the_state_folder(self):
        for role in ("builder", "reviewer"):
            self.assertRefuses(
                "key folder", "Read", {"file_path": str(self.keys / "id_ed25519")}, role=role
            )
            self.assertRefuses("state folder", "Read", {"file_path": str(self.lock)}, role=role)
            self.assertRefuses(
                "key folder", "Grep", {"pattern": "x", "path": str(self.keys)}, role=role
            )
            self.assertRefuses(
                "state folder",
                "Glob",
                {"pattern": "*.json", "path": str(self.lock.parent)},
                role=role,
            )
            self.assertRefuses("key folder", "Glob", {"pattern": f"{self.keys}/*"}, role=role)

    def test_a_role_reads_its_own_copy(self):
        self.assertLets("Read", {"file_path": str(self.copy / "app.py")})
        self.assertLets("Grep", {"pattern": "x"})
        self.assertLets("Glob", {"pattern": "**/*.py", "path": str(self.copy)})

    def test_a_subagent_reads_the_copy_of_its_step(self):
        step = {"role": "reviewer", "policy": "reviewer", "copy": str(self.copy), "key": "k"}
        state.path(str(self.project), "run", "step.json").write_text(json.dumps(step))
        self.assertLets(
            "Read",
            {"file_path": str(self.copy / "app.py")},
            role="",
            agent_type="tollgate:reviewer",
        )
        self.assertRefuses(
            "state folder",
            "Read",
            {"file_path": str(state.path(str(self.project), "run", "step.json"))},
            role="",
            agent_type="tollgate:reviewer",
        )

    def test_a_role_s_command_may_not_name_the_key_or_the_state_folder(self):
        self.assertRefuses("key folder", "Bash", {"command": f"cat {self.keys}/id_ed25519"})
        self.assertRefuses("state folder", "Bash", {"command": f"cat {self.lock}"})
        self.assertRefuses(
            "key folder",
            "Bash",
            {"command": "cat ~/.config/tollgate/id_ed25519"}
            if str(self.keys).startswith(str(Path.home()))
            else {"command": f"ls {self.keys}"},
        )
        self.assertLets("Bash", {"command": f"cd {self.copy} && ls"})

    def test_a_role_may_not_run_a_tollgate_command_written_plainly(self):
        root = Path(GUARD).resolve().parent.parent
        for command in (
            "python3 -m driver.step answer --project . --key k --nonce n",
            'PYTHONPATH="/x" python3 -P -m setup.inbox --project . answer 1 approve',
            "python3 -m gate.store",
            "python3 -m setup.merge",
            "python3 -m driver.brainstorm --project . --brainstorm demo",
            f"python3 {root}/driver/step.py next --task demo",
        ):
            with self.subTest(command=command):
                self.assertRefuses("tollgate command", "Bash", {"command": command})
                self.assertRefuses(
                    "tollgate command",
                    "Bash",
                    {"command": command},
                    role="",
                    agent_type="tollgate:builder",
                )
        # Your own session runs them.
        self.assertLets("Bash", {"command": "python3 -m driver.step next --task demo"}, role="")

    def test_a_role_s_ordinary_commands_run(self):
        for command in (
            "cd src && make && cd ..",
            "pytest ../tests",
            "grep -rn driver.session src",
            "python3 -c 'from setup import x'",
            "python3 -m unittest",
            "ruff check gate/store.py",
            "git status && git log -1",
        ):
            with self.subTest(command=command):
                self.assertLets("Bash", {"command": command})

    def test_a_role_may_not_write_under_the_copy_s_git_folder(self):
        self.assertRefuses(
            ".git", "Write", {"file_path": str(self.copy / ".git/hooks/pre-commit"), "content": "x"}
        )
        for command in ("echo x > .git/hooks/pre-commit", f"cp evil {self.copy}/.git/config"):
            self.assertRefuses(".git", "Bash", {"command": command})
        self.assertLets("Bash", {"command": "git status && git log -1"})

    def test_a_relative_path_from_the_copy_into_the_state_folder_is_refused(self):
        for command in (
            "rm -rf ../../locks",
            "cat ../../run/step.json",
            f"cd {self.copy} && cat ../../run/step.json",
            "ls ../../locks/",
        ):
            with self.subTest(command=command):
                self.assertRefuses("state folder", "Bash", {"command": command})
        for command in ("cd .. && ls", "pytest ../tests", "cd src && make && cd .."):
            with self.subTest(command=command):
                self.assertLets("Bash", {"command": command})

    def test_reading_git_is_named_a_read_and_a_commit_message_is_not_a_command(self):
        code, err = self.guard("Bash", {"command": "cat .git/HEAD"})
        if code:
            self.assertIn("read", err)
        for command in (
            'git commit -m "text mentioning -m driver.step"',
            'git commit -m "fix the .git/ hooks note"',
        ):
            with self.subTest(command=command):
                self.assertLets("Bash", {"command": command})

    def test_your_own_session_may_still_read_the_state_folder(self):
        self.assertLets("Read", {"file_path": str(self.lock)}, role="")


class ReadOnlyTest(Env):
    def test_a_reviewer_reads(self):
        self.assertLets("Read", {"file_path": str(self.copy / "app.py")}, role="reviewer")

    def test_a_reviewer_and_the_advisor_edit_nothing_and_run_nothing(self):
        for role in ("reviewer", "advisor", "analyst"):
            self.assertRefuses(
                "reads only", "Edit", {"file_path": str(self.copy / "app.py")}, role=role
            )
            self.assertRefuses("reads only", "Bash", {"command": "ls"}, role=role)


class BashTest(Env):
    def test_ordinary_commands_run(self):
        for command in (
            "python3 run_tests.py",
            "git status && git diff main...HEAD",
            "git commit -m 'no -n here' -q",
            "git merge-base main HEAD",
            "echo push",
        ):
            self.assertLets("Bash", {"command": command})

    def test_a_push_is_refused(self):
        for command in (
            "git push origin HEAD:main",
            "cd x && git -C . push",
            "/usr/bin/git push",
            "true; git push -f",
        ):
            self.assertRefuses("no role pushes", "Bash", {"command": command})

    def test_a_merge_into_main_is_refused(self):
        self.assertRefuses(
            "only the store merges", "Bash", {"command": "git checkout main && git merge tg/T-1"}
        )
        self.assertRefuses(
            "only the store merges",
            "Bash",
            {"command": "git merge tg/T-1"},
            role="",
            cwd=self.project,
        )

    def test_a_merge_of_main_into_the_ticket_branch_is_refused_too(self):
        # The command names main, so the hook cannot tell the direction from the words.
        self.assertRefuses("only the store merges", "Bash", {"command": "git merge main"})

    def add_origin(self):
        subprocess.run(
            ["git", "-C", str(self.project), "remote", "add", "origin", str(self.project)],
            check=True,
        )

    def test_a_fast_forward_from_the_remote_main_is_a_sync(self):
        self.add_origin()
        for command in (
            "git merge --ff-only origin/main",
            "git merge --ff-only @{u}",
            "git checkout main && git merge --ff-only refs/remotes/origin/main",
        ):
            self.assertLets("Bash", {"command": command}, role="", cwd=self.project)

    def test_a_merge_that_is_not_a_sync_is_still_refused(self):
        self.add_origin()
        for command in (
            "git merge origin/main",  # it may create a merge commit
            "git merge --ff-only tg/T-1",  # a local branch, not the remote
            "git merge --ff-only fake/main",  # no remote has that name
            "git merge --ff-only origin/main tg/T-1",
        ):
            self.assertRefuses(
                "only the store merges", "Bash", {"command": command}, role="", cwd=self.project
            )

    def test_no_verify_is_refused(self):
        for command in ("git commit --no-verify -m x", "git commit -nm x", "git commit -n"):
            self.assertRefuses("skips the checks", "Bash", {"command": command})

    def test_changing_core_hookspath_is_refused(self):
        for command in (
            "git config core.hooksPath /dev/null",
            "git -c core.hooksPath=/x commit -m y",
            "git config --local CORE.HOOKSPATH x",
        ):
            self.assertRefuses("core.hooksPath", "Bash", {"command": command})

    def test_a_call_that_is_not_json_is_refused(self):
        done = subprocess.run(
            [sys.executable, GUARD], input="not json", capture_output=True, text=True, check=False
        )
        self.assertEqual(done.returncode, 2)
        self.assertIn("could not read", done.stderr)


class HooksJsonTest(unittest.TestCase):
    def test_the_plugin_runs_the_guard_before_edits_and_commands(self):
        hooks = json.loads(HOOKS_JSON.read_text())["hooks"]["PreToolUse"]
        self.assertEqual(
            hooks[0]["matcher"], "Edit|Write|MultiEdit|NotebookEdit|Bash|Read|Grep|Glob"
        )
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/hooks/guard.py", hooks[0]["hooks"][0]["command"])

    def test_the_plugin_runs_the_guard_when_your_session_starts_a_subagent(self):
        hooks = json.loads(HOOKS_JSON.read_text())["hooks"]["PreToolUse"]
        found = [h for h in hooks if h["matcher"] == "Agent|Task"]
        self.assertEqual(len(found), 1)
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/hooks/guard.py", found[0]["hooks"][0]["command"])


class PolicyTest(Env):
    """The settings file of each role. UNTESTED with Claude Code itself."""

    def rules(self, role):
        return policy.settings_for(role, str(self.copy), str(self.project))

    def test_the_builder_and_the_test_writer_edit_only_their_copy(self):
        for role in ("builder", "test_writer"):
            p = self.rules(role)["permissions"]
            self.assertIn(f"Edit(/{self.copy}/**)", p["allow"])
            self.assertIn("Bash", p["allow"])
            self.assertFalse(
                [
                    r
                    for r in p["allow"]
                    if r.startswith("Edit(") and not r.startswith(f"Edit(/{self.copy}")
                ]
            )

    def test_the_builder_may_not_edit_locked_files_tollgate_or_the_state(self):
        deny = self.rules("builder")["permissions"]["deny"]
        self.assertIn(f"Edit(/{self.copy}/tests/test_t1.py)", deny)
        self.assertIn(f"Edit(/{self.copy}/.tollgate/**)", deny)
        locks = state.state_dir(str(self.project)) / "locks"
        self.assertIn(f"Edit(/{locks}/**)", deny)
        self.assertIn(f"Read(/{self.env['TOLLGATE_KEYS']}/**)", deny)
        for command in (
            "git push",
            "git merge",
            "git commit --no-verify",
            "git config core.hooksPath",
        ):
            self.assertIn(f"Bash({command}:*)", deny)

    def test_the_test_writer_of_the_ticket_is_not_denied_its_locked_test(self):
        deny = self.rules("test_writer")["permissions"]["deny"]
        self.assertNotIn(f"Edit(/{self.copy}/tests/test_t1.py)", deny)
        self.assertIn(f"Edit(/{self.copy}/.tollgate/**)", deny)

    def test_the_planner_is_not_denied_a_locked_ticket(self):
        deny = self.rules("planner")["permissions"]["deny"]
        self.assertNotIn(f"Edit(/{self.copy}/.tollgate/tickets/T-1/ticket.md)", deny)
        self.assertIn(f"Edit(/{self.copy}/tests/test_t1.py)", deny)

    def test_a_planner_may_write_tickets_but_not_settings(self):
        deny = self.rules("planner")["permissions"]["deny"]
        self.assertNotIn(f"Edit(/{self.copy}/.tollgate/**)", deny)
        self.assertIn(f"Edit(/{self.copy}/.tollgate/settings.json)", deny)

    def test_a_reviewer_and_the_advisor_read_only(self):
        for role in ("reviewer", "advisor", "analyst"):
            p = self.rules(role)["permissions"]
            self.assertEqual(p["allow"], ["Read", "Grep", "Glob"])
            for tool in ("Edit", "Write", "Bash"):
                self.assertIn(tool, p["deny"])

    def test_a_builder_is_not_read_only(self):
        deny = self.rules("builder")["permissions"]["deny"]
        self.assertNotIn("Edit", deny)
        self.assertNotIn("Bash", deny)

    def test_the_sandbox_and_the_hook_are_on(self):
        rules = self.rules("builder")
        self.assertTrue(rules["sandbox"]["enabled"])
        self.assertFalse(rules["sandbox"]["allowUnsandboxedCommands"])
        command = rules["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertIn("--role builder", command)
        self.assertIn(str(self.copy), command)

    def test_an_unknown_role_has_no_settings(self):
        with self.assertRaises(ValueError):
            policy.settings_for("owner", str(self.copy), str(self.project))

    def test_the_file_is_written_outside_the_copy_only(self):
        out = state.path(str(self.project), "run", "T-1-builder.settings.json")
        policy.write("builder", str(self.copy), str(self.project), str(out))
        self.assertIn("permissions", json.loads(out.read_text()))
        with self.assertRaises(ValueError):
            policy.write("builder", str(self.copy), str(self.project), str(self.copy / "s.json"))


if __name__ == "__main__":
    unittest.main()
