"""Bài 5 • Theo dõi một lần đăng ký và ba đợt ghép cặp trên bốn nút.

Từng lần gọi tạo lại cả lịch. Trong cùng lịch, các đợt dùng chung trạng thái
KDC và thiết bị. Không đưa khóa hay đáp ứng PUF ra kết quả. Chỉ dùng để học.
"""
from dataclasses import dataclass

from config import PufConfig
from core.lesson import LINKS, bb84_example, verify_record
from core.puf_fuzzy_extractor import OtpProtectedPufKdc, SiliconSramPuf


ROUTES = {"BAR": ("L1", "L2"), "CROSS": ("L3", "L4")}
SCHEDULE = ("BAR", "CROSS", "BAR")
NODES = ("A1", "A2", "B1", "B2")


@dataclass(frozen=True)
class LinkRun:
    round_id: int
    mode: str
    link: str
    a: str
    b: str
    before_a: int
    before_b: int
    after_a: int
    after_b: int
    challenge_a: int | None
    challenge_b: int | None
    verified: bool | None


def switched_sessions(capacity=2, wrong_l3=False):
    """Mỗi cặp dùng một thử thách ở mỗi đầu, kể cả khi kiểm thẻ thất bại.

    Không thêm nhiễu để tách riêng ảnh hưởng của đổi cặp và số lần cấp.
    Mỗi liên kết dùng lại ví dụ 8 vị trí của bài 2 như một mẫu bản ghi.
    """
    if type(capacity) is not int or not 1 <= capacity <= len(SCHEDULE):
        raise ValueError("Chọn từ 1 đến 3 thử thách cho mỗi nút.")
    kdc = OtpProtectedPufKdc(PufConfig(), seed=44831)
    chips = {name: SiliconSramPuf(name, seed=seed)
             for name, seed in zip(NODES, (101, 102, 201, 202))}
    left = {name: len(kdc.enroll_node(name, chip, num_challenges=capacity))
            for name, chip in chips.items()}
    trace = bb84_example()
    results = []
    for step, mode in enumerate(SCHEDULE, 1):
        for link in ROUTES[mode]:
            a, b = LINKS[link]
            before_a, before_b = left[a], left[b]
            ca = cb = accepted = None
            if before_a and before_b:
                # Kết quả kiểm của Bob chỉ phụ thuộc đầu vào tại Bob và thẻ đã gửi.
                ka, kb, _, meta = kdc.bootstrap_pairwise_auth_key(
                    a, chips[a], b, chips[b], puf_ber_a=0, puf_ber_b=0)
                left[a] = meta["remaining_crps_a"]
                left[b] = meta["remaining_crps_b"]
                ca, cb = meta["challenge_a"], meta["challenge_b"]
                tx = trace.public_record(a, b, step)
                recorded_step = step + 1 if wrong_l3 and link == "L3" else step
                rx = trace.public_record(a, b, recorded_step)
                accepted = verify_record(ka, kb, tx, rx)
            results.append(LinkRun(step, mode, link, a, b, before_a, before_b,
                                   left[a], left[b], ca, cb, accepted))
    return tuple(results)
