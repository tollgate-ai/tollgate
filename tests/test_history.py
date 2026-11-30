"""Tests for what a log says: one replay of a ticket's events."""

import unittest

from driver import history


def ev(event, **fields):
    return {
        "at": "2026-11-21T10:00:00Z",
        "ticket": "shop-1",
        "task": "shop",
        "event": event,
        **fields,
    }


class ReplayTest(unittest.TestCase):
    def test_an_empty_log_is_not_started(self):
        t = history.replay([])
        self.assertEqual((t.state, t.attempts, t.best_score, t.ready), ("not started", 0, -1, ""))

    def test_the_best_attempt_and_the_last_failure(self):
        t = history.replay(
            [
                ev("frozen", commit="c0"),
                ev(
                    "try_failed",
                    attempt=1,
                    commit="c1",
                    score=60,
                    tier=2,
                    failed_key=[["tests"], []],
                ),
                ev(
                    "try_failed",
                    attempt=2,
                    commit="c2",
                    score=40,
                    tier=2,
                    failed_key=[[], ["t::a"]],
                ),
            ]
        )
        self.assertEqual((t.ticket, t.task, t.state), ("shop-1", "shop", "building"))
        self.assertEqual((t.attempts, t.best_score, t.best_commit), (2, 60, "c1"))
        self.assertEqual((t.frozen, t.tier, t.passed_commit), ("c0", 2, ""))

    def test_a_pass_then_a_ready_change(self):
        t = history.replay(
            [
                ev("frozen", commit="c0"),
                ev("try_passed", attempt=1, commit="c1", score=90),
                ev("ready", branch="tg/shop-1", commit="c1"),
            ]
        )
        self.assertEqual((t.state, t.passed_commit, t.ready), ("ready to merge", "c1", "c1"))

    def test_advisor_decisions(self):
        t = history.replay(
            [
                ev("advisor_decided", by="ai", decision="retry", hint="smaller"),
                ev("advisor_decided", by="person", decision="stronger", hint=""),
            ]
        )
        self.assertEqual((t.ai_decisions, t.stronger), (1, True))

    def test_the_reason_comes_from_the_last_stop(self):
        t = history.replay(
            [
                ev("parked", reason="too large"),
                ev("waiting_for_advisor", reason="the same checks failed", question=4),
            ]
        )
        self.assertEqual((t.state, t.reason), ("waits for a person", "the same checks failed"))

    def test_tests_reviewed_and_rejected(self):
        t = history.replay([ev("tests_rejected"), ev("tests_rejected"), ev("tests_reviewed")])
        self.assertEqual((t.rejections, t.tests_done, t.state), (2, True, "tests written"))


class ResumedTest(unittest.TestCase):
    def test_resumed_after_a_park_clears_it_with_the_hint(self):
        events = [
            ev("tests_rejected", findings=["a"]),
            ev("tests_rejected", findings=["b"]),
            ev("tests_rejected", findings=["c"]),
            ev("parked", reason="a person chose park"),
            ev("resumed", by="person", hint="test the seam directly"),
        ]
        t = history.replay(events)
        self.assertEqual((t.state, t.hint), ("resumed", "test the seam directly"))
        self.assertEqual((t.rejections, t.rejected, t.amend_wanted), (0, [], False))
        self.assertEqual(history.resumed_at(events), 4)

    def test_done_by_main_after_a_park_is_a_hand_merge_with_its_commit(self):
        events = [
            ev("frozen", commit="c0"),
            ev("try_failed", attempt=1, tier=4),
            ev("parked", reason="a locked test still blocks the build"),
            ev("done_by_main", by="person", commit="m" * 40, hint="merged by hand"),
        ]
        t = history.replay(events)
        self.assertEqual(
            (t.state, t.by_hand, t.reason, t.ready, t.tier),
            ("done by a hand merge", "m" * 40, "merged by hand", "", 4),
        )

    def test_an_amend_of_the_test_header_after_the_lock_writes_the_tests_again(self):
        events = [
            ev("frozen", commit="c0"),
            ev("ticket_amended", change="add adapts: a.go::TestA", tests_again=True),
        ]
        t = history.replay(events)
        self.assertEqual(
            (t.frozen, t.relock_from, t.relocks, t.tests_done, t.hint),
            ("", "c0", 1, False, "add adapts: a.go::TestA"),
        )
        self.assertIn("add adapts: a.go::TestA", t.rejected[0]["text"])

    def test_resumed_clears_a_request_to_amend(self):
        t = history.replay([ev("parked", decision="amend"), ev("resumed", hint="")])
        self.assertFalse(t.amend_wanted)

    def test_resumed_with_no_park_before_it_changes_nothing(self):
        events = [ev("frozen", commit="c0"), ev("try_failed", attempt=1), ev("resumed", hint="x")]
        t = history.replay(events)
        self.assertEqual((t.state, t.hint), ("building", ""))
        self.assertEqual(history.resumed_at(events), -1)
        # A park, then the ticket went on: a later resumed is not after a park.
        events = [ev("parked"), ev("started"), ev("resumed", hint="x")]
        self.assertEqual(history.resumed_at(events), -1)


class OpenQuestionTest(unittest.TestCase):
    def test_an_unanswered_question(self):
        events = [ev("waiting_for_advisor", question=4, reason="stuck")]
        self.assertEqual(history.open_question(events), {"question": 4, "reason": "stuck"})

    def test_a_question_a_person_answered(self):
        events = [
            ev("waiting_for_advisor", question=4, reason="stuck"),
            ev("advisor_decided", by="person", question=4, decision="retry"),
        ]
        self.assertIsNone(history.open_question(events))

    def test_no_question(self):
        self.assertIsNone(history.open_question([ev("waiting_for_advisor", by="ai")]))


class CostAndMinutesTest(unittest.TestCase):
    def test_cost_and_minutes(self):
        events = [
            dict(ev("a", cost_usd=0.5), at="2026-11-21T10:00:00Z"),
            dict(ev("b", cost_usd=None), at="2026-11-21T10:31:00Z"),
            dict(ev("c", cost_usd="0.25"), at="2026-11-21T10:44:00Z"),
        ]
        self.assertEqual((history.cost(events), history.minutes(events)), (0.75, 44))
        self.assertEqual((history.cost([]), history.minutes([])), (0, 0))


if __name__ == "__main__":
    unittest.main()
