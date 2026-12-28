"""Functional regressions, including branches which must not issue a second tag."""
from itertools import product
import json
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from config import PufConfig, WegmanCarterConfig
from core.cases import CASES, csv_bytes, matrix
from core.chip_study import repeat_reads, wilson95
from core.lesson import LINKS, bb84_example
from core.puf_fuzzy_extractor import OtpProtectedPufKdc, PufFuzzyExtractor, SiliconSramPuf
from core.session import Scenario, measure, run, SAMPLES
from core.wegman_carter import WegmanCarterEngine


class SessionTests(TestCase):
    def test_all_named_trials(self):
        self.assertEqual(len({e.name for e in CASES}), 20)
        rows = matrix()
        for row in rows:
            self.assertTrue(row["Đúng dự kiến"], row)
        self.assertEqual(len(csv_bytes(rows).decode("utf-8-sig").splitlines()), 21)

    def test_protocol_order(self):
        expected = {"ok": ("both", True, True, 128),
                    "first_lost": ("first_lost", None, None, 64),
                    "bob": ("bob", False, None, 64),
                    "lost": ("lost", True, None, 128),
                    "alice": ("alice", True, False, 128)}
        for link, path in product(LINKS, expected):
            r = run(Scenario(mode="psk", link=link, path=path))
            self.assertEqual((r.state, r.bob, r.alice, r.masks), expected[path])
            self.assertEqual(r.sent_bytes, 188)
            self.assertEqual(r.receipt_bytes, 221 if r.bob else 0)
        one = run(Scenario(mode="psk", directions=1, path="first_lost"))
        self.assertEqual((one.bob, one.alice, one.masks), (None, None, 64))

    def test_no_key_skips_measurement_and_mac(self):
        with patch("core.session.measure", side_effect=AssertionError), patch(
                "core.session.check_both", side_effect=AssertionError):
            result = run(Scenario(available=False))
            self.assertIsNone(result.trace)
            self.assertEqual(result.allocated, 0)

    def test_each_bit_against_all_samples(self):
        base = bb84_example()
        for i, sample in product(range(1, 9), SAMPLES):
            r = run(Scenario(flips=(i,), sample=sample, mode="psk"))
            self.assertEqual(r.qber, .5 if i in sample else 0.)
            self.assertEqual(r.same_bits, i in sample or i not in base.kept)
            self.assertTrue(r.bob and r.alice)
            public = json.loads(r.trace.public_record("A1", "B1", 1))
            self.assertEqual(public["positions"], list(sample))
            self.assertEqual(len(public["sample_B"]), 2)

    def test_random_records_and_sampling(self):
        for n in (1, 2, 10, 1000, 15000):
            s = Scenario(mode="psk", trial=47, n=n, error_pct=0)
            t = measure(s)
            self.assertEqual(t, measure(s))
            self.assertTrue(set(t.sample).isdisjoint(t.rest))
            self.assertEqual(set(t.sample) | set(t.rest), set(t.kept))
            r = run(s)
            if len(t.kept) >= 2:
                self.assertEqual(r.qber, 0)
                self.assertTrue(r.same_bits)
                self.assertTrue(r.alice)
            else:
                self.assertEqual(r.state, "no_sample")
                self.assertIsNone(r.qber)
                self.assertFalse(r.masks)
        self.assertEqual(measure(Scenario(n=500, ber_a=15)), measure(Scenario(n=500, path="lost")))

    def test_bad_inputs(self):
        for item in (dict(trial=0), dict(ber_b=51), dict(n=-1), dict(flips=(3, 3)),
                     dict(flips=(9,)), dict(directions=1, path="lost"), dict(mode="wrong"),
                     dict(mode="off", path="alice"), dict(n=2, flips=(8,)), dict(sample=(2, 4))):
            with self.assertRaises(ValueError):
                Scenario(**item)


class ComponentTests(TestCase):
    def test_toeplitz_equivalence(self):
        rng = np.random.default_rng(2026)
        for n, m in [(6, 3), (23, 12), (1104, 384), (6279, 384), (11523, 768)]:
            data = rng.integers(0, 2, n, dtype=np.uint8)
            seed = rng.integers(0, 2, m+n-1, dtype=np.uint8)
            # A direct reference dot product per row avoids a dense reference matrix.
            expected = [int(np.sum(seed[i:i+n] * data)) % 2 for i in reversed(range(m))]
            np.testing.assert_array_equal(PufFuzzyExtractor._toeplitz_extract(data, seed, m), expected)

    def test_chip_seed_and_bounds(self):
        for repeated, size in product((True, False), (384, 768)):
            stats = repeat_reads(0, 4, repeated, size)
            self.assertEqual(stats["Tỷ lệ khớp"], 1)
        self.assertEqual(repeat_reads(.05, 1)["Ô lệch lượt đầu"], 272)
        self.assertEqual(repeat_reads(.1, 1)["Ô lệch lượt đầu"], 585)
        self.assertEqual(wilson95(0, 20)[0], 0)
        self.assertGreater(wilson95(0, 20)[1], 0)
        self.assertLess(wilson95(20, 20)[0], 1)
        self.assertEqual(wilson95(20, 20)[1], 1)

    def test_shape_checks(self):
        rng = np.random.default_rng(17)
        fe = PufFuzzyExtractor(PufConfig())
        raw = np.zeros(fe.raw_bits_required, dtype=np.uint8)
        _, helper = fe.generate(raw, rng)
        with self.assertRaises(ValueError):
            fe.reproduce([0], helper)
        with self.assertRaises(ValueError):
            fe.generate(np.full(len(raw), 256))
        cfg = WegmanCarterConfig()
        engine = WegmanCarterEngine(cfg, np.zeros(317, dtype=np.uint8))
        mask = np.ones(64, dtype=np.uint8)
        tag = engine.sign(b"simulation", mask)
        self.assertTrue(engine.verify(b"simulation", tag, mask))
        self.assertFalse(engine.verify(b"simulation", tag.reshape(-1, 1), mask))
        with self.assertRaises(ValueError):
            engine.sign(b"simulation", np.zeros((64, 1)))

    def test_kdc_input_before_consumption(self):
        k = OtpProtectedPufKdc(PufConfig(), seed=20)
        a, b = SiliconSramPuf("A1", seed=1), SiliconSramPuf("B1", seed=2)
        k.enroll_node("A1", a, 1)
        k.enroll_node("B1", b, 1)
        with self.assertRaises(ValueError):
            k.enroll_node("A1", a, 1)
        for params in [("A1", a, "A1", a, 0, 0), ("A1", a, "B1", b, -1, 0)]:
            with self.assertRaises(ValueError):
                k.bootstrap_pairwise_auth_key(*params)
        _, _, ok, m = k.bootstrap_pairwise_auth_key("A1", a, "B1", b, 0, 0)
        self.assertTrue(ok)
        self.assertEqual(m["remaining_crps_a"], 0)
        with self.assertRaises(RuntimeError):
            k.bootstrap_pairwise_auth_key("A1", a, "B1", b, 0, 0)
