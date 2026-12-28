"""Đối chiếu ba phép quan sát, lịch ghép cặp và dữ liệu cấp ban đầu."""
import math
from unittest import TestCase

from core.lesson import bb84_example, decoding_rates, one_session
from core.lesson_switch import NODES, switched_sessions


class SessionLessonTests(TestCase):
    def test_unsampled_bit_stays_private(self):
        for method in ("PSK", "PUF"):
            normal = one_session(method, ber=0)
            hidden = one_session(method, ber=0, trace=bb84_example(6))
            self.assertEqual(hidden["tx"], normal["tx"])
            self.assertEqual(hidden["tag_hex"], normal["tag_hex"])
            self.assertEqual(len(bytes.fromhex(hidden["tag_hex"])), 8)
            self.assertTrue(hidden["verified"])

    def test_difference_at_receiver_does_not_change_transmission(self):
        for method in ("PSK", "PUF"):
            tx = one_session(method, ber=0, link="L4", trial=12)
            rx = one_session(method, ber=0, link="L4", trial=12, same_record=False)
            for key in ("matched", "tx", "tag_hex", "qber"):
                self.assertEqual(tx[key], rx[key])
            self.assertNotEqual(tx["rx"], rx["rx"])
            self.assertTrue(tx["verified"])
            self.assertFalse(rx["verified"])

    def test_decoding_probabilities_from_block_tail(self):
        for ber in (0, .05, .10, .15):
            for rep, blocks in [(True, 91), (False, 48)]:
                error = (3*ber**2*(1-ber) + ber**3) if rep else ber
                tail = sum(math.comb(23, i)*error**i*(1-error)**(23-i)
                           for i in range(4, 24))
                one, both = decoding_rates(ber, rep)
                self.assertAlmostEqual(one, (1-tail)**blocks, places=10)
                self.assertAlmostEqual(both, (1-tail)**(2*blocks), places=10)
        with self.assertRaises(ValueError):
            decoding_rates(-0.1)


class SwitchLessonTests(TestCase):
    def test_bar_cross_bar(self):
        runs = switched_sessions(3)
        self.assertEqual([r.link for r in runs], ["L1", "L2", "L3", "L4", "L1", "L2"])
        self.assertEqual([r.b for r in runs if r.a == "A1"], ["B1", "B2", "B1"])
        for step in (1, 2, 3):
            self.assertCountEqual([n for r in runs if r.round_id == step
                                   for n in (r.a, r.b)], NODES)
        for node in NODES:
            codes = [r.challenge_a if r.a == node else r.challenge_b
                     for r in runs if node in (r.a, r.b)]
            self.assertNotIn(None, codes)
            self.assertEqual(len(set(codes)), 3)
        for r in runs:
            self.assertTrue(r.verified)
            self.assertEqual(r.before_a, 4-r.round_id)
            self.assertEqual(r.after_a, 3-r.round_id)
            self.assertEqual(r.after_b, 3-r.round_id)

    def test_no_material_is_not_bad_tag(self):
        for capacity in (1, 2):
            runs = switched_sessions(capacity)
            self.assertEqual([r.verified for r in runs],
                             [True]*(2*capacity) + [None]*(6-2*capacity))
            for r in runs[2*capacity:]:
                self.assertEqual((r.before_a, r.before_b, r.after_a, r.after_b), (0, 0, 0, 0))
                self.assertIsNone(r.challenge_a)
                self.assertIsNone(r.challenge_b)

    def test_wrong_session_only_on_l3_and_consumes_one_per_side(self):
        runs = switched_sessions(2, wrong_l3=True)
        self.assertEqual([r.verified for r in runs], [True, True, False, True, None, None])
        self.assertEqual((runs[2].after_a, runs[2].after_b), (0, 0))
        self.assertEqual(runs, switched_sessions(2, wrong_l3=True))

    def test_invalid_capacity(self):
        for capacity in (0, 4, False, 1.5):
            with self.assertRaises(ValueError):
                switched_sessions(capacity)
