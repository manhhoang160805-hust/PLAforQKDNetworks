"""Kiểm tra thao tác một sinh viên thực hiện khi đổi bài trong Streamlit."""
from pathlib import Path
from unittest import TestCase
from streamlit.testing.v1 import AppTest


class WalkthroughTests(TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app_hoc.py"),
                                     default_timeout=20).run()
        self.assertFalse(self.app.exception)

    def run_step(self, item):
        item.run()
        self.assertFalse(self.app.exception)

    def button(self, label):
        self.run_step(next(x for x in self.app.button if x.label == label).click())

    def lesson(self, no):
        chooser = self.app.radio(key="part")
        self.run_step(chooser.set_value(chooser.options[no-1]))

    def test_shared_example_and_reset(self):
        app = self.app
        self.lesson(2)
        self.run_step(app.radio(key="input_measurement").set_value("Lỗi tại 6"))
        self.button("Bài tiếp theo →")
        self.assertEqual(app.radio(key="input_measurement").value, "Lỗi tại 6")
        self.assertEqual([m.value for m in app.metric], ["0%", "1 / 1", "Khớp"])
        self.assertTrue(any("Bit 6" in x.value for x in app.info))
        self.run_step(app.checkbox(key="input_mismatch").check())
        self.assertEqual(app.metric[2].value, "Không khớp")
        self.button("Bài tiếp theo →")
        self.run_step(app.select_slider(key="input_ber").set_value(15))
        self.button("Bài tiếp theo →")
        self.assertEqual(app.radio(key="input_measurement").value, "Lỗi tại 6")
        self.assertTrue(app.checkbox(key="input_mismatch").value)
        self.assertEqual(app.select_slider(key="input_ber").value, 15)
        self.run_step(app.checkbox(key="input_mismatch").uncheck())
        self.assertEqual(list(app.dataframe[0].value["Bob kiểm thẻ"]), ["Khớp", "Không khớp"])
        self.run_step(app.number_input(key="input_trial").set_value(7))
        self.run_step(app.radio(key="input_pair").set_value("L3"))
        self.lesson(3)
        self.assertEqual(app.metric[1].value, "7 / 7")
        self.assertTrue(any("A1 → B2" in x.value for x in app.caption))
        self.button("Đặt lại ví dụ bài 2–5")
        self.assertEqual(app.metric[1].value, "1 / 1")
        self.assertEqual(app.radio(key="input_measurement").value, "Không thêm lỗi")

    def test_two_way_lesson(self):
        app = self.app
        self.button("Kiểm tra hai chiều")
        self.assertEqual([m.value for m in app.metric], ["Khớp", "Khớp"])
        self.run_step(app.radio(key="input_reply").set_value("Thẻ phản hồi bị mất"))
        self.assertEqual([m.value for m in app.metric], ["Khớp", "Chưa kiểm"])
        self.run_step(app.radio(key="input_reply").set_value("Alice kiểm nhầm phiên"))
        self.assertEqual([m.value for m in app.metric], ["Khớp", "Không khớp"])
        self.run_step(app.checkbox(key="input_mismatch").check())
        self.assertEqual([m.value for m in app.metric], ["Không khớp", "Chưa kiểm"])
        self.button("Về L1, lượt 1, không lỗi và BER 0%")
        self.assertEqual([m.value for m in app.metric], ["Khớp", "Khớp"])
        self.run_step(app.radio(key="input_measurement").set_value("Lỗi tại 6"))
        self.assertEqual([m.value for m in app.metric], ["Khớp", "Khớp"])
        self.assertTrue(any("**111**" in x.value for x in app.markdown))
        self.lesson(2)
        self.assertEqual(app.radio(key="input_measurement").value, "Lỗi tại 6")

    def test_network_and_rest_of_course(self):
        app = self.app
        self.button("Thử đổi cặp trong mạng")
        self.assertEqual(list(app.dataframe[0].value["Bob"]),
                         ["Thẻ khớp"]*4 + ["Chưa có khóa"]*2)
        self.run_step(app.checkbox(key="wrong_l3").check())
        self.assertEqual(app.dataframe[0].value["Bob"][2], "Sai thẻ")
        self.run_step(app.radio(key="capacity").set_value(3))
        self.assertEqual(app.dataframe[0].value["Bob"][4], "Thẻ khớp")
        self.lesson(6)
        self.run_step(app.select_slider[0].set_value(35))
        self.assertEqual(app.dataframe[0].value["Nhiễu như nhau"].tolist(),
                         ["49 / 100", "51 / 100", "0 / 100"])
        self.lesson(7)
        self.lesson(8)
        for i, j in enumerate((1, 0, 2, 1, 0)):
            entry = app.radio(key=f"answer{i}")
            entry.set_value(entry.options[j])
        self.button("Đối chiếu và giải thích")
        self.assertIn("5/5", app.subheader[-1].value)
