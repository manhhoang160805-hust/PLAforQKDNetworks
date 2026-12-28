"""Một tình huống dạy học đi qua BB84, PUF, KDC và một thẻ MAC.

Các chuỗi ngắn, số ngẫu nhiên tái lập và giá trị dùng để chấm bài chỉ dùng
cho mô phỏng ngoại tuyến. Không tạo hoặc lưu khóa cho ứng dụng thực.
"""
from dataclasses import dataclass
import json
import numpy as np

from config import PufConfig, WegmanCarterConfig
from core.puf_fuzzy_extractor import PufFuzzyExtractor, OtpProtectedPufKdc, SiliconSramPuf
from core.wegman_carter import WegmanCarterEngine


@dataclass(frozen=True)
class Trace:
    alice: str
    bases_a: str
    bases_b: str
    bob: str
    kept: tuple[int, ...]
    sample: tuple[int, ...]
    rest: tuple[int, ...]

    def bits(self, side, indices):
        values = {"A": self.alice, "B": self.bob}[side]
        return "".join(values[i - 1] for i in indices)

    @property
    def errors(self):
        return sum(self.alice[i - 1] != self.bob[i - 1] for i in self.sample)

    @property
    def qber(self):
        return self.errors / len(self.sample)

    def public_record(self, a, b, session):
        """Chỉ gồm nội dung công khai trong bài tập, tuyệt đối không thêm bit còn lại."""
        fields = dict(sender=a, receiver=b, session=session, bases_A=self.bases_a,
                      bases_B=self.bases_b, positions=self.sample,
                      sample_A=self.bits("A", self.sample), sample_B=self.bits("B", self.sample))
        return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("ascii")


def bb84_example(error_position=0):
    """Một kết quả đo khả dĩ đã chọn sẵn. Đánh số từ 1, mọi xung đều được thu."""
    if error_position not in (0, 3, 6):
        raise ValueError("Chọn mẫu gốc, lỗi tại 3 hoặc lỗi tại 6.")
    alice, bases_a, bases_b = "10110010", "ZXZXZZXX", "ZZZXXZZX"
    bob = list("10111000")
    if error_position:
        bob[error_position - 1] = str(1 - int(bob[error_position - 1]))
    kept = tuple(i for i, (x, y) in enumerate(zip(bases_a, bases_b), 1) if x == y)
    sample = (3, 8)  # Cố định để tính tay. Phiên thực cần lấy mẫu theo giao thức.
    rest = tuple(i for i in kept if i not in sample)
    return Trace(alice, bases_a, bases_b, "".join(bob), kept, sample, rest)


def sketch_example(readout):
    """Chỉ minh họa phần sửa lỗi của bộ trích xuất bằng mã lặp 3."""
    if len(readout) != 3 or not set(readout) <= set("01"):
        raise ValueError("Cần đúng 3 bit.")
    raw, word = 0b101, 0b111
    helper = raw ^ word
    noisy_word = int(readout, 2) ^ helper
    decoded = 0b111 if noisy_word.bit_count() >= 2 else 0b000
    return tuple(f"{v:03b}" for v in (helper, noisy_word, decoded, decoded ^ helper))


def puf_reading(ber, use_rep, seed=17):
    """Một lượt đọc của A1, một chip đối chiếu, và lý thuyết lỗi độc lập."""
    if not 0 <= ber <= 0.5:
        raise ValueError("BER phải thuộc [0, 0.5].")
    fe = PufFuzzyExtractor(PufConfig(use_repetition_3=use_rep))
    a = SiliconSramPuf("A1", seed=101)
    b = SiliconSramPuf("B1", seed=201)
    size = fe.raw_bits_required
    read_rng, helper_rng = np.random.default_rng(seed).spawn(2)
    ref = a.query(17, size)
    measured = a.query(17, size, target_ber=ber, rng=read_rng)
    other = b.query(17, size)
    key, helper = fe.generate(ref, rng=helper_rng)
    rebuilt = fe.reproduce(measured, helper)
    return dict(n=size, changed=int(np.count_nonzero(ref != measured)),
                between=int(np.count_nonzero(ref != other)),
                recovered=bool(np.array_equal(key, rebuilt)),
                theory=fe.theoretical_failure_probability(ber))


LINKS = {"L1": ("A1", "B1"), "L2": ("A2", "B2"),
         "L3": ("A1", "B2"), "L4": ("A2", "B1")}


def check_record(key_a, key_b, record_a, record_b, *, delivered=True):
    """Tạo thẻ và kiểm tra ở bên nhận. None nếu thẻ thất lạc sau khi gửi."""
    cfg = WegmanCarterConfig()
    length = WegmanCarterEngine.required_recycled_key_bits(cfg)
    need = length + cfg.tau_otp_bits
    if min(len(key_a), len(key_b)) < need:
        raise ValueError("Thiếu vật liệu cho một thẻ xác thực.")
    sender = WegmanCarterEngine(cfg, key_a[:length])
    receiver = WegmanCarterEngine(cfg, key_b[:length])
    tag = sender.sign(record_a, key_a[length:need])
    accepted = bool(receiver.verify(record_b, tag, key_b[length:need])) if delivered else None
    return accepted, np.packbits(tag).tobytes().hex()


def verify_record(key_a, key_b, record_a, record_b):
    """Mỗi bên dùng bản sao khóa của chính mình."""
    return check_record(key_a, key_b, record_a, record_b)[0]


def provision_pair(a, b, ber, seed, cfg):
    """Đăng ký mỗi nút một thử thách, sau đó cấp vật liệu cho đúng một phiên."""
    chip_a = SiliconSramPuf(a, seed=100 + int(a[1]))
    chip_b = SiliconSramPuf(b, seed=200 + int(b[1]))
    kdc = OtpProtectedPufKdc(cfg, seed=seed)
    kdc.enroll_node(a, chip_a, num_challenges=1)
    kdc.enroll_node(b, chip_b, num_challenges=1)
    ka, kb, matched, _ = kdc.bootstrap_pairwise_auth_key(a, chip_a, b, chip_b, ber, ber)
    return ka, kb, matched


def one_session(method="PUF", link="L1", ber=0.05, trial=1, same_record=True, trace=None):
    """Một phiên độc lập, không tái sử dụng trạng thái hay mô phỏng lịch nhiều vòng.

    KDC tin cậy, đăng ký và chuyển gói cấp bí mật qua kênh giả định toàn vẹn.
    'matched' là thông tin chấm của người mô phỏng, không quyết định MAC.
    """
    if method not in ("PSK", "PUF") or link not in LINKS:
        raise ValueError("Phương thức hoặc cặp không được hỗ trợ.")
    if not 0 <= ber <= 0.5 or not 1 <= trial <= 10000:
        raise ValueError("Kiểm tra lại BER và số lượt.")
    trace = trace or bb84_example()
    a, b = LINKS[link]
    # Giữ riêng vật liệu mẫu cho từng tình huống tái lập. Thay bản ghi
    # phía nhận không làm thay đổi bản ghi được gửi hay sinh thêm thẻ.
    # Cùng lượt và cặp: chỉ thay đổi độ nhiễu, giữ nguyên đăng ký.
    seed = np.random.SeedSequence([trial, int(link[1]), int(method == "PUF")])
    if method == "PSK":
        size = WegmanCarterEngine.required_bootstrap_bits(WegmanCarterConfig())
        ka = np.random.default_rng(seed).integers(0, 2, size=size, dtype=np.uint8)
        kb, matched = ka.copy(), True
    else:
        ka, kb, matched = provision_pair(a, b, ber, seed, PufConfig())
    record_a = trace.public_record(a, b, trial)
    record_b = trace.public_record(a, b, trial if same_record else trial + 1)
    ok, tag_hex = check_record(ka, kb, record_a, record_b)
    return dict(a=a, b=b, matched=matched, verified=ok, tx=record_a.decode(),
                rx=record_b.decode(), available=len(ka), qber=trace.qber, tag_hex=tag_hex)


def decoding_rates(ber, use_rep=True):
    """Xác suất giải mã đúng toàn bộ các khối, giả thiết lỗi bit độc lập.

    Hai đầu cùng mức BER, độc lập nhau, phía KDC lý tưởng. Đây là tính toán
    trước bước trích xuất, không phải xác suất xác thực hay kết quả đo chip.
    """
    if not 0 <= ber <= .5:
        raise ValueError("BER phải thuộc [0, 0.5].")
    fe = PufFuzzyExtractor(PufConfig(use_repetition_3=use_rep))
    single = 1 - fe.theoretical_failure_probability(ber)
    return single, single * single
