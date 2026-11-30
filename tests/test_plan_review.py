"""Tests for the plan format, the plan lock, and the local review."""

import unittest

from gate import manifest as mf
from gate import plan as pl
from gate import plantag, review
from gate.gitio import fingerprint
from tests.helpers import TICKET, Repo, settings_text

PLAN = """---
id: retries
tickets: T-1
---
## Task
Retry failed deliveries.

## Design
Wrap the sender in a loop with a fixed wait.

## Files
modify src/retry.py

## Seams
POST /deliver

## Reuse
src/send.py: send, unchanged.

## Risks
- A wait that never ends: the loop stops after three tries.

## Assumptions
none

## Tickets
- T-1: retry a failed delivery up to three times.
"""


class PlanFormatTest(unittest.TestCase):
    def test_reads_a_plan(self):
        p = pl.parse(PLAN)
        self.assertEqual((p.id, p.tickets), ("retries", ["T-1"]))
        self.assertIn("loop", p.sections["Design"])

    def test_reads_a_bracketed_ticket_list_and_leading_blank_lines(self):
        p = pl.parse("\n\n" + PLAN.replace("tickets: T-1", "tickets: [T-1]"))
        self.assertEqual(p.tickets, ["T-1"])

    def test_refuses_a_plan_with_a_missing_section(self):
        with self.assertRaisesRegex(pl.PlanError, "Seams"):
            pl.parse(PLAN.replace("## Seams\nPOST /deliver\n", ""))

    def test_refuses_a_plan_with_no_reuse_risks_or_assumptions(self):
        for name in ("Reuse", "Risks", "Assumptions"):
            start = PLAN.index(f"## {name}")
            end = PLAN.index("## ", start + 3)
            with self.subTest(section=name), self.assertRaisesRegex(pl.PlanError, name):
                pl.parse(PLAN[:start] + PLAN[end:])

    def test_each_file_says_create_modify_or_delete(self):
        with self.assertRaisesRegex(pl.PlanError, "create, modify, or delete: src/retry.py"):
            pl.parse(PLAN.replace("modify src/retry.py", "src/retry.py"))
        plan = pl.parse(
            PLAN.replace("modify src/retry.py", "create src/retry.py\ndelete src/old.py")
        )
        self.assertEqual(plan.files, {"src/retry.py": "create", "src/old.py": "delete"})

    def test_none_means_no_assumptions(self):
        self.assertEqual(pl.parse(PLAN).assumptions, [])

    def test_each_assumption_ends_with_a_question_mark(self):
        asks = PLAN.replace(
            "## Assumptions\nnone",
            "## Assumptions\n- Is three tries enough?\n- Should a failure write to the log?",
        )
        self.assertEqual(
            pl.parse(asks).assumptions,
            ["Is three tries enough?", "Should a failure write to the log?"],
        )
        with self.assertRaisesRegex(
            pl.PlanError, "end with a question mark: Three tries is enough."
        ):
            pl.parse(
                PLAN.replace("## Assumptions\nnone", "## Assumptions\n- Three tries is enough.")
            )

    def test_refuses_a_ticket_the_tickets_section_does_not_describe(self):
        with self.assertRaisesRegex(pl.PlanError, "does not describe T-2"):
            pl.parse(PLAN.replace("tickets: T-1", "tickets: T-1, T-2"))

    def test_checks_that_each_ticket_names_the_plan(self):
        p = pl.parse(PLAN)
        self.assertEqual(
            pl.check_tickets(p, lambda path: TICKET.replace("plan: retries", "plan: other")),
            ["ticket T-1 names plan other, not retries"],
        )
        self.assertEqual(pl.check_tickets(p, lambda path: None), ["ticket T-1 has no file"])


def with_item(kind, text, ticket=TICKET):
    """The ticket with one more item, C4, of the kind, which Not covered then leaves out."""
    lines = [line for line in ticket.splitlines(keepends=True) if not line.startswith(f"- {kind}:")]
    out = "".join(lines)
    return out.replace("## Not covered", f"- [C4, {kind}] {text}\n\n## Not covered", 1)


class ItemKindsAtThePlanLockTest(unittest.TestCase):
    """The rules of an item's text that need no test, checked when the plan locks."""

    def problems(self, kind, text):
        return pl.check_tickets(pl.parse(PLAN), lambda path: with_item(kind, text))

    def test_a_boundary_item_names_its_limit(self):
        self.assertEqual(
            self.problems("boundary", "A long name is refused."),
            [
                (
                    "ticket T-1: C4 is a boundary item, so its text needs the limit it tests: a"
                    " number, or the limit's name, such as `MAX_SIZE` or the maximum length"
                )
            ],
        )
        for text in (
            "A name of 64 characters is kept, and one of 65 is refused.",
            "A name at the maximum length is kept, and a longer one is refused.",
            "A name of `name_limit` characters is kept.",
            "A name of MAX_NAME characters is kept, and one more is refused.",
            "An empty queue returns nothing, and a full one refuses the next job.",
            "A timestamp at midnight starts the new day.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.problems("boundary", text), [])

    def test_an_integration_item_does_not_run_only_on_fakes(self):
        for text in (
            "The store saves an order, tested only with mocks.",
            "The sweeper and the store work together, just on fakes.",
            "The import reads a file with no real disk under it.",
        ):
            with self.subTest(text=text):
                found = self.problems("integration", text)
                self.assertEqual(len(found), 1)
                self.assertIn("C4 is an integration item, but its text says", found[0])
        for text in (
            "The store saves an order in the real database, not only on mocks.",
            "The store saves an order in sqlite; only the clock is a fake.",
            "The import reads a real file from the disk.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.problems("integration", text), [])

    def test_a_keeps_behavior_item_may_name_a_new_test(self):
        # In a fix round, the test writer may write a new test that passes now.
        text = TICKET.replace(
            "- [C2, must, keeps behavior, regression] A delivery that succeeds at once is sent"
            " one time.",
            "- [C2, must, keeps behavior, regression] A delivery still succeeds at once.",
        )
        self.assertNotEqual(text, TICKET)
        self.assertEqual(pl.check_tickets(pl.parse(PLAN), lambda path: text), [])

    def test_a_ticket_that_the_previous_lock_holds_unchanged_skips_the_kind_rules(self):
        # A task that started before the rules relocks its plan: no role may change
        # the locked ticket, so the rules would park the task for good.
        text = with_item("boundary", "A long name is refused.")
        path = mf.ticket_path("T-1")
        locked = {path: fingerprint(text.encode())}
        self.assertEqual(pl.check_tickets(pl.parse(PLAN), lambda p: text, locked), [])
        # Every other check still holds for it.
        other = text.replace("plan: retries", "plan: other")
        self.assertEqual(
            pl.check_tickets(pl.parse(PLAN), lambda p: other, {path: fingerprint(other.encode())}),
            ["ticket T-1 names plan other, not retries"],
        )
        # A ticket that the lock changes, or that the old lock does not hold, is checked.
        for found in ({path: fingerprint(TICKET.encode())}, {}):
            with self.subTest(locked=found):
                self.assertEqual(len(pl.check_tickets(pl.parse(PLAN), lambda p: text, found)), 1)

    def test_the_locked_tickets_leave_out_the_amended_one_and_the_plan(self):
        record = {
            "files": {
                pl.plan_path("retries"): "sha256:p",
                mf.ticket_path("T-1"): "sha256:a",
                mf.ticket_path("T-2"): "sha256:b",
            }
        }
        self.assertEqual(
            pl.locked_tickets(record, amend="T-2"), {mf.ticket_path("T-1"): "sha256:a"}
        )
        self.assertEqual(pl.locked_tickets(None), {})

    def test_a_ticket_that_an_earlier_lock_holds_still_reads(self):
        # The rules hold at the plan lock only: the driver still reads such a ticket.
        from gate import tickets

        self.assertEqual(tickets.parse(with_item("boundary", "A long name.")).items[-1].id, "C4")


class PlanLockTest(unittest.TestCase):
    def test_builds_the_plan_lock(self):
        repo = Repo()
        self.addCleanup(repo.close)
        repo.write(pl.plan_path("retries"), PLAN)
        repo.write(mf.ticket_path("T-1"), TICKET)
        commit = repo.commit()
        body = plantag.record(str(repo.path), "retries", commit)
        self.assertEqual((body["task"], body["commit"]), ("retries", commit))
        self.assertEqual(
            sorted(body["files"]), sorted([mf.ticket_path("T-1"), pl.plan_path("retries")])
        )

    def test_refuses_a_plan_whose_ticket_file_is_missing(self):
        repo = Repo()
        self.addCleanup(repo.close)
        repo.write(pl.plan_path("retries"), PLAN)
        commit = repo.commit()
        with self.assertRaisesRegex(pl.PlanError, "T-1 has no file"):
            plantag.record(str(repo.path), "retries", commit)


DIFF = """diff --git a/src/auth/login.py b/src/auth/login.py
--- a/src/auth/login.py
+++ b/src/auth/login.py
@@ -10,3 +10,4 @@ def login(user):
     name = user.name
-    check(user)
+    if user.admin:
+        check(user)
     return name
"""


def finding(level, file, line, text="x"):
    return {"level": level, "file": file, "line": line, "text": text}


class LocalReviewTest(unittest.TestCase):
    def test_tier_1_passes_without_the_reviewer(self):
        def never(lens, inputs):
            raise AssertionError("the reviewer ran")

        passed, findings, text = review.review(1, TICKET, DIFF, never)
        self.assertEqual((passed, findings), (True, []))
        self.assertEqual(text, "Not needed for tier 1.")

    def test_each_tier_runs_its_lenses(self):
        for level, lenses in (
            (2, ["review"]),
            (3, ["review", "security"]),
            (4, ["review", "security"]),
        ):
            seen = []
            review.review(
                level,
                TICKET,
                DIFF,
                lambda lens, inputs, seen=seen: seen.append(lens) or {"verdict": "pass"},
            )
            with self.subTest(tier=level):
                self.assertEqual(seen, lenses)

    def test_tier_3_fails_on_a_blocking_finding_in_the_change(self):
        def fake(lens, inputs):
            self.assertEqual(inputs["diff"], DIFF)
            if lens == "security":
                return {
                    "verdict": "fail",
                    "findings": [
                        finding("blocking", "src/auth/login.py", 12, "the login check is skipped")
                    ],
                }
            return {"verdict": "pass", "findings": []}

        passed, findings, text = review.review(3, TICKET, DIFF, fake)
        self.assertFalse(passed)
        self.assertEqual(findings[0]["lens"], "security")
        self.assertIn("the login check is skipped", text)

    def test_a_finding_outside_the_change_is_dropped(self):
        found = [
            finding("blocking", "src/auth/login.py", 90),  # a line the change does not touch
            finding("blocking", "src/other.py", 1),  # a file the change does not touch
            {"level": "blocking", "text": "no place given"},
            finding("major", "src/auth/login.py", 11, "kept"),
        ]
        passed, findings, text = review.review(
            2, TICKET, DIFF, lambda lens, inputs: {"verdict": "fail", "findings": found}
        )
        self.assertTrue(passed, "every blocking finding pointed outside the change")
        self.assertEqual([f["text"] for f in findings], ["kept"])
        self.assertIn("dropped 3 finding(s) that point outside the change", text)

    def test_a_fail_verdict_with_no_blocking_finding_still_fails(self):
        passed, _, _ = review.review(4, TICKET, "d", lambda lens, i: {"verdict": "fail"})
        self.assertFalse(passed)

    def test_tier_3_passes_when_no_finding_blocks(self):
        passed, _, text = review.review(
            3,
            TICKET,
            DIFF,
            lambda lens, inputs: {
                "verdict": "pass",
                "findings": [finding("minor", "src/auth/login.py", 10)],
            },
        )
        self.assertTrue(passed)
        self.assertTrue(text.startswith("Passed. Tier 3."))

    def test_findings_come_worst_first(self):
        found = [
            finding("minor", "src/auth/login.py", 10, "small"),
            finding("blocking", "src/auth/login.py", 11, "bad"),
            finding("major", "src/auth/login.py", 12, "middle"),
        ]
        _, findings, _ = review.review(2, TICKET, DIFF, lambda lens, i: {"findings": found})
        self.assertEqual([f["text"] for f in findings], ["bad", "middle", "small"])

    def test_the_diff_is_the_change_from_main(self):
        repo = Repo()
        self.addCleanup(repo.close)
        repo.write(".tollgate/settings.json", settings_text())
        repo.commit("main")
        repo.git("checkout", "-q", "-b", "tg/T-1")
        repo.write("src/auth/login.py", "x = 1\n")
        repo.commit("change")
        self.assertIn("src/auth/login.py", review.diff(str(repo.path), "main", "HEAD"))


if __name__ == "__main__":
    unittest.main()
