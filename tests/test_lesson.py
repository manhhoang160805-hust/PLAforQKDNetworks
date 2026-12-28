"""Kiểm thử các phép tính và ngữ nghĩa dùng trong bản học."""
import json
from unittest import TestCase
import numpy as np

from core.lesson import (LINKS, bb84_example, one_session, puf_reading, sketch_example,
                         verify_record)
from core.qkd_decoy_finite_key import compute_decoy_bb84_finite_key
from config import QkdDecoyConfig


class TestLesson(TestCase):
    def test_indices_start_at_one(self):
        view = bb84_example()
        self.assertEqual(view.kept, (1, 3, 4, 6, 8))
        self.assertEqual(view.sample, (3, 8))
        self.assertEqual(view.rest, (1, 4, 6))
        self.assertEqual(view.bits("A", view.rest), "110")
        self.assertEqual(view.bits("B", view.rest), "110")

    def test_error_can_be_outside_public_sample(self):
        self.assertEqual(bb84_example(3).qber, .5)
        t = bb84_example(6)
        self.assertEqual(t.qber, 0)
        self.assertEqual(t.bits("B", t.rest), "111")
        self.assertEqual(t.public_record("A1", "B1", 1),
                         bb84_example().public_record("A1", "B1", 1))

    def test_public_fields(self):
        message = json.loads(bb84_example().public_record("A1", "B1", 3))
        self.assertEqual(message["session"], 3)
        self.assertEqual(message["sample_A"], "10")
        self.assertEqual(message["sample_B"], "10")
        self.assertEqual(set(message), {"sender", "receiver", "session", "positions",
                                        "bases_A", "bases_B", "sample_A", "sample_B"})

    def test_check_uses_own_copy_at_receiver(self):
        k = np.random.default_rng(31).integers(0, 2, size=384, dtype=np.uint8)
        other = np.random.default_rng(14).integers(0, 2, size=384, dtype=np.uint8)
        self.assertTrue(verify_record(k, k.copy(), b"x", b"x"))
        self.assertFalse(verify_record(k, other, b"x", b"x"))
        with self.assertRaises(ValueError):
            verify_record(k[:380], k, b"x", b"x")

    def test_three_bit_example(self):
        self.assertEqual(sketch_example("100"), ("010", "110", "111", "101"))
        self.assertEqual(sketch_example("000")[-1], "010")
        self.assertEqual(sketch_example("101")[-1], "101")

    def test_noiseless_puf_and_error_model(self):
        for rep, expected in [(False, 1104), (True, 6279)]:
            x = puf_reading(0, rep)
            self.assertEqual(x["n"], expected)
            self.assertTrue(x["recovered"])
            self.assertEqual(x["changed"], 0)
        self.assertAlmostEqual(puf_reading(.05, True)["theory"], .0019918715)

    def test_every_pair_works_at_zero_ber(self):
        for link, (a, b) in LINKS.items():
            result = one_session("PUF", link, 0)
            self.assertEqual((result["a"], result["b"]), (a, b))
            self.assertTrue(result["verified"])
            self.assertTrue(result["matched"])

    def test_record_and_qber_are_different_questions(self):
        for method in ("PSK", "PUF"):
            no = one_session(method, ber=0, same_record=False)
            self.assertFalse(no["verified"])
            self.assertTrue(no["matched"])
            self.assertEqual(no["qber"], 0)
            yes = one_session(method, ber=0, trace=bb84_example(3))
            self.assertTrue(yes["verified"])
            self.assertEqual(yes["qber"], .5)

    def test_lesson_default_values(self):
        self.assertFalse(one_session("PUF", "L1", .15, 1)["verified"])
        for p, bits in ((.5, 189277), (.75, 401262), (.90, 14372)):
            self.assertEqual(compute_decoy_bb84_finite_key(
                20, 100_000_000, QkdDecoyConfig(p_x_basis=p)).net_secret_key_bits, bits)
        for n, bits in ((400, 0), (17_135_999, 0), (17_136_000, 1)):
            self.assertEqual(compute_decoy_bb84_finite_key(
                20, n, QkdDecoyConfig()).net_secret_key_bits, bits)
