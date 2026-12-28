"""Đối chiếu phép đo OTDR, đơn vị Raman và giao diện."""
import csv
import math
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from config import OpticalOtdrConfig
from core.lesson_otdr import lesson_otdr
from core.optical_pla_otdr import compute_sprs_coexistence_noise
from views.optical import _csv, _decide, comparisons, errors, raman


def noise(**options):
    args = dict(fiber_length_km=20, probe_avg_power_dbm=-10, qkd_wavelength_nm=1550,
                probe_wavelength_nm=1530, filter_bw_ghz=100, detector_gate_ns=1,
                detector_eta=0.2, cfg=OpticalOtdrConfig())
    return compute_sprs_coexistence_noise(**{**args, **options})


class OpticalTests(unittest.TestCase):
    def test_threshold_and_report(self):
        self.assertEqual(_decide(0.70, 2.5), "Chấp nhận")
        self.assertEqual(_decide(0.69, 2.5), "Từ chối")
        self.assertEqual(_decide(0.70, 2.51), "Từ chối")
        d = lesson_otdr(35)
        self.assertEqual([r["Theo Tw"] for r in comparisons(d)], ["Chấp nhận", "Từ chối"])
        table = list(csv.DictReader(_csv(errors(d)).decode("utf-8-sig").splitlines()))
        self.assertEqual([r["Lỗi T₀"] for r in table], ["49", "51", "0"])
        self.assertEqual([r["Số lần"] for r in table], ["100"] * 3)
        self.assertEqual([r["Lỗi Tw"] for r in table], ["0"] * 3)

    def test_raman_units(self):
        base = noise()
        self.assertEqual(base["regime"], "Stokes")
        self.assertAlmostEqual(noise(probe_avg_power_dbm=0)["p_sprs_w"] / base["p_sprs_w"], 10)
        self.assertAlmostEqual(noise(filter_bw_ghz=200)["p_sprs_w"] / base["p_sprs_w"], 2)
        self.assertAlmostEqual(noise(detector_gate_ns=2)["p_raman_per_detector"],
                               1 - (1 - base["p_raman_per_detector"])**2)
        self.assertEqual(noise(fiber_length_km=0)["p_raman_per_detector"], 0)
        self.assertEqual(noise(detector_eta=0)["p_raman_per_detector"], 0)
        self.assertEqual(noise(probe_wavelength_nm=1625)["regime"], "Anti-Stokes")

    def test_invalid_parameters(self):
        for kwargs in (dict(fiber_length_km=-1), dict(detector_eta=1.01),
                       dict(probe_wavelength_nm=1550), dict(detector_gate_ns=math.nan),
                       dict(direction="invalid"), dict(filter_bw_ghz=0)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                noise(**kwargs)
        for kwargs in (dict(seed=-1), dict(pulses=0), dict(thermal_shift=math.nan)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                lesson_otdr(**kwargs)

    def test_timing_and_direction(self):
        for km in (10, 40):
            for direction in ("co", "counter"):
                base, shared, separate, tdm = raman(km, 5, direction)
                self.assertGreater(shared["P Raman"], separate["P Raman"])
                self.assertGreater(shared["QBER X (%)"], base["QBER X (%)"])
                self.assertEqual(tdm["P Raman"], 0)
                self.assertAlmostEqual(tdm["Khóa ròng (kbit/s)"], 0.98 * base["Khóa ròng (kbit/s)"])

    def test_optical_screen(self):
        path = Path(__file__).resolve().parents[1] / "views" / "optical.py"
        app = AppTest.from_file(str(path), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(list(app.dataframe[1].value["Lỗi T₀"]), [49, 51, 0])
        app.select_slider(key="otdr_km").set_value(40).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[1].value["Lỗi T₀"][0], 100)
