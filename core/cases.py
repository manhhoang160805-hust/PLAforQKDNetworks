"""Acceptance fixtures are specified separately from the simulation."""
import csv
from dataclasses import asdict, dataclass
from io import StringIO

from core.session import Scenario, STATES, MODES, PATHS, explain, run


@dataclass(frozen=True)
class Example:
    name: str
    scenario: Scenario
    # state, sample error fraction, private equality, masks, Bob, Alice, provisioned correctly
    expected: tuple

    def evaluate(self):
        result = run(self.scenario)
        actual = (result.state, result.qber, result.same_bits, result.masks,
                  result.bob, result.alice, result.key_match)
        return result, actual == self.expected


CASES = (
    Example("Phiên chuẩn", Scenario(), ("both", 0, True, 128, True, True, True)),
    Example("Lỗi tại 6", Scenario(flips=(6,)), ("both", 0, False, 128, True, True, True)),
    Example("Lỗi tại 3", Scenario(flips=(3,)), ("both", .5, True, 128, True, True, True)),
    Example("Bob nhầm phiên", Scenario(path="bob"), ("bob", 0, True, 64, False, None, True)),
    Example("Mất phản hồi", Scenario(path="lost"), ("lost", 0, True, 128, True, None, True)),
    Example("Alice nhầm phiên", Scenario(path="alice"), ("alice", 0, True, 128, True, False, True)),
    Example("Mất thẻ đi", Scenario(path="first_lost"), ("first_lost", 0, True, 64, None, None, True)),
    Example("Hết lượt cấp", Scenario(available=False), ("no_key", None, None, 0, None, None, None)),
    Example("Chỉ kiểm một chiều", Scenario(directions=1), ("one", 0, True, 64, True, None, True)),
    Example("Nhiễu chip A", Scenario(ber_a=15), ("bob", 0, True, 64, False, None, False)),
    Example("Nhiễu chip B", Scenario(ber_b=15), ("bob", 0, True, 64, False, None, False)),
    Example("Đổi sang PSK", Scenario(mode="psk"), ("both", 0, True, 128, True, True, True)),
    Example("Không dùng MAC", Scenario(mode="off"), ("off", 0, True, 0, None, None, None)),
    Example("Lỗi ở vị trí bị loại", Scenario(flips=(2,)), ("both", 0, True, 128, True, True, True)),
    Example("Lỗi cả trong và ngoài mẫu", Scenario(flips=(3, 6)), ("both", .5, False, 128, True, True, True)),
    Example("Cả hai bit mẫu sai", Scenario(flips=(3, 8)), ("both", 1, True, 128, True, True, True)),
    Example("Lấy mẫu có vị trí 6", Scenario(flips=(6,), sample=(3, 6)), ("both", .5, True, 128, True, True, True)),
    Example("Thiếu dữ liệu đo", Scenario(n=1), ("no_sample", None, None, 0, None, None, True)),
    Example("Nhiễu chip và nhầm phiên", Scenario(ber_a=15, path="bob"), ("bob", 0, True, 64, False, None, False)),
    Example("PSK một chiều, lỗi ngoài mẫu", Scenario(mode="psk", directions=1, flips=(6,)),
            ("one", 0, False, 64, True, None, True)),
)


def verdict(value):
    return {True: "Khớp", False: "Không khớp", None: "Chưa kiểm"}[value]


def report_row(s, r):
    t = r.trace
    return {
        "Kết quả": STATES[r.state], "Bob": verdict(r.bob),
        "Alice": verdict(r.alice) if s.directions == 2 else "Một chiều",
        "QBER mẫu": "—" if r.qber is None else f"{r.qber:.2%}",
        "Bit giữ lại": {True: "Giống", False: "Khác", None: "—"}[r.same_bits],
        "Mặt nạ (bit)": r.masks, "Khóa cấp (bit)": r.allocated,
        "Số vị trí": len(t.alice) if t else 0, "Số trùng cơ sở": len(t.kept) if t else 0,
        "Cỡ mẫu": len(t.sample) if t else 0, "Số lỗi mẫu": t.errors if t and t.sample else None,
        "Số bit giữ": len(t.rest) if r.qber is not None else 0,
        "Đầu vào lượt đi (B)": r.sent_bytes, "Đầu vào lượt về (B)": r.receipt_bytes,
        "Đối chiếu cấp khóa": {True: "Đúng", False: "Sai", None: "—"}[r.key_match],
        "Nguồn": MODES[s.mode], "Cấu hình thẻ": PATHS[s.path] if s.mode != "off" else "—",
        "Diễn giải": " ".join(explain(s, r)), **asdict(s),
    }


def matrix():
    rows = []
    for example in CASES:
        result, ok = example.evaluate()
        rows.append({"Tình huống": example.name, "Đúng dự kiến": ok,
                     "Dự kiến": STATES[example.expected[0]], **report_row(example.scenario, result)})
    return rows


def csv_bytes(rows):
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8-sig")
