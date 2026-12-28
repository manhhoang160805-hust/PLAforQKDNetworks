"""Bài 5 mở rộng. Kiểm tra hai chiều trên một bản ghi công khai BB84.

Mỗi kịch bản là một phép thử ngoại tuyến tái lập. Không lưu khóa, cấp khóa
QKD, xác thực gói KDC hoặc duy trì bộ đếm phiên xuyên các lần chạy.
"""
from dataclasses import dataclass
from functools import lru_cache
import json
import numpy as np

from config import PufConfig, WegmanCarterConfig
from core.lesson import LINKS, bb84_example, check_record, provision_pair
from core.puf_fuzzy_extractor import PufFuzzyExtractor
from core.wegman_carter import WegmanCarterEngine


MAC = WegmanCarterConfig()
PER_DIRECTION = WegmanCarterEngine.required_bootstrap_bits(MAC)
PAIR_CFG = PufConfig(output_key_bits=768)


@dataclass(frozen=True)
class Checks:
    bob_ok: bool | None
    alice_ok: bool | None
    tag_ab: str
    tag_ba: str | None

    @property
    def both_checked_ok(self):
        # Con số tổng hợp của người mô phỏng, không truyền cho hai thiết bị.
        return self.bob_ok is True and self.alice_ok is True

    @property
    def used_mask_bits(self):
        return (1 + int(self.tag_ba is not None)) * MAC.tau_otp_bits


def message(record, *, receipt_for=None):
    """Ràng buộc loại bản tin, chiều gửi và bản ghi. Phản hồi nhắc lại thẻ đầu."""
    log = json.loads(record)
    a, b = log["sender"], log["receiver"]
    if receipt_for is None:
        fields = dict(kind="record", src=a, dst=b, transcript=log)
    else:
        fields = dict(kind="accepted", src=b, dst=a, transcript=log, first_tag=receipt_for)
    return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("ascii")


def check_both(ka, kb, record_a, record_b, receipt_record_a, *, lost=False, first_lost=False):
    """Mỗi đầu tự lập dữ liệu cần kiểm từ bản ghi cục bộ của mình."""
    n = PER_DIRECTION
    if min(len(ka), len(kb)) < 2*n:
        raise ValueError(f"Hai chiều cần tối thiểu {2*n} bit theo cấu hình bài học.")
    if first_lost:
        _, first = check_record(ka[:n], kb[:n], message(record_a), message(record_b), delivered=False)
        return Checks(None, None, first, None)
    ok_b, first = check_record(ka[:n], kb[:n], message(record_a), message(record_b))
    if not ok_b:
        return Checks(False, None, first, None)
    # Bob chỉ gửi xác nhận sau khi kiểm xong. Dù thất lạc, thẻ đã được tạo.
    ok_a, second = check_record(
        kb[n:2*n], ka[n:2*n],
        message(record_b, receipt_for=first), message(receipt_record_a, receipt_for=first),
        delivered=not lost)
    return Checks(True, ok_a, first, second)


def two_way_session(link="L1", ber=0, trial=1, trace=None, same_record=True, reply="ok"):
    if link not in LINKS or reply not in ("ok", "lost", "wrong_session"):
        raise ValueError("Kiểm tra lại cặp thiết bị và tình huống phản hồi.")
    if not 0 <= ber <= .5 or not 1 <= trial <= 10000:
        raise ValueError("Kiểm tra lại BER và số lượt.")
    a, b = LINKS[link]
    trace = trace or bb84_example()
    record_a = trace.public_record(a, b, trial)
    record_b = trace.public_record(a, b, trial if same_record else trial + 1)
    receipt_a = trace.public_record(a, b, trial + int(reply == "wrong_session"))
    # Tách ví dụ hai chiều khỏi ví dụ một chiều. Cùng bản ghi phát thì giữ
    # nguyên phép cấp khóa để đối chiếu các trường hợp mất hoặc nhận phản hồi.
    seed = np.random.SeedSequence([2048, trial, int(link[1]), trace.errors])
    ka, kb, _ = provision_pair(a, b, ber, seed, PAIR_CFG)
    return check_both(ka, kb, record_a, record_b, receipt_a, lost=(reply == "lost"))


@lru_cache(maxsize=32)
def budget(directions, ber):
    """Số ô và xác suất cả hai nút giải mã đúng mọi khối theo mô hình bài 4."""
    if directions not in (1, 2) or not 0 <= ber <= .5:
        raise ValueError("Chọn một hoặc hai chiều, BER từ 0 đến 0,5.")
    cfg = PufConfig() if directions == 1 else PAIR_CFG
    fe = PufFuzzyExtractor(cfg)
    p = 1 - fe.theoretical_failure_probability(ber)
    return dict(allocated=cfg.output_key_bits, required=PER_DIRECTION*directions,
                blocks=fe.num_blocks, cells=fe.raw_bits_required, both_decode=p*p)
