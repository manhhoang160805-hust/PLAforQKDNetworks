import csv
from dataclasses import replace
from io import StringIO
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

from config import QkdDecoyConfig
from core.qkd_decoy_finite_key import compute_decoy_bb84_finite_key, find_min_pulses_for_positive_key
from views.budget import compare, _csv, _verdict


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.cfg = QkdDecoyConfig()

    def test_inclusive_upper_limit(self):
        # Neither threshold is a power-of-two multiple of the initial bound.
        for fee, n in ((64, 17_136_000), (128, 17_149_538)):
            with self.subTest(fee=fee):
                self.assertIsNone(find_min_pulses_for_positive_key(20, self.cfg, fee, max_pulses=n - 1))
                self.assertEqual(find_min_pulses_for_positive_key(20, self.cfg, fee, max_pulses=n), n)
                self.assertEqual(find_min_pulses_for_positive_key(20, self.cfg, fee), n)
                before = compute_decoy_bb84_finite_key(20, n - 1, self.cfg, auth_otp_cost_bits=fee)
                after = compute_decoy_bb84_finite_key(20, n, self.cfg, auth_otp_cost_bits=fee)
                self.assertEqual(_verdict(before), "Vừa đủ bù")
                self.assertEqual((before.net_secret_key_bits, after.net_secret_key_bits), (0, 1))

    def test_different_reasons_for_zero(self):
        values = [
            compute_decoy_bb84_finite_key(20, n, self.cfg, auth_otp_cost_bits=128)
            for n in (400, 15_000_000, 17_136_000, 17_149_537)
        ]
        self.assertEqual([m.net_secret_key_bits for m in values], [0] * 4)
        self.assertEqual([_verdict(m) for m in values], [
            "Thiếu mẫu", "Không còn bit trước phí", "Thiếu bit bù mặt nạ", "Vừa đủ bù",
        ])
        self.assertAlmostEqual(values[0].n_z_total, .7482, places=4)

    def test_comparable_inputs(self):
        cases = compare(20, 100_000_000, self.cfg)
        self.assertEqual(len(cases), 6)
        self.assertGreater(cases[75, 1].n_z_total, cases[90, 1].n_z_total)
        for px in (50, 75, 90):
            a, b = cases[px, 1], cases[px, 2]
            self.assertEqual(a.raw_secret_key_bits, b.raw_secret_key_bits)
            self.assertEqual(a.net_secret_key_bits - b.net_secret_key_bits, 64)
            self.assertAlmostEqual(a.qber_x, cases[50, 1].qber_x)
            self.assertAlmostEqual(a.n_z_total / a.n_x_total, ((100 - px) / px) ** 2)

    def test_csv_replay(self):
        cfg = replace(self.cfg, eta_det=.11, e_misalignment=.0275)
        for n in (400, 100_000_000):
            rows = _csv(compare(25, n, cfg), cfg).decode("utf-8-sig")
            parsed = list(csv.DictReader(StringIO(rows)))
            self.assertEqual(len(parsed), 6)
            for row in parsed:
                restored = QkdDecoyConfig(**{k: float(row[k]) for k in vars(cfg)})
                m = compute_decoy_bb84_finite_key(
                    float(row["distance_km"]), int(row["total_pulses"]), restored,
                    auth_otp_cost_bits=int(row["tags"]) * 64,
                )
                self.assertEqual(int(row["net_secret_key_bits"]), m.net_secret_key_bits)
                self.assertEqual(m.insufficient_samples, row["phi_x_upper"] == "")
                self.assertEqual(row["status"], _verdict(m))

    def test_invalid_settings(self):
        for cfg in (replace(self.cfg, p_x_basis=1), replace(self.cfg, mu2=0),
                    replace(self.cfg, p_mu1=.3), replace(self.cfg, eta_det=float("nan"))):
            with self.assertRaises(ValueError):
                compute_decoy_bb84_finite_key(20, 400, cfg)
        for n in (0, 1.1, -1, True):
            with self.assertRaises(ValueError):
                compute_decoy_bb84_finite_key(20, n, self.cfg)
        with self.assertRaises(ValueError):
            compute_decoy_bb84_finite_key(20, 400, self.cfg, auth_otp_cost_bits=-1)
        with self.assertRaises(ValueError):
            find_min_pulses_for_positive_key(20, self.cfg, max_pulses=0)

    def test_streamlit_walkthrough(self):
        view = Path(__file__).resolve().parents[1] / "views" / "budget.py"
        app = AppTest.from_file(str(view), default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[2].value, "401 262")
        app.button(key="budget_short").click().run()
        self.assertIn("Thiếu mẫu", app.warning[0].value)
        app.radio(key="budget_tags").set_value(2).run()
        app.button(key="budget_below").click().run()
        self.assertEqual(app.metric[2].value, "0")
        app.button(key="budget_at").click().run()
        self.assertEqual(app.metric[2].value, "1")
        app.button(key="budget_reset").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[2].value, "401 262")


if __name__ == "__main__":
    unittest.main()
