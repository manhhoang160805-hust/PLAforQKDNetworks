"""Kiểm tra bài thực hành OTDR với các sợi mô phỏng đã biết."""

import unittest

import numpy as np

from core.lesson_otdr import _weighted_score, lesson_otdr


class TestOtdrLesson(unittest.TestCase):
    def test_weighted_residual_and_offset(self):
        # Hai vị trí có phương sai 1 và 4. Độ lệch chung ước lượng là 1.
        diff = np.array([0.0, 5.0])
        variance = np.array([1.0, 4.0])
        self.assertAlmostEqual(_weighted_score(diff, variance), (1 + 16 / 4) / 2)
        self.assertAlmostEqual(_weighted_score(diff + 0.05, variance), 2.5)

    def test_axis_and_correlations(self):
        x = lesson_otdr()
        # Xung rộng khoảng 51 m. Mỗi đầu bỏ 10 mẫu cách nhau 5 m.
        np.testing.assert_allclose(x["z_km"], np.arange(10, 3990) * 0.005)
        for trace, r in [("observed", "correlation"), ("other", "other_correlation")]:
            self.assertEqual(x[trace].shape, x["z_km"].shape)
            self.assertAlmostEqual(x[r], np.corrcoef(x["reference"], x[trace])[0, 1])
        self.assertGreater(x["correlation"], 0.90)
        self.assertLess(abs(x["other_correlation"]), 0.2)

    def test_long_fiber_with_known_noise(self):
        x = lesson_otdr(40)
        self.assertEqual(x["repeats"], 100)
        self.assertGreater(x["old_false_alarms"], 90)
        self.assertEqual(x["weighted_false_alarms"], 0)
        self.assertAlmostEqual(x["weighted_score"], 1.0, delta=0.1)

    def test_controls_use_the_correct_reference(self):
        x = lesson_otdr(35)
        self.assertEqual(x["control_fibers"], 100)
        self.assertEqual(x["old_false_accepts"], 0)
        self.assertEqual(x["weighted_false_accepts"], 0)
        self.assertEqual(x["weighted_control_false_alarms"], 0)
        # Với hạt giống mặc định, hai loạt đo có số báo nhầm khác nhau.
        self.assertEqual(x["old_control_false_alarms"], 51)
        self.assertEqual(x["old_false_alarms"], 49)

    def test_independent_reproducible_measurements(self):
        first = lesson_otdr(35, seed=144)
        second = lesson_otdr(35, seed=144)
        for key in first:
            np.testing.assert_equal(first[key], second[key])
        self.assertFalse(np.array_equal(first["observed"], first["reference"]))

    def test_insufficient_samples(self):
        for distance in (-1, 0, 0.1, np.inf):
            with self.assertRaises(ValueError):
                lesson_otdr(distance)
