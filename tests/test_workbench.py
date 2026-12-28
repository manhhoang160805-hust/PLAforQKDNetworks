"""Click through the public UI without starting a network server."""
from pathlib import Path
from unittest import TestCase

from streamlit.testing.v1 import AppTest


class WorkbenchTests(TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                                     default_timeout=60).run()
        self.check()

    def check(self):
        self.assertFalse(self.app.exception, [obj.message for obj in self.app.exception])

    def page(self, title):
        self.app.radio(key="nav").set_value(title).run()
        self.check()

    def test_compare_and_switch(self):
        self.page("Đối chiếu 20 tình huống")
        self.assertEqual(self.app.metric[0].value, "20 / 20")
        self.page("Mạng bốn nút")
        self.app.radio(key="network_section").set_value("Điều phối kho khóa SDN").run()
        self.check()
        self.page("Dự toán khóa ròng")
        self.app.button(key="budget_short").click().run()
        self.check()
        self.assertTrue(self.app.warning)
        self.page("Chip và cấp khóa")
        self.page("Đo sợi quang")

    def test_manual_and_presets(self):
        a = self.app
        name = "demo_name"
        for idx in (1, 2, 3, 0):
            a.button[idx].click().run()
            self.check()
        self.assertEqual(a.selectbox(key=name).value, "Phiên chuẩn")
        a.selectbox(key=name).set_value("Tự chọn thông số").run()
        self.check()
        a.checkbox[0].check().run()
        self.check()
        self.assertTrue(any("Chưa được cấp khóa" in w.value for w in a.markdown))
        a.checkbox[0].uncheck().run()
        a.checkbox[1].check().run()
        self.check()
        a.button[0].click().run()
        self.check()
        self.assertEqual(a.selectbox(key=name).value, "Phiên chuẩn")
