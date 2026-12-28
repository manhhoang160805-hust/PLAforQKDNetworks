"""Đối chiếu luồng hai chiều ở bài 5 bằng các bản ghi của từng bên."""
from dataclasses import asdict
import json
import unittest
from unittest.mock import patch

import numpy as np

from core.lesson import bb84_example
from core.lesson_two_way import budget, check_both, message, two_way_session
from core.wegman_carter import WegmanCarterEngine


class TwoWayTests(unittest.TestCase):
    def setUp(self):
        self.log = bb84_example().public_record("A1", "B2", 1)
        self.material = np.random.default_rng(81).integers(0, 2, 768, dtype=np.uint8)

    def test_role_and_receipt(self):
        forward = json.loads(message(self.log))
        backward = json.loads(message(self.log, receipt_for="1a"*8))
        self.assertEqual((forward["src"], forward["dst"], forward["kind"]), ("A1", "B2", "record"))
        self.assertEqual((backward["src"], backward["dst"], backward["kind"]), ("B2", "A1", "accepted"))
        self.assertEqual(backward["first_tag"], "1a"*8)
        self.assertEqual(forward["transcript"], backward["transcript"])
        self.assertEqual(forward["transcript"], json.loads(self.log))

    def test_uses_two_local_copies_and_distinct_segments(self):
        views = []

        def observe(src, dst, tx, rx, *, delivered=True):
            views.append((src, dst))
            return True, "01"*8

        ka, kb = self.material, self.material.copy()
        with patch("core.lesson_two_way.check_record", side_effect=observe):
            check_both(ka, kb, self.log, self.log, self.log)
        self.assertEqual(len(views), 2)
        for i, (src, dst) in enumerate(((ka, kb), (kb, ka))):
            for actual, original in zip(views[i], (src, dst)):
                self.assertTrue(np.shares_memory(actual, original))
                np.testing.assert_array_equal(actual, original[i*381:(i+1)*381])
        self.assertFalse(np.shares_memory(views[0][0], views[1][1]))
        self.assertFalse(np.shares_memory(views[0][1], views[1][0]))

    def test_short_key_rejected_before_sending(self):
        for n in (384, 761):
            with self.assertRaises(ValueError):
                check_both(self.material, self.material[:n], self.log, self.log, self.log)
        exact = self.material[:762]
        self.assertTrue(check_both(exact, exact.copy(), self.log, self.log, self.log).both_checked_ok)

    def test_no_reply_if_bob_does_not_accept(self):
        for reply in ("ok", "lost", "wrong_session"):
            r = two_way_session(same_record=False, reply=reply)
            self.assertFalse(r.bob_ok)
            self.assertIsNone(r.alice_ok)
            self.assertIsNone(r.tag_ba)
            self.assertEqual(r.used_mask_bits, 64)
            self.assertFalse(r.both_checked_ok)

    def test_lost_reply_is_generated_but_not_checked(self):
        with patch.object(WegmanCarterEngine, "verify", autospec=True,
                          side_effect=WegmanCarterEngine.verify) as verify:
            r = two_way_session(reply="lost")
            self.assertEqual(verify.call_count, 1)
        self.assertTrue(r.bob_ok)
        self.assertIsNone(r.alice_ok)
        self.assertIsNotNone(r.tag_ba)
        self.assertFalse(r.both_checked_ok)
        self.assertEqual(r.used_mask_bits, 128)

    def test_wrong_local_record_on_reply_does_not_change_sent_tags(self):
        ref = two_way_session()
        r = two_way_session(reply="wrong_session")
        self.assertEqual(r.tag_ab, ref.tag_ab)
        self.assertEqual(r.tag_ba, ref.tag_ba)
        self.assertTrue(r.bob_ok)
        self.assertIs(r.alice_ok, False)
        self.assertFalse(r.both_checked_ok)
        self.assertEqual(r.used_mask_bits, 128)

    def test_two_tags_cover_only_public_input(self):
        ref = two_way_session(ber=.05)
        t = bb84_example(6)
        self.assertNotEqual(t.bits("A", t.rest), t.bits("B", t.rest))
        self.assertEqual(ref, two_way_session(ber=.05, trace=t))
        self.assertTrue(ref.both_checked_ok)
        self.assertEqual(set(asdict(ref)), {"tag_ab", "tag_ba", "alice_ok", "bob_ok"})

    def test_pair_cost_and_independent_error_model(self):
        d1, d2 = budget(1,.1), budget(2,.1)
        self.assertEqual((d1["cells"], d1["blocks"]), (6279, 91))
        self.assertEqual((d2["cells"], d2["blocks"]), (11523, 167))
        self.assertEqual((d2["allocated"], d2["required"]), (768, 762))
        self.assertAlmostEqual(d2["both_decode"], .30461716835)
        self.assertAlmostEqual(budget(2,.05)["both_decode"], .992709, places=6)

    def test_bad_settings(self):
        for scenario in (dict(reply="missing"), dict(link="L0"), dict(trial=0), dict(ber=-.05)):
            with self.assertRaises(ValueError):
                two_way_session(**scenario)
