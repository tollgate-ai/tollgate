"""A claim that the locked ticket or plan is wrong, and the amend of the plan lock that
the advisor or a person may decide on it (driver/driver.py, driver/task.py)."""

import json
import unittest
from pathlib import Path

from driver import history, roles
from driver.driver import Driver, Parked
from driver.log import Log, read
from driver.task import MAX_AMENDS
from gate import settings as st
from gate import state
from gate.store import StoreError
from setup import inbox
from tests.test_plan_review import with_item
from tests.test_task_steps import TaskCase

CLAIM = {
    "what": "C1 tests app.loud_name, which is not in seams:",
    "evidence": "undefined: loud_name",
    "change": "add the seam app.loud_name",
}
SEAMS = "seams: app.shout\n"
AMENDED = "seams: app.shout, app.loud_name\n"


class Roles:
    """A caller for the ticket's driver: the test writer answers with `claim`, the
    reviewer rejects the tests with `finding`, and the advisor decides `decision`."""

    def __init__(self, claim=None, decision="park", hint="", finding=None, review="fail"):
        self.claim, self.decision, self.hint, self.review = claim, decision, hint, review
        self.finding = finding or {"level": "blocking", "text": "C1 has no direct test"}
        self.calls = []

    def __call__(self, call):
        self.calls.append((call.role, call.inputs))
        if call.role == "test_writer":
            data = {"tests": [{"item": "C1", "file": "tests/test_t1.py", "name": "test_c1_shout"}]}
            if self.review == "pass":
                # Each must-have item has a test, so nothing but the claim blocks.
                data["tests"].append({"item": "C2", "file": "tests/test_t1.py", "name": "test_c2"})
            if self.claim:
                data["ticket_wrong"] = self.claim
            return roles.Answer(data, 0, 0)
        if call.role == "reviewer":
            if self.review == "pass":
                return roles.Answer({"verdict": "pass", "findings": []}, 0, 0)
            return roles.Answer(
                {"verdict": "fail", "findings": [self.finding]},
                0,
                0,
            )
        if call.role == "advisor":
            return roles.Answer({"decision": self.decision, "hint": self.hint, "reason": "x"}, 0, 0)
        raise AssertionError(f"unexpected role {call.role}")

    def of(self, role):
        return [i for r, i in self.calls if r == role]


class AmendCase(TaskCase):
    def setUp(self):
        super().setUp()
        self.s.commit_settings(advisor=("ai-advisor",))
        self.task.settings = st.load_from_ref(str(self.s.project), "main")
        self.task.lock_plan()
        self.ticket = Path(self.task.copy, ".tollgate/tickets/demo-1/ticket.md")

    def driver(self, caller, text=None):
        return Driver(
            str(self.s.project),
            "demo-1",
            self.store,
            caller=caller,
            ticket_text=text or self.task.read_locked(".tollgate/tickets/demo-1/ticket.md"),
        )

    def ticket_events(self, name=None):
        found = self.s.log("demo-1")
        return [e for e in found if name is None or e["event"] == name]

    def plan_record(self):
        return json.loads(state.path(str(self.s.project), "plans", "demo.json").read_text())

    def amend_role(self, edit):
        def role(name, inputs, lens=None, command=None):
            self.planner_inputs = inputs
            assert (name, inputs["mode"]) == ("builder", "amend"), (name, inputs)
            edit()
            return roles.Answer({"ticket": str(self.ticket)}, 0, 0)

        return role

    def request(self):
        caller = Roles(claim=CLAIM, decision="amend", hint=CLAIM["change"])
        self.assertEqual(self.driver(caller).run(), 3)
        wanted = self.task.amend_wanted("demo-1")
        self.assertEqual(wanted["change"], "add the seam app.loud_name")
        return wanted


class ClaimTest(AmendCase):
    def test_a_claim_of_the_test_writer_reaches_the_advisor_at_once(self):
        caller = Roles(claim=CLAIM)
        self.assertEqual(self.driver(caller).run(), 3)
        # One round, not three: writing the tests again cannot fix the ticket.
        self.assertEqual(len(caller.of("test_writer")), 1)
        reason = caller.of("advisor")[0]["reason"]
        self.assertIn("The test writer also says the locked ticket or plan is wrong", reason)
        self.assertIn("add the seam app.loud_name", reason)
        self.assertEqual(self.ticket_events("tests_written")[0]["ticket_wrong"], CLAIM)

    def test_a_claim_of_the_test_writer_reaches_the_advisor_when_the_review_passes(self):
        # The review passes, but the claim says the ticket is wrong, such as must items
        # whose tests pass before the build: the freeze would refuse the tests, and the
        # test writer would be asked again before anyone saw the claim.
        caller = Roles(claim=CLAIM, review="pass")
        self.assertEqual(self.driver(caller).run(), 3)
        self.assertEqual(len(caller.of("test_writer")), 1)
        self.assertEqual(self.ticket_events("frozen"), [])
        reason = caller.of("advisor")[0]["reason"]
        self.assertIn("The test writer also says the locked ticket or plan is wrong", reason)
        self.assertIn("add the seam app.loud_name", reason)
        self.assertIn("tests_rejected", [e["event"] for e in self.ticket_events()])

    def test_a_test_review_that_finds_the_ticket_wrong_reaches_the_advisor_at_once(self):
        # The item's own text rules out the kind it is marked with, so no test of that
        # kind can meet it: writing the tests again cannot fix the ticket either.
        finding = {
            "level": "blocking",
            "about": "ticket",
            "text": "C1 is an integration item, but its text keeps the test in one module",
            "fix": "mark C1 happy",
        }
        caller = Roles(finding=finding)
        self.assertEqual(self.driver(caller).run(), 3)
        self.assertEqual(len(caller.of("test_writer")), 1)
        reason = caller.of("advisor")[0]["reason"]
        self.assertIn("The test reviewer says the locked ticket or plan is wrong", reason)
        self.assertIn("keeps the test in one module", reason)
        self.assertIn("mark C1 happy", reason)

    def test_a_builder_claim_goes_into_the_stop_reason(self):
        answer = roles.Answer({"ticket_wrong": CLAIM, "locked_test_wrong": "test_c1"}, 0, 0)
        said = Driver.claim(answer)
        self.assertIn("The builder also says a locked test is wrong: test_c1", said)
        self.assertIn("The builder also says the locked ticket or plan is wrong", said)
        self.assertEqual(Driver.claim(roles.Answer({}, 0, 0)), "")

    def test_with_no_claim_the_tests_are_rejected_three_times_as_before(self):
        caller = Roles()
        self.assertEqual(self.driver(caller).run(), 3)
        self.assertEqual(len(caller.of("test_writer")), 3)
        reason = caller.of("advisor")[0]["reason"]
        self.assertEqual(reason, "the tests were rejected 3 times")
        self.assertFalse(any("ticket_wrong" in e for e in self.ticket_events("tests_written")))
        self.assertFalse(self.task.amend_wanted("demo-1"))

    def test_a_refusal_keeps_the_lock(self):
        before = self.plan_record()
        caller = Roles(claim=CLAIM, decision="park")
        self.assertEqual(self.driver(caller).run(), 3)
        self.assertIsNone(self.task.amend_wanted("demo-1"))
        self.assertEqual(self.plan_record(), before)
        self.assertEqual(self.events("plan_amended"), [])


class AmendTest(AmendCase):
    def test_amend_changes_the_seams_and_locks_the_plan_again(self):
        wanted = self.request()
        before = self.plan_record()
        self.task.role = self.amend_role(
            lambda: self.ticket.write_text(self.ticket.read_text().replace(SEAMS, AMENDED))
        )
        self.task.amend_ticket("demo-1", wanted)
        self.assertEqual(self.planner_inputs["change"], "add the seam app.loud_name")
        self.assertIn("app.loud_name", self.planner_inputs["reason"])
        amended = self.events("plan_amended")[0]
        path = ".tollgate/tickets/demo-1/ticket.md"
        self.assertEqual(amended["old"], before["files"][path])
        self.assertEqual(amended["new"], self.plan_record()["files"][path])
        self.assertNotEqual(amended["old"], amended["new"])
        self.assertEqual(amended["reason"], wanted["reason"])
        self.assertEqual(self.store.amended, ["demo-1"])
        # The other ticket stays as the first lock had it.
        other = ".tollgate/tickets/demo-2/ticket.md"
        self.assertEqual(self.plan_record()["files"][other], before["files"][other])
        # The ticket is built from the new lock, and its driver takes the new ticket.
        text = self.task.read_locked(path)
        self.assertIn(AMENDED, text)
        self.assertIsNone(self.task.amend_wanted("demo-1"))
        t = history.replay(self.s.log("demo-1"))
        self.assertEqual(
            (t.amending, t.rejections, t.hint), (True, 0, "add the seam app.loud_name")
        )
        caller = Roles(decision="park")
        self.driver(caller, text).run()
        first = caller.of("test_writer")[0]
        self.assertIn(AMENDED, first["ticket"])
        self.assertEqual(first["hint"], "add the seam app.loud_name")
        copy = Path(state.path(str(self.s.project), "builders", "demo-1"), path)
        self.assertIn(AMENDED, copy.read_text())
        self.assertEqual(len(self.ticket_events("amend_applied")), 1)

    def test_the_planner_gets_the_locked_plan_when_the_copy_has_its_edit(self):
        # In session mode the planner's step replays with its edits in the copy: the
        # inputs must be the same, or the step does not replay and asks again.
        wanted = self.request()
        plan = Path(self.task.copy, ".tollgate/plans/demo.md")
        locked = plan.read_text()
        plan.write_text(locked + "\nAn edit of the plan from the first pass.\n")
        self.task.role = self.amend_role(
            lambda: self.ticket.write_text(self.ticket.read_text().replace(SEAMS, AMENDED))
        )
        self.task.amend_ticket("demo-1", wanted)
        self.assertEqual(self.planner_inputs["plan"], locked)

    def test_an_amend_that_changes_another_ticket_is_refused_and_the_lock_stays(self):
        wanted = self.request()
        before = self.plan_record()
        other = Path(self.task.copy, ".tollgate/tickets/demo-2/ticket.md")
        locked = other.read_text()

        def edit():
            self.ticket.write_text(self.ticket.read_text().replace(SEAMS, AMENDED))
            other.write_text(locked.replace("There is no whisper.", "Changed."))

        self.task.role = self.amend_role(edit)
        with self.assertRaisesRegex(Parked, "changes only ticket demo-1 and the plan"):
            self.task.amend_ticket("demo-1", wanted)
        self.assertEqual(self.plan_record(), before)
        self.assertEqual(self.events("plan_amended"), [])
        self.assertEqual(other.read_text(), locked)

    def test_an_amend_of_the_test_header_asks_for_the_tests_again(self):
        # An existing test that the ticket did not list under adapts: the test writer may
        # change it only once the amend lists it, so the tests are written again.
        wanted = self.request()
        header = "tests: tests/test_t1.py\n"
        listed = "tests: tests/test_t1.py, tests/test_greet.py\nadapts: tests/test_greet.py::test_greet\n"
        self.task.role = self.amend_role(
            lambda: self.ticket.write_text(self.ticket.read_text().replace(header, listed))
        )
        self.task.amend_ticket("demo-1", wanted)
        self.assertTrue(self.ticket_events("ticket_amended")[-1]["tests_again"])
        # An amend that leaves the header's tests as they are does not.
        self.assertNotIn("tests_again", self.amend_seams()[-1])

    def amend_seams(self):
        log = str(state.path(str(self.s.project), "logs", "demo-1.jsonl"))
        with Log(log, ticket="demo-1", task="demo") as ticket_log:
            ticket_log.add("parked", decision="amend", change=CLAIM["change"], reason="x")
        self.task.role = self.amend_role(
            lambda: self.ticket.write_text(self.ticket.read_text().replace(SEAMS, AMENDED))
        )
        self.task.amend_ticket("demo-1", self.task.amend_wanted("demo-1"))
        return self.ticket_events("ticket_amended")

    def test_an_amend_after_the_lock_keeps_the_locked_tests(self):
        # A ticket whose tests are locked: the same tests are locked again with the new
        # ticket, as the one replacement lock, and the builder's code comes back after.
        log_path = str(state.path(str(self.s.project), "logs", "demo-1.jsonl"))
        with Log(log_path, ticket="demo-1", task="demo") as log:
            log.add("frozen", commit="a" * 40)
            log.add("ticket_amended", change="add the seam app.loud_name", old="x", new="y")
        t = history.replay(read(log_path))
        self.assertEqual(
            (t.frozen, t.relock_from, t.tests_done, t.relocks, t.amending),
            ("", "a" * 40, True, 1, True),
        )


class LockedKindsTest(AmendCase):
    """A task that locked its plan before the rules of item kinds: its locked tickets
    skip them at the amend, and the amended ticket gets them."""

    def setUp(self):
        super().setUp()
        other = Path(self.task.copy, ".tollgate/tickets/demo-2/ticket.md")
        other.write_text(with_item("boundary", "A long name is refused.", other.read_text()))
        self.task.lock_plan()  # the fake store applies no rule, as a lock of an older release

    def test_an_amend_of_another_ticket_locks(self):
        wanted = self.request()
        self.task.role = self.amend_role(
            lambda: self.ticket.write_text(self.ticket.read_text().replace(SEAMS, AMENDED))
        )
        self.task.amend_ticket("demo-1", wanted)
        self.assertEqual(self.store.amended, ["demo-1"])

    def test_the_amended_ticket_still_gets_the_rules(self):
        wanted = self.request()
        self.task.role = self.amend_role(
            lambda: self.ticket.write_text(
                with_item("boundary", "A long name.", self.ticket.read_text())
            )
        )
        with self.assertRaisesRegex(Parked, "ticket demo-1: C4 is a boundary item") as caught:
            self.task.amend_ticket("demo-1", wanted)
        self.assertNotIn("ticket demo-2:", str(caught.exception))
        self.assertEqual(self.store.amended, [])

    def test_with_no_readable_lock_every_ticket_gets_the_rules(self):
        state.path(str(self.s.project), "plans", "demo.json").write_text("not json")
        self.assertEqual(self.task.locked_tickets(), {})


class QuestionTest(AmendCase):
    def asked(self, d):
        d.settings = st.load_from_ref(str(self.s.project), "main")
        d.copy = roles.make_copy(str(self.s.project), "demo-1")
        d.log = Log(d.log_path, ticket="demo-1", task="demo")
        self.addCleanup(d.log.close)
        st_ = history.Ticket()
        with self.assertRaisesRegex(Parked, "asked in question"):
            d.ask_advisor(st_, "the tests were rejected 3 times", person_only=True)
        return st_

    def test_a_person_can_choose_amend_at_the_rejected_tests_question(self):
        d = self.driver(Roles())
        st_ = self.asked(d)
        n, q = next(iter(self.store.open_questions().items()))
        self.assertEqual(q["options"], ["retry", "stronger", "amend", "split", "park"])
        self.store.answer(n, "tollgate decide amend add the seam app.loud_name")
        with self.assertRaisesRegex(Parked, "the planner changes the ticket"):
            d.ask_advisor(st_, "the tests were rejected 3 times", person_only=True)
        self.assertEqual(self.task.amend_wanted("demo-1")["change"], "add the seam app.loud_name")

    def test_a_ticket_waits_for_its_amend_and_asks_no_new_question(self):
        # Amend was chosen, and the task has not changed the ticket yet. A second run of
        # the ticket must hand back to the task, not stop on the old count and ask again.
        d = self.driver(Roles())
        st_ = self.asked(d)
        n = next(iter(self.store.open_questions()))
        self.store.answer(n, "tollgate decide amend add the seam app.loud_name")
        with self.assertRaises(Parked):
            d.ask_advisor(st_, "the tests were rejected 3 times", person_only=True)
        d.log.close()
        log = str(Path(d.log_path))
        before = [e["event"] for e in read(log)]
        self.assertEqual(self.driver(Roles()).run(), 3)
        self.assertEqual(
            [e["event"] for e in read(log)][len(before) :].count("waiting_for_advisor"), 0
        )
        self.assertEqual(self.store.open_questions(), {})
        self.assertTrue(history.replay(read(log)).amend_wanted)

    def test_a_ticket_with_no_plan_has_no_amend_option(self):
        d = self.driver(
            Roles(),
            text=self.task.read_locked(".tollgate/tickets/demo-1/ticket.md").replace(
                "plan: demo\n", ""
            ),
        )
        self.assertNotIn("amend", d.options())

    def test_amend_with_no_change_parks_with_no_request(self):
        d = self.driver(Roles())
        st_ = self.asked(d)
        n = next(iter(self.store.open_questions()))
        self.store.answer(n, "tollgate decide amend")
        with self.assertRaisesRegex(Parked, "no change to make"):
            d.ask_advisor(st_, "x", person_only=True)
        self.assertIsNone(self.task.amend_wanted("demo-1"))


class AmendCapTest(AmendCase):
    """Past MAX_AMENDS, a person decides on the amend, never the AI advisor."""

    def at_the_cap(self):
        wanted = self.request()
        lock = self.events("plan_locked")[0]
        for _ in range(MAX_AMENDS):
            self.task.log.add(
                "plan_amended", ticket="demo-1", commit=lock["commit"], tickets=lock["tickets"]
            )
        self.task.role = self.amend_role(
            lambda: self.ticket.write_text(self.ticket.read_text().replace(SEAMS, AMENDED))
        )
        with self.assertRaisesRegex(Parked, "asked in question"):
            self.task.amend_ticket("demo-1", wanted)
        n, q = next(iter(self.store.open_questions().items()))
        return wanted, n, q

    def test_the_person_sees_the_change_and_chooses_amend_or_park(self):
        _, _, q = self.at_the_cap()
        self.assertEqual(q["options"], ["amend", "park"])
        self.assertIn("add the seam app.loud_name", q["body"])
        self.assertIn(f"was amended {MAX_AMENDS} times", q["body"])
        # The task's AI advisor is not asked: only the planner's amend role may run.
        self.assertEqual(self.events("advisor_decided"), [])

    def test_amend_applies_the_change_by_the_planner(self):
        wanted, n, _ = self.at_the_cap()
        self.store.answer(n, "tollgate decide amend")
        self.task.amend_ticket("demo-1", wanted)
        self.assertEqual(self.planner_inputs["change"], "add the seam app.loud_name")
        self.assertEqual(len(self.events("plan_amended")), MAX_AMENDS + 1)
        self.assertEqual(self.events("advisor_decided")[0]["by"], "person")
        self.assertEqual(len(self.events("amend_cap_passed")), 1)
        self.assertIsNone(self.task.amend_wanted("demo-1"))

    def test_a_replay_after_the_answer_asks_no_new_question(self):
        # In session mode the planner's step may pause and the amend runs again: the
        # person's answer still holds, so no new question is asked.
        wanted, n, _ = self.at_the_cap()
        self.store.answer(n, "tollgate decide amend")
        planner = self.task.role

        def pause(*args, **kwargs):
            raise RuntimeError("the planner waits for the session")

        self.task.role = pause
        with self.assertRaises(RuntimeError):
            self.task.amend_ticket("demo-1", wanted)
        self.task.role = planner
        self.task.amend_ticket("demo-1", wanted)
        self.assertEqual(self.store.open_questions(), {})
        self.assertEqual(len(self.events("waiting_for_advisor")), 1)
        self.assertEqual(len(self.events("plan_amended")), MAX_AMENDS + 1)

    def test_park_leaves_the_ticket_parked_with_no_request(self):
        wanted, n, _ = self.at_the_cap()
        self.store.answer(n, "tollgate decide park")
        with self.assertRaisesRegex(Parked, "a person chose park after 2 amends"):
            self.task.amend_ticket("demo-1", wanted)
        self.assertIsNone(self.task.amend_wanted("demo-1"))
        self.assertEqual(history.replay(self.s.log("demo-1")).state, "parked")
        self.assertEqual(len(self.events("plan_amended")), MAX_AMENDS)


class ResumeTest(AmendCase):
    """A person resumes a parked ticket with setup.inbox resume."""

    def parked(self):
        caller = Roles(decision="park")
        self.assertEqual(self.driver(caller).run(), 3)
        self.assertEqual(history.replay(self.ticket_events()).state, "parked")
        self.assertEqual(len(caller.of("test_writer")), 3)

    def test_a_resumed_ticket_goes_on_with_the_hint_and_a_new_count(self):
        self.parked()
        argv = ["--project", str(self.s.project), "resume", "demo-1", "test", "the", "seam"]
        self.assertEqual(inbox.main(argv), 0)
        resumed = self.ticket_events("resumed")[0]
        self.assertEqual((resumed["hint"], resumed["task"]), ("test the seam", "demo"))
        caller = Roles(decision="park")
        self.assertEqual(self.driver(caller).run(), 3)
        # The test writer writes the tests 3 times again, the first with the hint: the
        # rejections that parked the ticket count no more.
        written = caller.of("test_writer")
        self.assertEqual(len(written), 3)
        self.assertEqual(written[0]["hint"], "test the seam")

    def test_only_a_parked_ticket_can_be_resumed(self):
        with self.assertRaisesRegex(StoreError, "ticket demo-1 has no log"):
            inbox.resume(str(self.s.project), "demo-1")
        with Log(str(self.ticket_log()), ticket="demo-1", task="demo") as log:
            log.add("started")
        with self.assertRaisesRegex(StoreError, "not parked: its state is started"):
            inbox.resume(str(self.s.project), "demo-1")
        with self.assertRaisesRegex(StoreError, "not a valid ticket id"):
            inbox.resume(str(self.s.project), "../demo-1")

    def test_a_ticket_that_a_driver_runs_cannot_be_resumed(self):
        self.parked()
        with (
            Log(str(self.ticket_log()), ticket="demo-1", task="demo"),
            self.assertRaisesRegex(StoreError, "a driver runs ticket demo-1 now"),
        ):
            inbox.resume(str(self.s.project), "demo-1")
        self.assertEqual(self.ticket_events("resumed"), [])

    def ticket_log(self):
        return state.path(str(self.s.project), "logs", "demo-1.jsonl")


class DoneTest(AmendCase):
    """A person records with setup.inbox done that main holds a parked ticket's work, by
    a hand merge."""

    parked = ResumeTest.parked
    ticket_log = ResumeTest.ticket_log

    def hand_merge(self):
        from tests.driver_fakes import sh

        Path(self.s.project, "app.py").write_text("def shout(name):\n    return name.upper()\n")
        sh(self.s.project, "git", "commit", "-q", "-am", "feat: shout, merged by hand")
        return sh(self.s.project, "git", "rev-parse", "HEAD")

    def test_done_records_the_commit_and_the_hint_by_a_person(self):
        self.parked()
        commit = self.hand_merge()
        argv = ["--project", str(self.s.project), "done", "demo-1", commit[:10], "a", "sync"]
        self.assertEqual(inbox.main(argv), 0)
        found = self.ticket_events("done_by_main")[0]
        self.assertEqual(
            (found["by"], found["commit"], found["hint"], found["task"]),
            ("person", commit, "a sync", "demo"),
        )
        self.assertEqual(history.replay(self.ticket_events()).state, "done by a hand merge")
        # The driver takes it as merged: it builds nothing and asks no role.
        caller = Roles()
        self.assertEqual(self.driver(caller).run(), 0)
        self.assertEqual(caller.calls, [])
        self.assertEqual(self.ticket_events()[-1]["event"], "done_by_main")
        self.assertIsNone(self.task.start_after("demo-1", "f" * 40))

    def test_done_refuses_a_ticket_that_is_not_parked(self):
        commit = self.hand_merge()
        with self.assertRaisesRegex(StoreError, "ticket demo-1 has no log"):
            inbox.done(str(self.s.project), "demo-1", commit)
        with Log(str(self.ticket_log()), ticket="demo-1", task="demo") as log:
            log.add("started")
        with self.assertRaisesRegex(StoreError, "not parked: its state is started"):
            inbox.done(str(self.s.project), "demo-1", commit)
        with self.assertRaisesRegex(StoreError, "not a valid ticket id"):
            inbox.done(str(self.s.project), "../demo-1", commit)
        self.assertEqual(self.ticket_events("done_by_main"), [])

    def test_done_refuses_a_commit_that_is_not_on_main(self):
        from tests.driver_fakes import sh

        self.parked()
        sh(self.s.project, "git", "checkout", "-q", "-b", "side")
        side = self.hand_merge()
        sh(self.s.project, "git", "checkout", "-q", "main")
        with self.assertRaisesRegex(StoreError, "is not on main"):
            inbox.done(str(self.s.project), "demo-1", side)
        with self.assertRaisesRegex(StoreError, "names no commit"):
            inbox.done(str(self.s.project), "demo-1", "no-such-commit")
        argv = ["--project", str(self.s.project), "done", "demo-1", side]
        self.assertEqual(inbox.main(argv), 1)
        self.assertEqual(self.ticket_events("done_by_main"), [])

    def test_done_refuses_while_a_driver_runs_the_ticket(self):
        self.parked()
        commit = self.hand_merge()
        with (
            Log(str(self.ticket_log()), ticket="demo-1", task="demo"),
            self.assertRaisesRegex(StoreError, "a driver runs ticket demo-1 now"),
        ):
            inbox.done(str(self.s.project), "demo-1", commit)
        self.assertEqual(self.ticket_events("done_by_main"), [])


if __name__ == "__main__":
    unittest.main()
