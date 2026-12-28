"""Isolated, reproducible functional trials. No key material is returned or logged."""
from dataclasses import dataclass, replace
from typing import Literal
from itertools import combinations
import numpy as np

from config import PufConfig
from core.lesson import LINKS, Trace, bb84_example, check_record
from core.lesson_two_way import PER_DIRECTION, check_both, message
from core.puf_fuzzy_extractor import OtpProtectedPufKdc, SiliconSramPuf

SAMPLES = tuple(combinations(bb84_example().kept, 2))
PATHS = {
    "ok": "Nhận bình thường", "first_lost": "Mất thẻ đi",
    "bob": "Bob nhầm phiên", "lost": "Mất phản hồi",
    "alice": "Alice nhầm phiên",
}
MODES = {"puf": "PUF + KDC", "psk": "PSK có sẵn", "off": "Đối chứng không MAC"}
STATES = {
    "no_key": "Chưa được cấp khóa", "no_sample": "Thiếu dữ liệu đo",
    "off": "Chưa xác thực", "first_lost": "Bob chưa nhận thẻ",
    "bob": "Bob từ chối", "one": "Chỉ Bob đã kiểm",
    "lost": "Alice chưa nhận phản hồi", "alice": "Alice từ chối",
    "both": "Hai thẻ đều khớp",
}


@dataclass(frozen=True)
class Scenario:
    link: str = "L1"
    trial: int = 1
    mode: Literal["puf", "psk", "off"] = "puf"
    directions: int = 2
    ber_a: int = 0
    ber_b: int = 0
    rep: bool = True
    available: bool = True
    path: str = "ok"
    flips: tuple[int, ...] = ()
    sample: tuple[int, int] = (3, 8)
    # 0 selects the eight-position worksheet. Positive N selects a synthetic
    # prepare/measure experiment, conditional on N ideal detections.
    n: int = 0
    error_pct: int = 2

    def __post_init__(self):
        if self.mode not in MODES or self.link not in LINKS or self.path not in PATHS:
            raise ValueError("Chọn lại phương thức, liên kết hoặc tình huống.")
        if type(self.directions) is not int or self.directions not in (1, 2):
            raise ValueError("Chọn một hoặc hai chiều.")
        if self.directions == 1 and self.path in ("lost", "alice"):
            raise ValueError("Một chiều không có phản hồi.")
        if self.mode == "off" and self.path != "ok":
            raise ValueError("Đối chứng tắt MAC không có thẻ.")
        if type(self.trial) is not int or not 1 <= self.trial <= 10000:
            raise ValueError("Số lượt phải từ 1 đến 10.000.")
        if any(type(p) is not int or not 0 <= p <= 50 for p in (self.ber_a, self.ber_b, self.error_pct)):
            raise ValueError("Tỷ lệ phải là phần trăm nguyên từ 0 đến 50.")
        if type(self.rep) is not bool or type(self.available) is not bool:
            raise ValueError("Cấu hình sửa lỗi hoặc trạng thái cấp khóa không hợp lệ.")
        if (self.sample not in SAMPLES or type(self.flips) is not tuple
                or any(type(i) is not int or not 1 <= i <= 8 for i in self.flips)
                or len(set(self.flips)) != len(self.flips)):
            raise ValueError("Kiểm tra các vị trí lỗi và hai vị trí cùng cơ sở dùng làm mẫu.")
        if type(self.n) is not int or not 0 <= self.n <= 15000:
            raise ValueError("Chỉ dùng tối đa 15.000 vị trí.")
        if self.n and (self.flips or self.sample != (3, 8)):
            raise ValueError("Chế độ ngẫu nhiên tự chọn mẫu và lỗi.")


def measure(s: Scenario) -> Trace:
    if not s.n:
        base = bb84_example()
        values = list(base.bob)
        for i in s.flips:
            values[i - 1] = str(1 - int(values[i - 1]))
        return replace(base, bob="".join(values), sample=s.sample,
                       rest=tuple(i for i in base.kept if i not in s.sample))

    rng = np.random.default_rng([742, s.trial, int(s.link[1]), s.n])
    bits, x, y, unrelated = rng.integers(0, 2, (4, s.n), dtype=np.uint8)
    noise = rng.random(s.n) < s.error_pct / 100
    observed = np.where(x == y, bits ^ noise, unrelated)
    kept = tuple((np.flatnonzero(x == y) + 1).tolist())
    count = max(1, len(kept) // 5) if len(kept) >= 2 else 0
    sample = tuple(sorted(rng.choice(kept, count, replace=False).tolist())) if count else ()
    chosen = set(sample)
    rest = tuple(i for i in kept if i not in chosen)
    def encode(data, alphabet):
        return "".join(alphabet[i] for i in data)
    return Trace(encode(bits, "01"), encode(x, "ZX"), encode(y, "ZX"),
                 encode(observed, "01"), kept, sample, rest)


@dataclass(frozen=True)
class Outcome:
    state: str
    trace: Trace | None = None
    key_match: bool | None = None  # Only visible to the evaluator
    bob: bool | None = None
    alice: bool | None = None
    allocated: int = 0
    masks: int = 0
    sent_bytes: int = 0
    receipt_bytes: int = 0

    @property
    def qber(self):
        return self.trace.qber if self.trace and self.trace.sample else None

    @property
    def same_bits(self):
        t = self.trace
        if not t or not t.rest or not t.sample:
            return None
        return t.bits("A", t.rest) == t.bits("B", t.rest)


def run(s: Scenario) -> Outcome:
    a, b = LINKS[s.link]
    if s.mode == "puf" and not s.available:
        return Outcome("no_key")
    # Fixed seed per trial keeps chip observations independent of the selected
    # BB84 sample and of delivery events. These are counterfactual classroom
    # reruns, never a source of operational keys.
    key_seed = [2048, s.trial, int(s.link[1]), 0]
    if s.mode == "puf":
        cfg = PufConfig(output_key_bits=384 * s.directions, use_repetition_3=s.rep)
        if s.directions == 1:
            key_seed = [s.trial, int(s.link[1]), 1]
        kdc = OtpProtectedPufKdc(cfg, seed=np.random.SeedSequence(key_seed))
        left = SiliconSramPuf(a, seed=100 + int(a[1]))
        right = SiliconSramPuf(b, seed=200 + int(b[1]))
        kdc.enroll_node(a, left, 1)
        kdc.enroll_node(b, right, 1)
        ka, kb, matched, _ = kdc.bootstrap_pairwise_auth_key(
            a, left, b, right, s.ber_a / 100, s.ber_b / 100)
    elif s.mode == "psk":
        ka = np.random.default_rng([398, *key_seed]).integers(
            0, 2, PER_DIRECTION * s.directions, dtype=np.uint8)
        kb, matched = ka.copy(), True
    else:
        ka, matched = (), None

    t = measure(s)
    base = Outcome("no_sample", t, matched, allocated=len(ka))
    if not t.sample or not t.rest:
        return base
    if s.mode == "off":
        return replace(base, state="off")
    tx = t.public_record(a, b, s.trial)
    rx = t.public_record(a, b, s.trial + int(s.path == "bob"))
    if s.directions == 1:
        ok, _ = check_record(ka, kb, tx, rx, delivered=s.path != "first_lost")
        state = "first_lost" if ok is None else ("one" if ok else "bob")
        return replace(base, state=state, bob=ok, masks=64, sent_bytes=len(tx))

    receipt = t.public_record(a, b, s.trial + int(s.path == "alice"))
    c = check_both(ka, kb, tx, rx, receipt, lost=s.path == "lost", first_lost=s.path == "first_lost")
    if c.bob_ok is None:
        state = "first_lost"
    elif not c.bob_ok:
        state = "bob"
    elif c.alice_ok is None:
        state = "lost"
    else:
        state = "both" if c.alice_ok else "alice"
    return replace(base, state=state, bob=c.bob_ok, alice=c.alice_ok, masks=c.used_mask_bits,
                   sent_bytes=len(message(tx)),
                   receipt_bytes=len(message(rx, receipt_for=c.tag_ab)) if c.tag_ba else 0)


def explain(s: Scenario, r: Outcome) -> list[str]:
    """Distinguish observations at endpoints from oracle information."""
    reasons = {
        "no_key": "Thiếu thử thách đã đăng ký. Dừng trước khi cấp khóa và gửi qubit.",
        "no_sample": "Cần ít nhất hai vị trí trùng cơ sở để vừa so mẫu vừa giữ lại bit. Chưa tạo thẻ.",
        "off": "Hai bên chưa kiểm nguồn và tính toàn vẹn của các bản tin công khai.",
        "first_lost": "Alice tạo thẻ đi, Bob chưa nhận được nên chưa kiểm và chưa gửi thẻ về.",
        "bob": "Bob kiểm thẻ đi không khớp. Bob dừng tại đây.",
        "one": "Bob chấp nhận bản ghi. Chế độ một chiều không gửi thẻ về cho Alice.",
        "lost": "Bob đã tạo phản hồi. Alice chưa nhận được nên chưa thể kiểm. Vẫn tính cả hai mặt nạ.",
        "alice": "Bob chấp nhận. Alice đã nhận thẻ nhưng đối chiếu với số phiên khác nên từ chối.",
        "both": "Mỗi bên đã kiểm thành công phần trao đổi công khai của phiên mô phỏng.",
    }
    lines = [reasons[r.state]]
    if r.key_match is False:
        lines.append("Đối chiếu nội bộ cho thấy ít nhất một máy mở sai khóa KDC. Bob chỉ thấy kết quả kiểm thẻ.")
    if s.path == "bob" and r.bob is not None:
        lines.append(f"Alice ghi phiên {s.trial}, Bob ghi {s.trial + 1}. Hai bản ghi khác nhau ở trường session.")
    if r.qber is not None:
        if r.qber > 0:
            lines.append("Mẫu có sai khác. Hai bên vẫn có thể cùng ghi đúng các giá trị khác nhau đã công bố.")
        if not r.same_bits:
            lines.append("Bit giữ kín còn lệch. Phép kiểm MAC không bao phủ giá trị của những bit đó.")
        elif not r.qber:
            lines.append("Mẫu và các bit giữ lại cùng khớp ở lần thử này. QBER mẫu không xác nhận danh tính.")
        if not s.n and s.flips and set(s.flips).isdisjoint(r.trace.kept):
            lines.append("Các lỗi thêm vào nằm ở vị trí khác cơ sở, đã bị loại trước khi so mẫu.")
    return lines
