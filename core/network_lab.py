"""Independent classroom models of switched authentication and SDN inventory.

Only aggregate counts and outcomes survive a run. The UI can cache those
results, never a KDC, chip readings, registered secrets or authentication tags.
"""
from dataclasses import dataclass

from config import QkdDecoyConfig
from core.lesson import LINKS, bb84_example
from core.lesson_switch import NODES, ROUTES, SCHEDULE
from core.lesson_two_way import MAC, PAIR_CFG, check_both
from core.puf_fuzzy_extractor import OtpProtectedPufKdc, SiliconSramPuf
from core.qkd_decoy_finite_key import compute_decoy_bb84_finite_key


EVENTS = {
    "normal": "Không thêm lỗi",
    "bit6": "Lệch bit 6 ngoài mẫu",
    "bit3": "Lệch bit 3 trong mẫu",
    "first_lost": "Mất thẻ đi",
    "wrong_bob": "Bob ghi nhầm số phiên",
    "lost": "Mất thẻ phản hồi",
    "wrong_alice": "Alice kiểm nhầm phiên",
}
DISTANCES_KM = {"L1": 20, "L2": 25, "L3": 22, "L4": 28}


@dataclass(frozen=True)
class Session:
    step: int
    mode: str
    link: str
    event: str
    left_a: int
    left_b: int
    bob_ok: bool | None = None
    alice_ok: bool | None = None
    qber: float | None = None
    retained_equal: bool | None = None
    mask_bits: int = 0
    issued_bits: int = 0

    @property
    def confirmed(self):
        return self.bob_ok is True and self.alice_ok is True

    @property
    def explanation(self):
        if not self.issued_bits:
            return "Hết lượt trước khi cấp khóa. Chưa truyền mẫu hay tạo thẻ."
        if self.bob_ok is None:
            return "Alice gửi thẻ 1, Bob chưa nhận được. Cả hai bên đều chưa kiểm."
        if not self.bob_ok:
            return "Bản ghi tại Bob khác số phiên. Bob dừng trước khi tạo thẻ 2."
        if self.alice_ok is None:
            return "Bob đã tạo thẻ 2. Alice chưa nhận được nên chưa thể kiểm."
        if not self.alice_ok:
            return "Alice nhận thẻ 2 nhưng dùng sai số phiên để kiểm."
        if self.qber:
            return "Bit 3 thuộc mẫu. Cả hai ghi nhận cùng một sai khác nên thẻ khớp."
        if not self.retained_equal:
            return "Bit 6 nằm ngoài mẫu và bản ghi MAC. Hai chuỗi giữ lại khác nhau."
        return "Hai thẻ khớp. Các bit ví dụ còn lại trùng nhau trước hậu xử lý."


def run_schedule(capacity=3, event="bit6", seed=44831):
    """One shared KDC across the entire schedule. Only L3 has a selected event."""
    if type(capacity) is not int or not 0 <= capacity <= len(SCHEDULE):
        raise ValueError("Số thử thách mỗi nút phải là số nguyên từ 0 đến 3.")
    if event not in EVENTS:
        raise ValueError("Tình huống không được hỗ trợ.")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Hạt giống cần là số nguyên không âm dưới 2³².")

    kdc = OtpProtectedPufKdc(PAIR_CFG, seed=seed)
    chips = {node: SiliconSramPuf(node, seed=s)
             for node, s in zip(NODES, (101, 102, 201, 202))}
    left = {
        node: len(kdc.enroll_node(node, chip, num_challenges=capacity)) if capacity else 0
        for node, chip in chips.items()
    }
    rows = []
    for step, mode in enumerate(SCHEDULE, 1):
        for link in ROUTES[mode]:
            a, b = LINKS[link]
            case = event if link == "L3" else "normal"
            if not left[a] or not left[b]:
                rows.append(Session(step, mode, link, case, left[a], left[b]))
                continue

            ka, kb, _, meta = kdc.bootstrap_pairwise_auth_key(
                a, chips[a], b, chips[b], puf_ber_a=0, puf_ber_b=0
            )
            left[a] = meta["remaining_crps_a"]
            left[b] = meta["remaining_crps_b"]
            trace = bb84_example({"bit3": 3, "bit6": 6}.get(case, 0))
            result = check_both(
                ka, kb, trace.public_record(a, b, step),
                trace.public_record(a, b, step + int(case == "wrong_bob")),
                trace.public_record(a, b, step + int(case == "wrong_alice")),
                lost=case == "lost", first_lost=case == "first_lost",
            )
            rows.append(Session(
                step, mode, link, case, left[a], left[b], result.bob_ok,
                result.alice_ok, trace.qber,
                trace.bits("A", trace.rest) == trace.bits("B", trace.rest),
                result.used_mask_bits, len(ka),
            ))
    return tuple(rows)


def summary(sessions):
    """Agreement on retained bits is a simulator diagnostic, never a MAC input."""
    return {
        "requested": len(sessions),
        "issued": sum(s.issued_bits > 0 for s in sessions),
        "confirmed": sum(s.confirmed for s in sessions),
        "equal": sum(s.retained_equal is True for s in sessions),
        "mask_bits": sum(s.mask_bits for s in sessions),
        "issued_bits": sum(s.issued_bits for s in sessions),
    }


@dataclass(frozen=True)
class StockRow:
    step: int
    mode: str
    link: str
    before: int
    added: int
    demand: int
    delivered: int
    missing: int
    after: int


def net_yields(pulses):
    """Projected net bits per active route for the independent inventory model."""
    if type(pulses) is not int or pulses <= 0:
        raise ValueError("Số xung phải là số nguyên dương.")
    return {
        link: compute_decoy_bb84_finite_key(
            distance, pulses, QkdDecoyConfig(), auth_otp_cost_bits=2 * MAC.tau_otp_bits
        ).net_secret_key_bits
        for link, distance in DISTANCES_KM.items()
    }


def stock_timeline(steps=8, initial=100_000, demand=60_000, pulses=50_000_000,
                   policy="alternate"):
    """Every link requests keys every step. Only the two switched links fill.

    The reserve policy chooses the pair with the lowest individual balance
    before replenishment. Equal minima favor the other mode from last step.
    No pooling, carryover of unmet demand, switch latency or storage cap.
    """
    if type(steps) is not int or not 1 <= steps <= 100:
        raise ValueError("Số bước phải là số nguyên từ 1 đến 100.")
    if any(type(v) is not int or v < 0 for v in (initial, demand)):
        raise ValueError("Số dư ban đầu và nhu cầu phải là số nguyên không âm.")
    if policy not in ("alternate", "reserve"):
        raise ValueError("Chính sách chuyển mạch không hợp lệ.")
    supply = net_yields(pulses)
    stock = dict.fromkeys(LINKS, initial)
    rows = []
    mode = "CROSS"
    for step in range(1, steps + 1):
        mode = "BAR" if mode == "CROSS" else "CROSS"
        if policy == "reserve":
            low = {k: min(stock[link] for link in links) for k, links in ROUTES.items()}
            if low["BAR"] != low["CROSS"]:
                mode = min(low, key=low.get)
        for link, before in stock.items():
            added = supply[link] if link in ROUTES[mode] else 0
            delivered = min(before + added, demand)
            stock[link] = before + added - delivered
            rows.append(StockRow(step, mode, link, before, added, demand, delivered,
                                 demand - delivered, stock[link]))
    return tuple(rows)
