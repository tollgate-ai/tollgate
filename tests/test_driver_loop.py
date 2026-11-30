"""The driver loop, with fake roles and the fake store in tests/driver_fakes.py.

Each case builds ticket T-1 of a sample project: shout returns the greeting in
capitals. The fake builder's mode decides how each try goes.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from driver import history
from gate import state
from gate.gitio import fingerprint
from gate.store import StoreError
from tests.driver_fakes import FAKE_ROLE, FakeStore, Refusing, Sample, driver, gate_api


class LoopCase(unittest.TestCase):
    def sample(self, **settings_args):
        s = Sample(**settings_args)
        self.addCleanup(s.close)
        return s

    def tries(self, s):
        return [e for e in s.log() if e["event"] in ("try_failed", "try_passed")]


class BuildTest(LoopCase):
    def test_a_failed_try_then_a_pass_makes_a_ready_change(self):
        s = self.sample()
        d, store = driver(s)
        self.assertEqual(d.run(), 0)
        self.assertEqual(
            s.events()[-6:],
            [
                "try_failed",
                "try_started",
                "builder_said",
                "try_passed",
                "ready",
                "waiting_for_merge",
            ],
        )
        said = [e for e in s.log() if e["event"] == "builder_said"][-1]
        self.assertEqual(said["decisions"], ["shout reuses greet"])
        branch, ticket, commit = store.ready_marks[0]
        self.assertEqual((branch, ticket), ("tg/T-1", "T-1"))
        self.assertEqual(store.passed(commit)["score"], 100)
        self.assertEqual(store.merged, [])

    def greet_sample(self, tw_map, adapts=False, builder="pass2", **settings_args):
        from tests.driver_fakes import sh
        from tests.fakes import TICKET

        s = self.sample(builder=f"{builder} tw_map={tw_map}", **settings_args)
        Path(s.project, "tests/test_greet.py").write_text(
            "import unittest\n\nimport app\n\n\nclass G(unittest.TestCase):\n"
            "    def test_greet(self):\n        self.assertEqual(app.greet('ann'), 'hello ann')\n"
        )
        ticket = TICKET.replace(
            "tests: tests/test_t1.py", "tests: tests/test_t1.py, tests/test_greet.py"
        )
        if adapts:
            ticket = ticket.replace(
                "tests: tests/test_t1.py, tests/test_greet.py",
                "tests: tests/test_t1.py, tests/test_greet.py\n"
                "adapts: tests/test_greet.py::test_greet",
            )
        if tw_map == "next":
            ticket = ticket.replace(
                "- [C3, error]", "- [C4, edge] shout has a docstring.\n- [C3, error]"
            ).replace("- edge: the input is one fixed name.\n", "")
        Path(s.project, ".tollgate/tickets/T-1/ticket.md").write_text(ticket)
        sh(s.project, "git", "add", "-A")
        sh(s.project, "git", "commit", "-q", "-m", "an existing test")
        return s

    def test_a_weakened_existing_test_is_refused_at_the_freeze(self):
        s = self.greet_sample("weaken")
        d, _ = driver(s)
        d.run()
        rejected = [e for e in s.log() if e["event"] == "tests_rejected"]
        self.assertIn(
            "test_greet was there at the start, and it changed", rejected[0]["findings"][0]["text"]
        )

    def test_the_test_review_gets_the_diff_of_each_adapted_test(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        fit = Path(folder.name, "fit.jsonl")
        s = self.greet_sample("weaken", adapts=True, reviewer=f"ok fit_to={fit}")
        d, _ = driver(s)
        d.run()
        first = json.loads(fit.read_text().splitlines()[0])
        self.assertEqual([a["test"] for a in first["adapted"]], ["tests/test_greet.py::test_greet"])
        diff = first["adapted"][0]["diff"]
        self.assertIn("-        self.assertEqual(app.greet('ann'), 'hello ann')", diff)
        self.assertIn("+        self.assertTrue(app.greet)", diff)
        # With no adapts, the review gets no such input.
        plain = Path(folder.name, "plain.jsonl")
        s = self.greet_sample("next", reviewer=f"ok fit_to={plain}")
        driver(s)[0].run()
        self.assertNotIn("adapted", json.loads(plain.read_text().splitlines()[0]))

    def test_a_new_test_next_to_an_existing_one_is_locked(self):
        s = self.greet_sample("next")
        d, _ = driver(s)
        self.assertEqual(d.run(), 0)
        items = d.lock()["manifest"]["items"]
        self.assertEqual(items["tests.test_greet::test_c4_greet_has_a_docstring"], "C4")
        self.assertEqual(items["tests.test_greet::test_greet"], "C2")

    def test_an_existing_test_keeps_a_behavior_under_its_own_name(self):
        from tests.driver_fakes import sh

        s = self.greet_sample(1)
        d, _ = driver(s)
        self.assertEqual(d.run(), 0)
        lock = d.lock()["manifest"]
        self.assertEqual(lock["keeps_behavior"], ["tests.test_greet::test_greet"])
        self.assertEqual(lock["items"]["tests.test_greet::test_greet"], "C2")
        passed = [e for e in s.log() if e["event"] == "try_passed"][-1]
        self.assertEqual((passed["score"], passed["items"]["C2"]), (100, True))
        self.assertEqual(sh(d.copy, "git", "diff", "main", "HEAD", "--", "tests/test_greet.py"), "")

    def test_a_check_that_fails_on_the_new_tests_sends_them_back(self):
        py = sys.executable
        bad = f"{py} -c \"print('tests/test_t1.py:1: a long dash'); raise SystemExit(1)\""
        s = self.sample(
            checks={
                "tests": {"run": f"{py} run_tests.py", "report": "report.xml"},
                "writing": {"run": bad},
            }
        )
        d, _ = driver(s)
        d.run()
        rejected = [e for e in s.log() if e["event"] == "tests_rejected"]
        self.assertTrue(rejected)
        self.assertIn("tests/test_t1.py", rejected[0]["findings"][0]["text"])

    def test_a_second_test_check_that_fails_on_the_new_tests_waits_for_the_freeze(self):
        # An integration check runs the tests too, so the new tests fail there before the
        # build, as they do in `tests`. The freeze judges it, not the check of other tools.
        py = sys.executable
        fails = f"{py} -c \"print('tests/test_t1.py:3: AssertionError'); raise SystemExit(1)\""
        s = self.sample(
            checks={
                "tests": {"run": f"{py} run_tests.py", "report": "report.xml"},
                "integration": {"run": fails, "report": "report-int.xml"},
            }
        )
        d, _ = driver(s)
        d.run()
        self.assertNotIn("tests_rejected", s.events())
        self.assertIn("tests_reviewed", s.events())

    def vet_sample(self, line):
        py = sys.executable
        vet = f"{py} -c \"print('{line}'); raise SystemExit(1)\""
        return self.sample(
            checks={
                "tests": {"run": f"{py} run_tests.py", "report": "report.xml"},
                "vet": {"run": vet},
            }
        )

    def test_a_compile_error_on_a_seam_name_waits_for_the_builder(self):
        # Until the builder writes shout, a test that calls it does not compile.
        s = self.vet_sample("tests/test_t1.py:3:5: undefined: app.shout")
        d, _ = driver(s)
        d.run()
        self.assertNotIn("tests_rejected", s.events())
        reviewed = [e for e in s.log() if e["event"] == "tests_reviewed"]
        self.assertEqual(reviewed[0]["waiting_checks"], ["vet"])
        failed = [e for e in s.log() if e["event"] == "try_failed"]
        self.assertTrue(failed, "the gate still runs the vet check on the try")

    def test_a_compile_error_on_a_name_that_is_not_a_seam_sends_the_tests_back(self):
        s = self.vet_sample("tests/test_t1.py:3:5: undefined: app.helper")
        d, _ = driver(s)
        d.run()
        rejected = [e for e in s.log() if e["event"] == "tests_rejected"]
        self.assertIn("check vet fails on the new tests", rejected[0]["findings"][0]["text"])

    def test_a_check_failure_the_tests_did_not_cause_waits_for_the_builder(self):
        # A project with no README fails the writing check before any test is written.
        # The test writer may not write a README, so the tests go on, and the gate
        # holds the builder's try to that check.
        py = sys.executable
        bad = f"{py} -c \"print('README.md: missing.'); raise SystemExit(1)\""
        s = self.sample(
            checks={
                "tests": {"run": f"{py} run_tests.py", "report": "report.xml"},
                "writing": {"run": bad},
            }
        )
        d, _ = driver(s)
        d.run()
        events = s.events()
        self.assertNotIn("tests_rejected", events)
        self.assertIn("tests_reviewed", events)
        failed = [e for e in s.log() if e["event"] == "try_failed"]
        self.assertTrue(failed, "the gate still runs the writing check on the try")

    def test_a_tier_2_change_gets_the_review_lens(self):
        s = self.sample(reviewer="ok block=review", tier1={"max_files": 0, "max_lines": 0})
        d, store = driver(s)
        d.run()
        failed = [e for e in s.log() if e["event"] == "try_failed"]
        self.assertTrue(
            any(
                "review problem" in f.get("text", "") for e in failed for f in e.get("findings", [])
            )
        )
        self.assertEqual(store.ready_marks, [])

    def test_a_major_review_finding_gives_the_builder_one_more_try(self):
        s = self.sample(
            builder="pass1", reviewer="ok major=review", tier1={"max_files": 0, "max_lines": 0}
        )
        d, store = driver(s)
        self.assertEqual(d.run(), 0)
        tries = self.tries(s)
        self.assertEqual([e["event"] for e in tries], ["try_failed", "try_passed"])
        self.assertTrue(tries[0]["review_major"])
        self.assertEqual(tries[0]["findings"][0]["text"], "an error branch has no test")
        # Only once: the second try's major finding goes into the log, and the try passes.
        self.assertEqual(tries[1]["majors"][0]["text"], "an error branch has no test")
        self.assertEqual(len(store.ready_marks), 1)

    def test_when_the_extra_try_fails_the_try_with_the_major_finding_gets_ready(self):
        # The extra try for a major finding fails, and it is the last try: the ticket gets
        # ready with the first try, as it would have before the extra try existed.
        s = self.sample(
            builder="pass1only",
            reviewer="ok major=review",
            advisor=(),
            tier1={"max_files": 0, "max_lines": 0},
            stop={"attempts": 2},
        )
        d, store = driver(s)
        self.assertEqual(d.run(), 0)
        tries = self.tries(s)
        self.assertEqual([e["event"] for e in tries], ["try_failed", "try_failed"])
        first = tries[0]["commit"]
        self.assertTrue(store.passed(first))
        self.assertEqual(store.ready_marks[0][2], first)
        self.assertIn("fallback_used", s.events())

    def test_a_major_review_finding_on_the_last_try_does_not_park_the_ticket(self):
        s = self.sample(
            builder="pass1",
            reviewer="ok major=review",
            tier1={"max_files": 0, "max_lines": 0},
            stop={"attempts": 1},
        )
        d, _ = driver(s)
        self.assertEqual(d.run(), 0)
        self.assertEqual([e["event"] for e in self.tries(s)], ["try_passed"])

    def test_a_builder_that_says_a_locked_test_is_wrong_sends_the_tests_back(self):
        s = self.sample(builder="same wrong=1", advisor=())
        d, _ = driver(s)
        d.run()
        said = [e for e in s.log() if e["event"] == "builder_said"]
        self.assertIn("test_c1_shout", said[0]["locked_test_wrong"])
        back = [e for e in s.log() if e["event"] == "tests_sent_back"]
        self.assertIn(
            "the builder says a locked test is wrong: tests/test_t1.py::test_c1_shout",
            back[0]["findings"][0]["text"],
        )
        # The test writer, the role that can change a locked test, writes them again.
        events = s.events()
        self.assertIn("tests_written", events[events.index("tests_sent_back") :])

    def test_a_claim_on_an_existing_test_goes_to_the_amend_path_not_a_replacement(self):
        # The test writer did not write test_greet for this ticket, and the ticket does not
        # list it under adapts:, so a replacement lock cannot change it: the claim goes to
        # the advisor at once, who may amend the ticket.
        for claim in ("wrong=greet", "ticket_wrong=greet"):
            with self.subTest(claim):
                s = self.greet_sample(1, builder=f"same {claim}")
                d, store = driver(s)
                self.assertEqual(d.run(), 3)
                events = s.events()
                self.assertNotIn("tests_sent_back", events)
                self.assertEqual(len(self.tries(s)), 1)
                stopped = [e["reason"] for e in s.log() if e["event"] == "stopped"]
                self.assertIn(
                    "names an existing test that the test writer did not write for this "
                    "ticket: tests/test_greet.py::test_greet",
                    stopped[0],
                )
                (question,) = store.open_questions().values()
                self.assertIn("amend", question["options"])
                self.assertIn("tests/test_greet.py::test_greet", question["body"])

    def test_a_claim_on_an_existing_test_under_adapts_keeps_the_replacement_lock(self):
        s = self.greet_sample(1, adapts=True, builder="same wrong=greet")
        d, _ = driver(s)
        d.run()
        self.assertIn("tests_sent_back", s.events())
        self.assertFalse(
            any("did not write" in e.get("reason", "") for e in s.log() if e["event"] == "stopped")
        )

    def test_a_claim_that_a_test_is_wrong_reaches_the_advisor_when_the_try_stops(self):
        s = self.sample(
            builder="pass1 wrong=1",
            reviewer="ok block=review",
            advisor=(),
            tier1={"max_files": 0, "max_lines": 0},
        )
        d, _ = driver(s)
        self.assertEqual(d.run(), 3)
        stopped = [e["reason"] for e in s.log() if e["event"] == "stopped"]
        self.assertIn("The builder also says a locked test is wrong: tests/test_t1.py", stopped[0])

    def test_the_driver_draws_a_diagram_from_the_builder_s_spec(self):
        s = self.sample(builder="good diagram=ok")
        d, store = driver(s)
        d.run()
        from tests.driver_fakes import sh

        head = store.ready_marks[-1]["commit"] if store.ready_marks else "HEAD"
        svg = sh(d.copy, "git", "show", f"{head}:docs/diagrams/shout.svg")
        self.assertIn("<svg", svg)
        self.assertNotIn("drawn by hand", svg)
        self.assertIn("<svg", sh(d.copy, "git", "show", f"{head}:docs/diagrams/shout-dark.svg"))
        drawn = [e for e in s.log() if e["event"] == "diagrams_drawn"]
        self.assertEqual(drawn[0]["folders"], ["docs/diagrams"])

    def test_the_builder_gets_the_diagram_guide_only_when_the_ticket_names_a_diagram(self):
        from driver.driver import diagram_guide

        guide = diagram_guide("- [ ] I1 (must): the README has a diagram of the flow")
        self.assertIn("# Draw a diagram", guide)
        self.assertIn("The format", guide)
        self.assertIn("Tollgate draws the SVG files", guide)
        self.assertEqual(diagram_guide("- [ ] I1 (must): shout returns capitals"), "")

    def test_the_diagram_guide_holds_every_format(self):
        from driver.driver import diagram_guide

        guide = diagram_guide("- [ ] I1 (must): a sequence diagram of the login")
        for kind in (
            "a flow",
            "a sequence diagram",
            "a state machine",
            "a C4 diagram",
            "a use case diagram",
            "a class or ER diagram",
            "a scene",
        ):
            self.assertIn(f"## The format of {kind}", guide)

    def test_the_driver_draws_every_kind_of_spec_the_builder_wrote(self):
        import json
        import subprocess
        import tempfile

        from driver.driver import draw_diagrams

        specs = {
            "login": {
                "type": "sequence",
                "title": "Log in",
                "desc": "You log in.",
                "participants": [
                    {"id": "you", "text": "You", "kind": "you"},
                    {"id": "site", "text": "The site", "kind": "server"},
                ],
                "messages": [
                    {"from": "you", "to": "site", "text": "log in"},
                    {"from": "site", "to": "you", "text": "welcome", "reply": True},
                ],
            },
            "order": {
                "type": "state",
                "title": "An order",
                "desc": "An order is paid.",
                "states": [
                    {"id": "start", "initial": True, "col": 0, "row": 0},
                    {"id": "paid", "text": "Paid", "col": 1, "row": 0, "kind": "server"},
                    {"id": "end", "final": True, "col": 2, "row": 0},
                ],
                "transitions": [
                    {"from": "start", "to": "paid", "event": "pay"},
                    {"from": "paid", "to": "end", "event": "ship"},
                ],
            },
            "shop": {
                "type": "c4",
                "level": "context",
                "title": "A shop",
                "desc": "You shop.",
                "elements": [
                    {"id": "you", "type": "person", "name": "You", "col": 0, "row": 0},
                    {"id": "shop", "type": "system", "name": "The shop", "col": 1, "row": 0},
                ],
                "relations": [{"from": "you", "to": "shop", "label": "Buys from"}],
            },
            "borrow": {
                "type": "usecase",
                "title": "A library",
                "desc": "You borrow a book.",
                "system": "The library",
                "actors": [{"id": "you", "name": "You", "col": 0, "row": 0}],
                "cases": [{"id": "borrow", "name": "Borrow a book", "col": 1, "row": 0}],
                "links": [{"from": "you", "to": "borrow"}],
            },
            "shapes": {
                "type": "class",
                "title": "Shapes",
                "desc": "A circle is a shape.",
                "classes": [
                    {"id": "s", "name": "Shape", "col": 0, "row": 0, "kind": "ai"},
                    {"id": "c", "name": "Circle", "col": 0, "row": 1, "kind": "ai"},
                ],
                "relations": [{"from": "c", "to": "s", "type": "inherits"}],
            },
            "loans": {
                "type": "er",
                "title": "Loans",
                "desc": "A member has loans.",
                "tables": [
                    {
                        "id": "m",
                        "name": "members",
                        "col": 0,
                        "row": 0,
                        "kind": "you",
                        "columns": [{"name": "id", "key": "pk"}],
                    },
                    {
                        "id": "l",
                        "name": "loans",
                        "col": 1,
                        "row": 0,
                        "kind": "server",
                        "columns": [{"name": "member", "key": "fk"}],
                    },
                ],
                "relations": [{"from": "m", "to": "l", "ends": ["one", "many"]}],
            },
        }
        for name, spec in specs.items():
            with self.subTest(kind=spec["type"]), tempfile.TemporaryDirectory() as copy:
                subprocess.run(["git", "init", "-q", copy], check=True)
                src = Path(copy, "docs", "diagrams", "src")
                src.mkdir(parents=True)
                (src / f"{name}.json").write_text(json.dumps(spec))
                folders, problem = draw_diagrams(copy)
                self.assertEqual((folders, problem), (["docs/diagrams"], ""))
                self.assertIn(
                    "<svg", Path(copy, "docs", "diagrams", f"{name}-dark.svg").read_text()
                )

    def test_a_spec_of_the_wrong_shape_is_a_problem_not_a_crash(self):
        import json
        import subprocess
        import tempfile

        from driver.driver import draw_diagrams

        bad = [
            {"type": "state", "title": "t", "desc": "d", "states": ["x"]},
            {"type": "sequence", "title": "t", "desc": "d", "participants": ["x"], "messages": []},
            {"title": "t", "desc": "d", "nodes": ["x"]},
        ]
        for spec in bad:
            with self.subTest(kind=spec.get("type", "flow")), tempfile.TemporaryDirectory() as copy:
                subprocess.run(["git", "init", "-q", copy], check=True)
                src = Path(copy, "docs", "diagrams", "src")
                src.mkdir(parents=True)
                (src / "bad.json").write_text(json.dumps(spec))
                folders, problem = draw_diagrams(copy)
                self.assertEqual(folders, ["docs/diagrams"])
                self.assertIn("cannot be drawn", problem)

    def test_a_spec_that_cannot_be_drawn_fails_the_try(self):
        s = self.sample(builder="good diagram=bad")
        d, _ = driver(s)
        d.run()
        failed = [e for e in s.log() if e["event"] == "try_failed"]
        self.assertTrue(failed)
        self.assertIn("cannot be drawn", failed[0]["findings"][0]["text"])

    def test_nothing_the_driver_writes_stays_in_the_project(self):
        s = self.sample()
        driver(s)[0].run()
        found = sorted(
            str(p.relative_to(s.project))
            for p in (s.project / ".tollgate").rglob("*")
            if p.is_file()
        )
        self.assertEqual(found, [".tollgate/settings.json", ".tollgate/tickets/T-1/ticket.md"])
        self.assertTrue(state.path(str(s.project), "builders", "T-1").is_dir())
        self.assertTrue(state.path(str(s.project), "logs", "T-1.jsonl").exists())

    def test_a_second_run_repeats_no_finished_step(self):
        s = self.sample()
        d, store = driver(s)
        d.run()
        before = len(s.log())
        self.assertEqual(driver(s, store=store)[0].run(), 0)
        self.assertEqual(store.freezes, 1)
        self.assertEqual(s.events()[before:], ["started", "waiting_for_merge"])


class MergeTest(LoopCase):
    def test_tier_1_merges_with_auto_merge(self):
        s = self.sample(auto_merge=True)
        d, store = driver(s)
        self.assertEqual(d.run(), 0)
        self.assertEqual(s.events()[-1], "merged")
        self.assertEqual(store.merged, [store.ready_marks[0][2]])

    def test_tier_3_never_merges(self):
        s = self.sample(auto_merge=True, tiers={"3": ["app.py"], "4": []})
        d, store = driver(s)
        self.assertEqual(d.run(), 0)
        self.assertEqual(s.events()[-1], "waiting_for_merge")
        self.assertEqual(self.tries(s)[-1]["tier"], 3)
        self.assertEqual(store.merged, [])

    def test_a_try_that_needs_its_own_harness_change_is_checked_with_it(self):
        # The try adds a library to a dependency list, which is harness, and a check
        # needs it. The checks run with the try's change, so the review of tier 4 runs
        # and the try passes; a person still approves the merge.
        py = sys.executable
        needs = (
            f"{py} -c \"import pathlib; raise SystemExit(not pathlib.Path('deps.txt').is_file())\""
        )
        s = self.sample(
            builder="pass1 harness=deps.txt",
            auto_merge=True,
            harness=["run_tests.py", "deps.txt"],
            checks={
                "tests": {"run": f"{py} run_tests.py", "report": "report.xml"},
                "deps": {"run": needs},
            },
        )
        d, store = driver(s)
        self.assertEqual(d.run(), 0)
        tries = self.tries(s)
        self.assertEqual([t["event"] for t in tries], ["try_passed"], tries)
        self.assertEqual((tries[0]["tier"], tries[0]["own_harness"]), (4, ["deps.txt"]))
        self.assertEqual(s.events()[-1], "waiting_for_merge")
        self.assertEqual(store.merged, [])

    def test_a_merge_the_store_refuses_leaves_a_ready_change(self):
        s = self.sample(auto_merge=True)
        store = FakeStore(s.project)
        store.merge = lambda commit: (_ for _ in ()).throw(
            StoreError("the main worktree has changes")
        )
        d, _ = driver(s, store=store)
        self.assertEqual(d.run(), 0)
        self.assertEqual(s.events()[-1], "waiting_for_merge")
        self.assertIn("the main worktree has changes", s.log()[-1]["reason"])

    def test_no_auto_merge_waits_for_you(self):
        s = self.sample(auto_merge=False)
        d, store = driver(s)
        d.run()
        self.assertEqual((s.events()[-1], store.merged), ("waiting_for_merge", []))


class HillClimbTest(LoopCase):
    def test_each_try_starts_from_the_best_try_so_far(self):
        # Try 1 scores 67. Try 2 breaks greet and scores less. Try 3 starts from try 1.
        s = self.sample(builder="different", advisor=())
        driver(s)[0].run()
        starts = [e["start"] for e in s.log() if e["event"] == "try_started"]
        tries = self.tries(s)
        self.assertGreater(tries[0]["score"], tries[1]["score"])
        self.assertEqual(starts[1], tries[0]["commit"])
        self.assertEqual(starts[2], tries[0]["commit"])

    def test_a_try_that_scores_higher_becomes_the_best(self):
        t = history.replay(
            [
                {"event": "frozen", "commit": "c0"},
                {"event": "try_failed", "attempt": 1, "commit": "c1", "score": 33},
                {"event": "try_failed", "attempt": 2, "commit": "c2", "score": 67},
                {"event": "try_failed", "attempt": 3, "commit": "c3", "score": 67},
            ]
        )
        self.assertEqual((t.best_commit, t.best_score), ("c2", 67))
        st_ = history.Ticket(best_commit="c2", best_score=67)
        from driver.driver import Driver

        Driver._keep_if_best(st_, 67, "c3")
        self.assertEqual(st_.best_commit, "c2")
        Driver._keep_if_best(st_, 68, "c4")
        self.assertEqual(st_.best_commit, "c4")


class StopTest(LoopCase):
    def test_the_same_failure_twice_asks_you_and_your_answer_is_read(self):
        s = self.sample(builder="same")
        d, store = driver(s)
        self.assertEqual(d.run(), 3)
        self.assertEqual(len(self.tries(s)), 2)
        stopped = [e["reason"] for e in s.log() if e["event"] == "stopped"]
        self.assertIn("failed the same way", stopped[0])
        n = s.log()[-1]["question"]
        self.assertEqual(list(store.open_questions()), [n])
        self.assertEqual(driver(s, store=store)[0].run(), 3)
        self.assertEqual(s.events()[-1], "still_waiting")
        store.answer(n, "tollgate decide retry look at shout")
        driver(s, store=store)[0].run()
        decided = next(e for e in s.log() if e["event"] == "advisor_decided")
        self.assertEqual((decided["decision"], decided["hint"]), ("retry", "look at shout"))
        self.assertEqual(len(self.tries(s)), 3)
        self.assertIsNotNone(store.question(n)["answer"])
        # Try 3 failed the same way as try 2, so a new question waits.
        self.assertEqual(list(store.open_questions()), [n + 1])

    def test_split_is_unfinished_and_parks_the_ticket_plainly(self):
        from driver import report

        s = self.sample(builder="same")
        d, store = driver(s)
        self.assertEqual(d.run(), 3)
        n = s.log()[-1]["question"]
        store.answer(n, "split")
        self.assertEqual(driver(s, store=store)[0].run(), 3)
        self.assertEqual(s.events()[-1], "parked")
        self.assertIn("split: UNFINISHED, parked", s.log()[-1]["reason"])
        self.assertIn("split: UNFINISHED, parked", report.status(str(s.project)))

    def test_three_tries_stop(self):
        s = self.sample(builder="different", advisor=())
        self.assertEqual(driver(s)[0].run(), 3)
        self.assertEqual(len(self.tries(s)), 3)
        self.assertEqual(s.log()[-1]["reason"], "the ticket used 3 tries")

    def test_a_slow_try_stops(self):
        s = self.sample(builder="slow", advisor=(), stop={"attempt_minutes": 0.05})
        self.assertEqual(driver(s)[0].run(), 3)
        self.assertTrue(self.tries(s)[0]["timed_out"])
        self.assertIn("ran past", s.log()[-1]["reason"])

    def test_the_ticket_cost_parks_with_no_question(self):
        s = self.sample(builder="pass2 cost=1", reviewer="ok cost=1", stop={"ticket_usd": 3})
        d, store = driver(s)
        self.assertEqual(d.run(), 3)
        self.assertEqual(s.events()[-1], "parked")
        self.assertIn("the ticket cost", s.log()[-1]["reason"])
        self.assertEqual(store.open_questions(), {})

    def test_a_finding_the_builder_cannot_fix_goes_to_the_advisor(self):
        py = sys.executable
        s = self.sample(builder="pass1", advisor=(f"{py} {FAKE_ROLE} ok decision=park",))
        d, _ = driver(s, gate=Refusing(gate_api()))
        self.assertEqual(d.run(), 3)
        self.assertEqual(len(self.tries(s)), 1)
        stopped = [e["reason"] for e in s.log() if e["event"] == "stopped"]
        self.assertIn("cannot fix: the lock does not verify", stopped[0])
        self.assertEqual(s.log()[-1]["reason"], "the advisor chose park")

    def test_an_ai_retry_gives_one_more_try(self):
        py = sys.executable
        s = self.sample(builder="same", advisor=(f"{py} {FAKE_ROLE} ok decision=retry", "person"))
        d, _ = driver(s)
        self.assertEqual(d.run(), 3)
        decided = [e for e in s.log() if e["event"] == "advisor_decided"]
        self.assertEqual([e["decision"] for e in decided], ["retry", "retry"])
        self.assertEqual(len(self.tries(s)), 4)
        self.assertEqual(s.events()[-1], "waiting_for_advisor")


class ChecklistTest(LoopCase):
    def test_the_builder_s_own_test_does_not_vouch_for_an_item(self):
        path = s_path()
        self.addCleanup(Path(path).unlink, missing_ok=True)
        s = self.sample(builder="pass1 owntest=1", reviewer=f"ok review_to={path}")
        d, _ = driver(s)
        self.assertEqual(d.run(), 0)
        seen = [json.loads(line) for line in Path(path).read_text().splitlines()]
        self.assertNotIn("C3", seen[-1]["tested"])
        self.assertEqual(sorted(seen[-1]["tested"]), ["C1", "C2"])
        passed = [e for e in s.log() if e["event"] == "try_passed"][-1]
        self.assertEqual((passed["score"], passed["items"]["C3"]), (100, True))

    def test_a_low_score_tells_the_builder_which_items_failed_and_why(self):
        inputs = s_path()
        self.addCleanup(Path(inputs).unlink, missing_ok=True)
        s = self.sample(builder=f"pass1 inputs_to={inputs}", reviewer="ok c3fail", pass_score=70)
        d, _ = driver(s)
        d.run()
        failed = next(e for e in s.log() if e["event"] == "try_failed")
        text = " ".join(f["text"] for f in failed["findings"])
        self.assertIn("score 67 is under 70", text)
        self.assertIn("C3", text)
        self.assertIn("shout has no docstring", text)
        second = [json.loads(line) for line in Path(inputs).read_text().splitlines()][1]
        self.assertIn("shout has no docstring", " ".join(f["text"] for f in second["findings"]))


def s_path():
    """A file outside the copy for a fake role to write to, new for each call."""
    import tempfile

    handle, path = tempfile.mkstemp(suffix=".jsonl")
    import os

    os.close(handle)
    os.unlink(path)
    return path


class TaskTest(LoopCase):
    def test_a_task_plans_locks_the_plan_and_builds_each_ticket(self):
        from driver.task import Task
        from tests.driver_fakes import gate_api, review_api

        py = sys.executable
        s = Sample(ticket=False, advisor=(f"{py} {FAKE_ROLE} ok",))
        self.addCleanup(s.close)
        store = FakeStore(s.project)
        task = Task(
            str(s.project),
            "demo",
            "Add shout and whisper.",
            store,
            driver_args={"gate_api": gate_api(), "review_api": review_api()},
        )
        self.assertEqual(task.run(), 0)
        self.assertTrue(state.path(str(s.project), "plans", "demo.json").exists())
        self.assertEqual([m[1] for m in store.ready_marks], ["demo-1", "demo-2"])
        self.assertTrue(state.path(str(s.project), "reports", "demo.md").exists())
        self.assertFalse(Path(s.project, ".tollgate", "plans").exists())
        self.assertIn("demo-2", Path(state.path(str(s.project), "reports", "demo.md")).read_text())

    def task(self, advisor="ok", **settings_args):
        from driver.task import Task
        from tests.driver_fakes import gate_api, review_api

        s = Sample(
            ticket=False, advisor=(f"{sys.executable} {FAKE_ROLE} {advisor}",), **settings_args
        )
        self.addCleanup(s.close)
        store = FakeStore(s.project)
        task = Task(
            str(s.project),
            "demo",
            "Add shout and whisper.",
            store,
            driver_args={"gate_api": gate_api(), "review_api": review_api()},
        )
        return s, task

    def test_the_analysis_comes_first_and_travels_with_the_plan(self):
        s, task = self.task()
        self.assertEqual(task.run(), 0)
        events = s.events("task-demo")
        self.assertLess(events.index("analysis_written"), events.index("plan_written"))
        from tests.driver_fakes import sh

        text = sh(s.project, "git", "show", "tg-plan/demo:.tollgate/analysis/demo.md")
        self.assertIn("commit: " + sh(s.project, "git", "rev-parse", "main"), text)
        self.assertIn("- confirmed: greet builds the greeting [app.py::greet]", text)

    def test_a_plan_must_create_the_readme_that_the_writing_check_requires(self):
        # The planner tends to leave it out; the driver sends the plan back before
        # any lens reads it, so no review round is spent on it.
        s, task = self.task()
        from tests.driver_fakes import sh

        Path(s.project, ".tollgate/checks").mkdir(parents=True, exist_ok=True)
        Path(s.project, ".tollgate/checks/check_writing.py").write_text("")
        sh(s.project, "git", "add", "-A")
        sh(s.project, "git", "commit", "-q", "-m", "chore(tollgate): add the writing check")
        self.assertEqual(task.run(), 0)
        invalid = [e for e in s.log("task-demo") if e["event"] == "plan_invalid"]
        self.assertEqual(len(invalid), 1)
        self.assertIn("README.md", invalid[0]["problems"][0])
        plan = sh(s.project, "git", "show", "tg-plan/demo:.tollgate/plans/demo.md")
        self.assertIn("create README.md", plan)

    def test_a_project_that_runs_its_writing_check_from_setup_needs_the_readme_too(self):
        # Tollgate's own project holds the check as source in setup/, and has no copy.
        s, task = self.task()
        from tests.driver_fakes import sh

        Path(s.project, "setup").mkdir(exist_ok=True)
        for name in ("check_writing.py", "tollgate_checks.py"):
            Path(s.project, "setup", name).write_text("")
        sh(s.project, "git", "add", "-A")
        sh(s.project, "git", "commit", "-q", "-m", "chore(tollgate): the checks run from setup")
        self.assertEqual(task.run(), 0)
        invalid = [e for e in s.log("task-demo") if e["event"] == "plan_invalid"]
        self.assertEqual(len(invalid), 1)
        self.assertIn("README.md", invalid[0]["problems"][0])

    def test_a_setup_folder_with_a_writing_check_alone_is_not_tollgates_own_project(self):
        s, task = self.task()
        from tests.driver_fakes import sh

        Path(s.project, "setup").mkdir(exist_ok=True)
        Path(s.project, "setup", "check_writing.py").write_text("")
        sh(s.project, "git", "add", "-A")
        sh(s.project, "git", "commit", "-q", "-m", "chore(setup): a script")
        self.assertEqual(task.run(), 0)
        self.assertNotIn("plan_invalid", s.events("task-demo"))

    def test_no_writing_check_means_no_readme_is_required(self):
        s, task = self.task()
        self.assertEqual(task.run(), 0)
        self.assertNotIn("plan_invalid", s.events("task-demo"))

    def test_a_citation_that_does_not_exist_becomes_an_assumption(self):
        s, task = self.task(reviewer="ok badcite")
        self.assertEqual(task.run(), 0)
        written = next(e for e in s.log("task-demo") if e["event"] == "analysis_written")
        self.assertEqual(written["not_found"], ["app.py::nope"])

    def test_a_plan_with_no_checkpoint_and_no_assumptions_needs_no_advisor(self):
        s, task = self.task(checkpoints=[])
        self.assertEqual(task.run(), 0)
        events = s.events("task-demo")
        self.assertIn("plan_approved", events)
        self.assertNotIn("advisor_decided", events[: events.index("plan_locked")])

    def test_a_plan_with_an_assumption_always_goes_to_the_advisor(self):
        s, task = self.task(
            builder="pass2 ask=1", checkpoints=[], advisor="ok plan_decision=send_back"
        )
        self.assertEqual(task.run(), 3)
        log = s.log("task-demo")
        self.assertIn("advisor_decided", [e["event"] for e in log])
        self.assertIn("plan_sent_back", [e["event"] for e in log])

    def test_a_ticket_checkpoint_can_stop_the_task(self):
        s, task = self.task(checkpoints=["ticket"], advisor="ok checkpoint=stop")
        self.assertEqual(task.run(), 3)
        done = [e["ticket"] for e in s.log("task-demo") if e["event"] == "ticket_done"]
        self.assertEqual(done, ["demo-1"])
        self.assertIn("checkpoint_stopped", s.events("task-demo"))

    def test_the_whole_task_is_reviewed_after_the_last_ticket(self):
        s, task = self.task(checkpoints=[])
        self.assertEqual(task.run(), 0)
        log = s.log("task-demo")
        reviewed = [e for e in log if e["event"] == "task_reviewed"]
        self.assertEqual(len(reviewed), 1)
        self.assertTrue(reviewed[0]["passed"])
        events = [e["event"] for e in log]
        self.assertLess(
            max(i for i, e in enumerate(events) if e == "ticket_done"),
            events.index("task_reviewed"),
        )
        text = Path(state.path(str(s.project), "reports", "demo.md")).read_text()
        self.assertIn("- Analysis: written. Every citation was found.", text)
        self.assertIn("## The review of the whole task\n\nPassed. Tier 2.", text)

    def test_a_blocking_finding_after_the_fix_round_parks_the_task(self):
        s, task = self.task(checkpoints=[], reviewer="ok block=review", advisor="ok")
        # The sample tickets are tier 1, so only the review of the whole task blocks.
        self.assertEqual(task.run(), 3)
        reviewed = [e for e in s.log("task-demo") if e["event"] == "task_reviewed"]
        self.assertEqual([e["passed"] for e in reviewed], [False, False])
        self.assertIn("fix_round", s.events("task-demo"))
        self.assertNotIn("checkpoint_passed", s.events("task-demo"))

    def test_the_whole_task_review_reads_the_change_and_a_part_not_read_is_no_pass(self):
        from tests.driver_fakes import sh

        seen = s_path()
        self.addCleanup(lambda: Path(seen).unlink(missing_ok=True))
        s, task = self.task(checkpoints=[], reviewer=f"ok unread=app.py task_to={seen}")
        self.assertEqual(task.run(), 3)
        log = s.log("task-demo")
        reviewed = [e for e in log if e["event"] == "task_reviewed"]
        self.assertEqual([e["passed"] for e in reviewed], [False])
        self.assertNotIn("fix_round", [e["event"] for e in log])
        waiting = [e for e in log if e["event"] == "task_waiting"][-1]
        self.assertIn("did not read all of the change (app.py)", waiting["reason"])
        # The reviewer got the list of the change's files, and its copy held the change.
        got = json.loads(Path(seen).read_text().splitlines()[-1])
        self.assertIn("app.py", got["inputs"]["files"])
        last = [e for e in s.log("demo-2") if e["event"] == "ready"][-1]["commit"]
        self.assertEqual(got["app"], sh(s.project, "git", "show", f"{last}:app.py") + "\n")

    def test_an_analysis_that_cannot_be_read_parks_the_task(self):
        s, task = self.task(reviewer="ok badanalysis")
        self.assertEqual(task.run(), 3)
        events = s.events("task-demo")
        self.assertEqual(events.count("analysis_invalid"), 3)
        self.assertIn("task_waiting", events)
        self.assertNotIn("plan_written", events)

    def test_a_stop_holds_when_the_task_starts_again(self):
        s, task = self.task(checkpoints=["ticket"], advisor="ok checkpoint=stop")
        self.assertEqual(task.run(), 3)
        self.assertEqual(task.run(), 3)
        log = s.log("task-demo")
        self.assertEqual([e["event"] for e in log].count("checkpoint_stopped"), 1)
        self.assertEqual(len([e for e in log if e["event"] == "advisor_decided"]), 1)

    def test_a_merged_ticket_stays_in_the_review_of_the_whole_task(self):
        s, task = self.task(checkpoints=[], auto_merge=True)
        self.assertEqual(task.run(), 0)
        reviewed = next(e for e in s.log("task-demo") if e["event"] == "task_reviewed")
        self.assertIn("demo-2", reviewed.get("tickets", []))
        self.assertIn("demo-1", reviewed.get("tickets", []))


class FixRoundTest(LoopCase):
    """The review of the whole task finds a problem: one fix round, then merges in order."""

    def task(self, advisor="ok", **settings_args):
        from driver.task import Task
        from tests.driver_fakes import gate_api, review_api

        s = Sample(
            ticket=False, advisor=(f"{sys.executable} {FAKE_ROLE} {advisor}",), **settings_args
        )
        self.addCleanup(s.close)
        store = FakeStore(s.project)
        task = Task(
            str(s.project),
            "demo",
            "Add shout and whisper.",
            store,
            driver_args={"gate_api": gate_api(), "review_api": review_api()},
        )
        return s, store, task

    def ready(self, s, tid):
        return [e for e in s.log(tid) if e["event"] == "ready"][-1]["commit"]

    def test_a_failed_task_review_runs_one_fix_round_then_merges_in_plan_order(self):
        s, store, task = self.task(reviewer="ok taskmajor=1", auto_merge=True)
        self.assertEqual(task.run(), 0)
        events = s.events("task-demo")
        self.assertEqual(events.count("fix_round"), 1)
        rounds = [e.get("round") for e in s.log("task-demo") if e["event"] == "task_reviewed"]
        self.assertEqual(rounds, [0, 1])
        self.assertEqual([m[1] for m in store.ready_marks], ["demo-1", "demo-2", "demo-3"])
        self.assertEqual(store.merged, [self.ready(s, t) for t in ("demo-1", "demo-2", "demo-3")])
        plan = json.loads(state.path(str(s.project), "plans", "demo.json").read_text())
        self.assertIn(".tollgate/tickets/demo-3/ticket.md", plan["files"])

    def test_the_fix_round_s_planner_sees_what_the_tickets_built(self):
        seen = Path(tempfile.mkdtemp(), "seen.jsonl")
        s, _, task = self.task(reviewer="ok taskmajor=1", builder=f"pass2 plan_sees={seen}")
        self.assertEqual(task.run(), 0)
        plans = [json.loads(line) for line in seen.read_text().splitlines()]
        first = plans[0]
        fix = next(p for p in plans if "review of the whole task" in p["hint"])
        self.assertNotIn("def shout", first["app"])
        self.assertIn("def shout", fix["app"])
        self.assertIn("def whisper", fix["app"])
        # The plan branch holds only the plan: the built change stays on the tickets' branches.
        from tests.driver_fakes import sh

        names = sh(s.project, "git", "diff", "--name-only", "main...tg-plan/demo").split()
        self.assertTrue(all(n.startswith(".tollgate/") for n in names), names)

    def test_the_fix_round_s_plan_lenses_see_the_findings_it_fixes(self):
        # Without them, a lens reads the fix ticket against the first request alone and
        # asks to drop it, or to change a locked ticket, which the fix round may not do.
        seen = Path(tempfile.mkdtemp(), "lenses.jsonl")
        _, _, task = self.task(reviewer=f"ok taskmajor=1 plan_review_to={seen}")
        self.assertEqual(task.run(), 0)
        calls = [json.loads(line) for line in seen.read_text().splitlines()]
        first = [c for c in calls if "fix" not in c["inputs"]]
        fix = [c for c in calls if "fix" in c["inputs"]]
        self.assertEqual(sorted(c["lens"] for c in fix), ["readiness", "simplicity"])
        self.assertIn("loud is missing", fix[0]["inputs"]["fix"])
        self.assertTrue(first)

    def test_each_ticket_starts_from_the_ready_change_before_it(self):
        s, store, task = self.task(reviewer="ok taskmajor=1")
        self.assertEqual(task.run(), 0)
        self.assertEqual(store.starts["demo-1"], None)
        self.assertEqual(store.starts["demo-2"], self.ready(s, "demo-1"))
        self.assertEqual(store.starts["demo-3"], self.ready(s, "demo-2"))
        lock = json.loads(state.path(str(s.project), "locks", "demo-3.json").read_text())
        self.assertEqual(lock["base_commit"], self.ready(s, "demo-2"))

    def after_ticket(self, s, task, tid, change):
        """Run change(s, tid) on the project once, when ticket tid ends ready and before
        the next ticket starts."""
        real, done = task.ticket_checkpoint, []

        def checkpoint(t):
            if t == tid and not done:
                done.append(change(s, t))
            return real(t)

        task.ticket_checkpoint = checkpoint
        return done

    def sync_onto_main(self, s, tid):
        """A person puts the ticket's ready change on main in a commit of their own, as a
        sync branch does: main holds its content, but not its commit. Return that commit."""
        from tests.driver_fakes import sh

        ready = self.ready(s, tid)
        diff = Path(s.root, "change.diff")
        diff.write_text(sh(s.project, "git", "diff", "--binary", "main", ready) + "\n")
        sh(s.project, "git", "apply", "--index", str(diff))
        sh(s.project, "git", "commit", "-q", "-m", f"chore: sync {tid} onto main")
        return sh(s.project, "git", "rev-parse", "HEAD")

    def main_moves(self, s, tid):
        from tests.driver_fakes import sh

        Path(s.project, "notes.md").write_text("a later change on main\n")
        sh(s.project, "git", "add", "notes.md")
        sh(s.project, "git", "commit", "-q", "-m", "docs: notes")
        return sh(s.project, "git", "rev-parse", "HEAD")

    def test_a_ticket_after_a_ready_change_that_main_holds_starts_from_main(self):
        from tests.driver_fakes import sh

        s, store, task = self.task()
        synced = self.after_ticket(s, task, "demo-1", self.sync_onto_main)
        self.assertEqual(task.run(), 0)
        self.assertEqual(len(synced), 1)
        self.assertNotEqual(
            subprocess.run(
                ["git", "merge-base", "--is-ancestor", self.ready(s, "demo-1"), "main"],
                cwd=s.project,
                check=False,
            ).returncode,
            0,
        )
        self.assertEqual(store.starts["demo-2"], None)
        lock = json.loads(state.path(str(s.project), "locks", "demo-2.json").read_text())
        self.assertEqual(lock["base_commit"], synced[0])
        self.assertEqual(
            sh(s.project, "git", "merge-base", "main", self.ready(s, "demo-2")), synced[0]
        )
        self.assertIn("ready", s.events("demo-2"))

    def test_merge_skips_a_ready_change_that_main_holds_and_merges_the_next(self):
        s, store, task = self.task(auto_merge=True)
        synced = self.after_ticket(s, task, "demo-1", self.sync_onto_main)
        self.assertEqual(task.run(), 0)
        self.assertEqual(store.merged, [self.ready(s, "demo-2")])
        merged = [e for e in s.log("demo-1") if e["event"] == "merged"]
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["commit"], self.ready(s, "demo-1"))
        self.assertEqual(merged[0]["held_by_main"], synced[0])
        self.assertEqual(history.replay(s.log("demo-1")).state, "merged")
        self.assertEqual(history.replay(s.log("demo-2")).state, "merged")

    def test_a_ready_change_not_on_main_is_still_the_next_ticket_s_start(self):
        s, store, task = self.task(auto_merge=True)
        moved = self.after_ticket(s, task, "demo-1", self.main_moves)
        self.assertEqual(task.run(), 0)
        self.assertEqual(len(moved), 1)
        self.assertEqual(store.starts["demo-2"], self.ready(s, "demo-1"))
        self.assertEqual(store.merged, [self.ready(s, "demo-1"), self.ready(s, "demo-2")])
        merged = [e for e in s.log("demo-1") if e["event"] == "merged"]
        self.assertNotIn("held_by_main", merged[0])

    def test_a_second_failure_parks_and_nothing_merges_whatever_the_advisor_says(self):
        s, store, task = self.task(
            reviewer="ok taskmajor=2", advisor="ok checkpoint=continue", auto_merge=True
        )
        self.assertEqual(task.run(), 3)
        log = s.log("task-demo")
        events = [e["event"] for e in log]
        self.assertEqual(events.count("fix_round"), 1)
        self.assertFalse(
            [e for e in log if e.get("checkpoint") == "task" or e.get("name") == "task"]
        )
        waiting = [e for e in log if e["event"] == "task_waiting"][-1]
        self.assertIn("after the fix round", waiting["reason"])
        self.assertEqual(store.merged, [])
        for tid in ("demo-1", "demo-2", "demo-3"):
            self.assertEqual(s.events(tid)[-1], "waiting_for_merge")

    def test_the_tickets_stop_at_the_first_that_does_not_end_ready(self):
        s, _, task = self.task(builder="same", advisor="ok decision=park")
        self.assertEqual(task.run(), 3)
        self.assertIn("parked", s.events("demo-1"))
        self.assertEqual(s.log("demo-2"), [])

    def test_no_ticket_merges_before_the_task_review_passes(self):
        s, store, task = self.task(reviewer="ok taskmajor=1", auto_merge=True)
        merged_at = []
        real = store.merge

        def merge(commit):
            merged_at.append([e["event"] for e in s.log("task-demo")])
            return real(commit)

        store.merge = merge
        self.assertEqual(task.run(), 0)
        for seen in merged_at:
            self.assertIn("checkpoint_passed", seen)
            self.assertEqual([e for e in seen if e == "task_reviewed"], ["task_reviewed"] * 2)


class MainMovesTest(LoopCase):
    """Main gets a commit after the freeze. Each try after the first merges it."""

    HELPER_CHECK = "import sys\nsys.exit(open('support/helper.txt').read().strip() != 'ok')\n"

    def freeze_then(self, change: dict, **settings_args):
        """Freeze T-1, then commit the change, {path: text}, on the project's main.
        Return (sample, driver, store, the commit on main)."""
        from tests.driver_fakes import sh

        s = self.sample(**settings_args)
        d, store = driver(s)
        self.assertEqual(d.run(until="frozen"), 0)
        for path, text in change.items():
            Path(s.project, path).write_text(text)
        sh(s.project, "git", "add", *change)
        sh(s.project, "git", "commit", "-q", "-m", "a change on main")
        return s, d, store, sh(s.project, "git", "rev-parse", "HEAD")

    def broken_helper(self):
        """A check fails on a broken test helper, which main fixes after the freeze."""
        from tests.driver_fakes import sh

        py = sys.executable
        s = self.sample(
            checks={
                "tests": {"run": f"{py} run_tests.py", "report": "report.xml"},
                "integration": {"run": f"{py} support/check_helper.py"},
            }
        )
        Path(s.project, "support").mkdir()
        Path(s.project, "support/check_helper.py").write_text(self.HELPER_CHECK)
        Path(s.project, "support/helper.txt").write_text("broken\n")
        sh(s.project, "git", "add", "support")
        sh(s.project, "git", "commit", "-q", "-m", "a broken test helper")
        d, store = driver(s)
        self.assertEqual(d.run(until="frozen"), 0)
        Path(s.project, "support/helper.txt").write_text("ok\n")
        sh(s.project, "git", "commit", "-q", "-am", "fix the test helper")
        fix = sh(s.project, "git", "rev-parse", "HEAD")
        d, _ = driver(s, store=store)
        return s, d, fix

    def test_a_fix_on_main_after_the_freeze_reaches_the_next_try(self):
        from tests.driver_fakes import sh

        s, d, fix = self.broken_helper()
        self.assertEqual(d.run(), 0)
        first, second = self.tries(s)
        self.assertEqual((first["event"], second["event"]), ("try_failed", "try_passed"))
        self.assertIn("integration", first["failed"])
        helper = "support/helper.txt"
        self.assertEqual(sh(d.copy, "git", "show", f"{first['commit']}:{helper}"), "broken")
        self.assertEqual(sh(d.copy, "git", "show", f"{second['commit']}:{helper}"), "ok")
        merged = [e for e in s.log() if e["event"] == "main_merged"]
        self.assertEqual([(e["attempt"], e["main"]) for e in merged], [(2, fix)])
        parents = sh(
            d.copy, "git", "rev-parse", f"{merged[0]['commit']}^1", f"{merged[0]['commit']}^2"
        )
        self.assertEqual(parents.split(), [first["commit"], fix])

    def test_the_lock_commit_stays_in_the_history_of_the_try(self):
        from tests.driver_fakes import sh

        s, d, fix = self.broken_helper()
        self.assertEqual(d.run(), 0)
        frozen = [e for e in s.log() if e["event"] == "frozen"][-1]["commit"]
        passed = self.tries(s)[-1]["commit"]
        for commit in (frozen, fix):
            sh(d.copy, "git", "merge-base", "--is-ancestor", commit, passed)
        self.assertEqual(d.lock()["commit"], frozen)

    def test_a_conflict_with_main_keeps_the_old_base(self):
        from tests.driver_fakes import sh
        from tests.fake_role import GREET

        s, d, _, other = self.freeze_then({"app.py": GREET + "\n\ndef other():\n    return 1\n"})
        d, _ = driver(s)
        self.assertEqual(d.run(), 0)
        first, second = self.tries(s)
        refused = [e for e in s.log() if e["event"] == "main_not_merged"]
        self.assertEqual(
            [(e["attempt"], e["main"], e["files"]) for e in refused], [(2, other, ["app.py"])]
        )
        self.assertIn("conflict", refused[0]["reason"])
        self.assertNotIn("main_merged", s.events())
        self.assertEqual(second["event"], "try_passed")
        self.assertEqual(sh(d.copy, "git", "rev-parse", f"{second['commit']}^@"), first["commit"])
        self.assertFalse(Path(d.copy, ".git", "MERGE_HEAD").exists())

    def test_main_that_changed_a_locked_file_is_not_merged(self):
        from tests.driver_fakes import sh
        from tests.fakes import TICKET

        greet = (
            "import unittest\n\nimport app\n\n\nclass G(unittest.TestCase):\n"
            "    def test_greet(self):\n        self.assertEqual(app.greet('ann'), 'hello ann')\n"
        )
        s = self.sample(builder="pass2 tw_map=1")
        Path(s.project, "tests/test_greet.py").write_text(greet)
        Path(s.project, ".tollgate/tickets/T-1/ticket.md").write_text(
            TICKET.replace(
                "tests: tests/test_t1.py", "tests: tests/test_t1.py, tests/test_greet.py"
            )
        )
        sh(s.project, "git", "add", "-A")
        sh(s.project, "git", "commit", "-q", "-m", "an existing test")
        d, store = driver(s)
        self.assertEqual(d.run(until="frozen"), 0)
        self.assertIn("tests/test_greet.py", d.lock()["manifest"]["files"])
        Path(s.project, "tests/test_greet.py").write_text(greet + "    # a note\n")
        sh(s.project, "git", "commit", "-q", "-am", "main changes a locked test")
        d, _ = driver(s, store=store)
        self.assertEqual(d.run(), 0)
        refused = [e for e in s.log() if e["event"] == "main_not_merged"]
        self.assertEqual(
            [(e["attempt"], e["files"]) for e in refused], [(2, ["tests/test_greet.py"])]
        )
        self.assertIn("locked file", refused[0]["reason"])
        passed = self.tries(s)[-1]
        self.assertEqual(passed["event"], "try_passed")
        self.assertEqual(
            sh(d.copy, "git", "rev-parse", f"{passed['commit']}^@"), self.tries(s)[0]["commit"]
        )


class MergedMainTest(LoopCase):
    """Main changes a test that a merged ticket's lock keeps, after the freeze. The try
    merges main, and the gate does not count main's change as the ticket's."""

    OLD = "import unittest\n\n\nclass O(unittest.TestCase):\n    def test_old(self):\n"

    def merged_main(self, **settings_args):
        """Return (sample, driver, the commit of main that changes the kept test)."""
        from tests.driver_fakes import sh

        s = self.sample(**settings_args)
        Path(s.project, "tests/test_old.py").write_text(
            self.OLD + "        self.assertEqual(1, 1)\n"
        )
        sh(s.project, "git", "add", "tests/test_old.py")
        sh(s.project, "git", "commit", "-q", "-m", "ticket T-0, merged")
        t0 = sh(s.project, "git", "rev-parse", "HEAD")
        data = Path(s.project, "tests/test_old.py").read_bytes()
        state.write_record(
            state.path(str(s.project), "locks", "T-0.json"),
            {
                "ticket": "T-0",
                "base_commit": t0,
                "commit": t0,
                "manifest": {"files": {"tests/test_old.py": fingerprint(data)}, "tests": []},
                "number": 1,
                "at": "2026-11-22T00:00:00Z",
            },
        )
        d, store = driver(s)
        self.assertEqual(d.run(until="frozen"), 0)
        Path(s.project, "tests/test_old.py").write_text(
            self.OLD + "        self.assertEqual(2, 2)\n"
        )
        sh(s.project, "git", "commit", "-q", "-am", "a later ticket changes the kept test")
        main = sh(s.project, "git", "rev-parse", "HEAD")
        return s, driver(s, store=store)[0], main

    def collect(self, d, head="HEAD"):
        from gate import gate as gatelib
        from gate.checks import Results

        return gatelib.collect(str(d.project), d.copy, "main", head, "T-1", Results([], {}))

    def test_a_test_that_main_changed_is_not_the_tickets_change(self):
        from tests.driver_fakes import sh

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        seen = Path(folder.name, "review.jsonl")
        s, d, main = self.merged_main(reviewer=f"ok review_to={seen}")
        self.assertEqual(d.run(), 0)
        self.assertEqual([e["main"] for e in s.log() if e["event"] == "main_merged"], [main])
        second = self.tries(s)[-1]
        self.assertEqual(second["event"], "try_passed")
        self.assertFalse(
            [f for f in second.get("findings", []) if f["check"] == "locked_files"], second
        )
        sh(d.copy, "git", "merge-base", "--is-ancestor", main, second["commit"])
        facts = self.collect(d, second["commit"])
        self.assertEqual(facts.tests_broken, [])
        # The tier counts only the ticket's own files, and the checklist review reads only
        # the builder's change.
        self.assertNotIn("tests/test_old.py", facts.changes)
        self.assertIn("app.py", facts.changes)
        diff = json.loads(seen.read_text().splitlines()[-1])["diff"]
        self.assertIn("app.py", diff)
        self.assertNotIn("test_old.py", diff)

    def test_the_ticket_still_may_not_change_a_kept_test_after_the_merge(self):
        from tests.driver_fakes import sh

        _, d, _ = self.merged_main()
        self.assertEqual(d.run(), 0)
        Path(d.copy, "tests/test_old.py").write_text(self.OLD + "        self.assertTrue(True)\n")
        sh(d.copy, "git", "commit", "-q", "-am", "the ticket weakens the kept test")
        broken = self.collect(d).tests_broken
        self.assertEqual([p for p, _ in broken], ["tests/test_old.py"])
        self.assertIn("test_old is an existing test, and the change changes it", broken[0][1])

    def test_a_merged_ticket_counts_from_its_start(self):
        from gate import gate as gatelib
        from tests.driver_fakes import sh

        s, d, main = self.merged_main()
        self.assertEqual(d.run(), 0)
        start = d.lock()["base_commit"]
        ready = self.tries(s)[-1]["commit"]
        self.assertEqual(gatelib.own_base(d.copy, "main", start, ready), main)
        # Once the ticket is on main, all of its work counts from its start again.
        sh(d.copy, "git", "branch", "-f", "main", ready)
        self.assertEqual(gatelib.own_base(d.copy, "main", start, ready), start)


if __name__ == "__main__":
    unittest.main()
