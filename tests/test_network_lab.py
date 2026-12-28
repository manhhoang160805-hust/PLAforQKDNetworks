"""Functional checks for all topologies, result categories and inventory flows."""
import unittest
from unittest.mock import patch

from core.lesson_switch import ROUTES
from core.network_lab import EVENTS, net_yields, run_schedule, stock_timeline, summary


class ScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {case: run_schedule(3, case) for case in EVENTS}

    def test_reference_cases(self):
        self.assertEqual(set(self.runs), {"normal", "bit6", "bit3", "wrong_bob", "lost",
                                          "wrong_alice", "first_lost"})
        for case, sessions in self.runs.items():
            with self.subTest(event=case):
                result = summary(sessions)
                self.assertEqual(result["issued"], 6)
                self.assertEqual(result["confirmed"], 6 if case in {"normal", "bit6", "bit3"} else 5)
                self.assertEqual(result["equal"], 5 if case == "bit6" else 6)
                self.assertEqual(result["mask_bits"], 704 if case in {"wrong_bob", "first_lost"} else 768)
                self.assertEqual(result["issued_bits"], 6 * 768)
                l3 = sessions[2]
                self.assertIs(l3.bob_ok, {"wrong_bob": False, "first_lost": None}.get(case, True))
                expected = {"wrong_bob": None, "lost": None, "first_lost": None, "wrong_alice": False}
                self.assertIs(l3.alice_ok, expected.get(case, True))
                self.assertEqual(l3.qber, 0.5 if case == "bit3" else 0)
                self.assertTrue(l3.explanation)
                self.assertEqual(sessions[:2] + sessions[3:],
                                 self.runs["normal"][:2] + self.runs["normal"][3:])

    def test_single_enrollment_spent_on_failure(self):
        sessions = run_schedule(2, "wrong_bob")
        self.assertEqual([s.link for s in sessions], ["L1", "L2", "L3", "L4", "L1", "L2"])
        self.assertEqual([s.left_a for s in sessions], [1, 1, 0, 0, 0, 0])
        self.assertEqual([s.left_b for s in sessions], [1, 1, 0, 0, 0, 0])
        self.assertEqual(summary(sessions)["issued"], 4)
        self.assertFalse(sessions[2].bob_ok)
        self.assertTrue(sessions[3].confirmed)
        for s in sessions[-2:]:
            self.assertEqual(s.mask_bits, 0)
            self.assertIsNone(s.retained_equal)
            self.assertIsNone(s.qber)
            self.assertIsNone(s.bob_ok)
            self.assertIsNone(s.alice_ok)

    def test_skipped_sessions_do_not_count(self):
        for cap in (0, 1):
            totals = summary(run_schedule(cap, "bit6"))
            self.assertEqual(totals["issued"], 2 * cap)
            self.assertEqual(totals["confirmed"], 2 * cap)
            self.assertEqual(totals["equal"], 2 * cap)

    def test_repeatable(self):
        self.assertEqual(self.runs["normal"], run_schedule(3, "normal"))

    def test_invalid_schedule(self):
        for kwargs in (dict(capacity=-1), dict(capacity=True), dict(capacity=4),
                       dict(seed=-1), dict(event="unexpected")):
            with self.assertRaises(ValueError):
                run_schedule(**kwargs)


class StockTests(unittest.TestCase):
    def test_bit_conservation_and_only_two_links_fill(self):
        for policy in ("alternate", "reserve"):
            rows = stock_timeline(policy=policy, steps=8, initial=70000)
            self.assertEqual(len(rows), 32)
            filled = net_yields(50_000_000)
            balances = dict.fromkeys(filled, 70000)
            for r in rows:
                self.assertEqual(r.before, balances[r.link])
                self.assertEqual(r.added, filled[r.link] if r.link in ROUTES[r.mode] else 0)
                self.assertEqual(r.delivered + r.missing, r.demand)
                self.assertEqual(r.before + r.added, r.after + r.delivered)
                self.assertGreaterEqual(min(r.after, r.delivered, r.missing), 0)
                balances[r.link] = r.after

    def test_empty_stock_and_no_demand(self):
        rows = stock_timeline(steps=2, initial=0, demand=5000, pulses=400)
        self.assertTrue(all((r.after, r.delivered, r.missing) == (0, 0, 5000) for r in rows))
        self.assertTrue(all(r.delivered == r.missing == 0 for r in stock_timeline(demand=0)))

    def test_reserve_policy_and_tie_break(self):
        with patch("core.network_lab.net_yields", return_value={"L1": 8, "L2": 8, "L3": 4, "L4": 2}):
            reserve = stock_timeline(steps=3, demand=0, policy="reserve")
            alternating = stock_timeline(steps=3, demand=0, policy="alternate")
            self.assertEqual([row.mode for row in reserve[::4]], ["BAR", "CROSS", "CROSS"])
            self.assertEqual([row.mode for row in alternating[::4]], ["BAR", "CROSS", "BAR"])

    def test_invalid_stock_inputs(self):
        for kwargs in (dict(steps=0), dict(initial=-1), dict(demand=1.2),
                       dict(policy="unknown"), dict(pulses=0)):
            with self.assertRaises(ValueError):
                stock_timeline(**kwargs)
