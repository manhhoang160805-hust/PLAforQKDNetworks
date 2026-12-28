"""Check the serialized teaching examples without writing files."""
import json
from unittest import TestCase

from build_demo import MARKER, load_data, render


class DemoDataTests(TestCase):
    def test_browser_types_and_traces(self):
        data = json.loads(render(MARKER, load_data()))
        self.assertEqual(sum(map(len, data.values())), 235)
        cases = {r["Tình huống"]: r for r in data["sessions"]}
        self.assertIsNone(cases["Hết lượt cấp"]["trace"])
        self.assertEqual(cases["Thiếu dữ liệu đo"]["trace"]["sample"], [])
        self.assertTrue(all(r["Đúng dự kiến"] is True for r in cases.values()))
        case = cases["Lỗi tại 6"]
        self.assertEqual(case["flips"], [6])
        self.assertEqual(case["QBER mẫu"], "0.00%")
        self.assertEqual(case["trace"]["rest"], [1, 4, 6])
        self.assertEqual(case["trace"]["bob"][5], "1")
        self.assertIs(data["network"][0]["bob_ok"], True)
        self.assertIsInstance(data["budget"][0]["p_x"], float)

    def test_inline_script_and_placeholder(self):
        text = "</script><b>QKD</b>&\u2028\u2029"
        payload = render(MARKER, text)
        self.assertNotIn(b"<", payload)
        self.assertEqual(json.loads(payload), text)
        for template in ("", MARKER + MARKER):
            with self.assertRaises(ValueError):
                render(template, {})
