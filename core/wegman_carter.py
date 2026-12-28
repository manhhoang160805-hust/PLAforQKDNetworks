"""
Mô phỏng chức năng tạo và kiểm thẻ theo cấu trúc Wegman–Carter.

Tham khảo Kiktenko và cộng sự, arXiv:1903.10237. Phép thử dùng băm đa
thức, ma trận Toeplitz và mặt nạ riêng cho từng thẻ. Lịch phản hồi trong
lesson_two_way.py là ví dụ một phiên. Chương trình không triển khai đầy đủ
giao thức nhiều vòng hoặc chứng minh an toàn cho hệ thống tích hợp.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Tuple

import numpy as np

from config import WegmanCarterConfig


def bytes_to_bits(data: bytes) -> np.ndarray:
    """Chuyen chuoi byte thanh mang bit uint8 {0, 1} theo thu tu MSB-first."""
    if not data:
        return np.zeros(0, dtype=np.uint8)
    arr = np.frombuffer(data, dtype=np.uint8)
    return np.unpackbits(arr)


def bits_to_int(bits: np.ndarray) -> int:
    """Chuyen mang bit (do dai <= 64) sang so nguyen khong am."""
    val = 0
    for b in bits:
        val = (val << 1) | int(b)
    return val


def int_to_bits(value: int, width: int) -> np.ndarray:
    """Chuyen so nguyen sang mang bit do dai co dinh `width` (MSB-first)."""
    out = np.zeros(width, dtype=np.uint8)
    v = int(value)
    for i in range(width - 1, -1, -1):
        out[i] = v & 1
        v >>= 1
    return out


def is_prime_miller_rabin(n: int) -> bool:
    """Kiem tra so nguyen to tat dinh (deterministic Miller-Rabin cho so < 2^64)."""
    if n < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small_primes:
        if n == p:
            return True
        if n % p == 0:
            return False
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small_primes:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


@dataclass
class AuthRoundRecord:
    """Thong tin kiem toan cho moi vong xac thuc Ping-Pong."""
    round_index: int
    direction: str          # "Alice->Bob" (vong chan) hoac "Bob->Alice" (vong le)
    message_bits: int
    otp_bits_consumed: int
    verified: bool
    eps_round: float
    eps_cumulative: float


class WegmanCarterEngine:
    """
    Bo may xac thuc Wegman-Carter ITS (Polynomial + Toeplitz AXU2 + OTP Key Recycling).

    Luu y kien truc bao mat:
      - Khoa tai su dung `recycled_key` (do dai L_rec = 2*lam*w + lam + tau - 1 bit) duoc nap
        TU MOT LAN DUY NHAT trong pha khoi tao (tu PLA-1 PUF/HEPUF hoac PSK).
      - Moi vong QKD chi tieu thu dung `tau` bit khoa OTP moi (k_OTP) trich tu khoa QKD cua
        vong truoc (hoac tu khoa hat giong PLA-1 o vong s = 0).
      - Tuyet doi KHONG tai su dung cung mot k_OTP cho 2 thong diep khac nhau (vi pham OTP
        se pha vo tinh ITS va lam lo khoa bam!).
    """

    def __init__(self, cfg: WegmanCarterConfig, recycled_key_bits: np.ndarray):
        self.cfg = cfg
        self.alpha = cfg.lam * (cfg.w + 1)
        self.recycled_key_len = self.required_recycled_key_bits(cfg)
        self.poly_key_len = cfg.lam * cfg.w
        self.toeplitz_key_len = self.alpha + cfg.tau_otp_bits - 1

        recycled_key_bits = np.asarray(recycled_key_bits)
        if recycled_key_bits.ndim != 1 or not np.isin(recycled_key_bits, [0, 1]).all():
            raise ValueError("Khóa băm phải là một dãy bit.")
        recycled_key_bits = recycled_key_bits.astype(np.uint8, copy=False)
        if len(recycled_key_bits) < self.recycled_key_len:
            raise ValueError(
                f"Khoa tai su dung qua ngan: nhan {len(recycled_key_bits)} bit, "
                f"can toi thieu {self.recycled_key_len} bit."
            )
        self._recycled_key = recycled_key_bits[: self.recycled_key_len].copy()

        # Tach khoa da thuc (lam khoa w-bit) va khoa ma tran Toeplitz (alpha + tau - 1 bit)
        self.poly_keys = [
            bits_to_int(self._recycled_key[i * cfg.w : (i + 1) * cfg.w])
            for i in range(cfg.lam)
        ]
        self.toeplitz_key = self._recycled_key[
            self.poly_key_len : self.poly_key_len + self.toeplitz_key_len
        ]
        self._toeplitz_matrix = self._build_toeplitz_matrix(
            self.toeplitz_key, rows=cfg.tau_otp_bits, cols=self.alpha
        )
        self.rounds_executed = 0
        self.total_otp_bits_consumed = 0
        self.eps_cumulative_sum = 0.0

    @staticmethod
    def required_recycled_key_bits(cfg: WegmanCarterConfig) -> int:
        """Eq. (14) trong Kiktenko et al. (2020): L_rec = 2*lam*w + lam + tau - 1."""
        return 2 * cfg.lam * cfg.w + cfg.lam + cfg.tau_otp_bits - 1

    @staticmethod
    def required_bootstrap_bits(cfg: WegmanCarterConfig) -> int:
        """Tong so bit khoi tao cho 1 the ban dau (L_rec + tau = 381 bit voi tham so mac dinh)."""
        return WegmanCarterEngine.required_recycled_key_bits(cfg) + cfg.tau_otp_bits

    @staticmethod
    def required_two_otp_bootstrap_bits(cfg: WegmanCarterConfig) -> int:
        """Tong so bit khoi tao theo lich 2 OTP ban dau cua Kiktenko et al. (2020): L_rec + 2*tau (= 445 bit)."""
        return WegmanCarterEngine.required_recycled_key_bits(cfg) + 2 * cfg.tau_otp_bits

    @staticmethod
    def theoretical_eps_round(cfg: WegmanCarterConfig, msg_bits: int | None = None) -> float:
        """
        Eq. (15) trong Kiktenko et al. (2020):
            eps = 2^(-tau) + ceil(mu / w)^lam * 2^(-lam * w)
        """
        mu = cfg.max_msg_bits if msg_bits is None else max(1, msg_bits)
        term_toeplitz = 2.0 ** (-cfg.tau_otp_bits)
        chunks = math.ceil(mu / cfg.w)
        term_poly = (chunks ** cfg.lam) * (2.0 ** (-cfg.lam * cfg.w))
        return term_toeplitz + term_poly

    @staticmethod
    def _build_toeplitz_matrix(key_bits: np.ndarray, rows: int, cols: int) -> np.ndarray:
        """
        Xay dung ma tran Toeplitz T_k kich thuoc (rows x cols) theo Eq. (12) Kiktenko et al.:
            T_k[r, c] = k[(rows - 1 - r) + c]   (0-indexed, tuong duong hang 0 bat dau tu k_beta).
        """
        idx_r = (rows - 1) - np.arange(rows)[:, None]
        idx_c = np.arange(cols)[None, :]
        return key_bits[idx_r + idx_c]

    def _poly_hash_branch(self, msg_bits: np.ndarray, key_int: int) -> np.ndarray:
        """
        Tinh h_k^(1)(m) theo Eq. (9) Kiktenko et al. (2020):
          - Noi them bit '1' vao cuoi thong diep, roi dem bit '0' cho du boi so cua w
            (padding bijective chong tan cong them/bot 0 o dau/cuoi).
          - Chia thanh l khoi w-bit m_1..m_l, tinh sum_{i=1..l} int(m_i) * k^(i-1) mod p
            bang luoc do Horner theo chieu nguoc (m_l -> m_1).
        """
        w = self.cfg.w
        p = self.cfg.prime_p
        n = len(msg_bits)
        # Noi bit '1' + dem 0 de chia het cho w
        pad_zeros = (w - ((n + 1) % w)) % w
        padded = np.concatenate(
            [msg_bits, np.ones(1, dtype=np.uint8), np.zeros(pad_zeros, dtype=np.uint8)]
        )
        num_chunks = len(padded) // w

        # Chuyen tung khoi w-bit sang int nhanh bang trong so bit (do w=63 <= 63)
        chunks_2d = padded.reshape(num_chunks, w)
        weights = (1 << np.arange(w - 1, -1, -1, dtype=np.uint64))
        chunk_ints = (chunks_2d.astype(np.uint64) * weights).sum(axis=1)

        # Horner nguoc: sum_{i=0}^{l-1} m_i * k^i mod p
        acc = 0
        for val in reversed(chunk_ints.tolist()):
            acc = (acc * key_int + int(val)) % p
        return int_to_bits(acc, w + 1)

    def compute_axu2_digest(self, message: bytes) -> np.ndarray:
        """Tinh gia tri bam AXU2 h^(2)(h^(1)(m)) do dai tau bit (chua XOR OTP)."""
        msg_bits = bytes_to_bits(message)
        if len(msg_bits) > self.cfg.max_msg_bits:
            raise ValueError(
                f"Thong diep vuot qua gioi han mu={self.cfg.max_msg_bits} bit."
            )
        # Tang 1: lam nhanh bam da thuc tren F_p -> alpha = lam*(w+1) bit
        poly_out = np.concatenate(
            [self._poly_hash_branch(msg_bits, k_i) for k_i in self.poly_keys]
        )
        # Tang 2: Nhan ma tran Toeplitz mod 2 -> tau bit
        digest = (self._toeplitz_matrix @ poly_out) & 1
        return digest.astype(np.uint8)

    def sign(self, message: bytes, otp_key_bits: np.ndarray) -> np.ndarray:
        """Tao the xac thuc ITS: tag = h_AXU2(m) XOR k_OTP (do dai tau bit)."""
        otp_key_bits = np.asarray(otp_key_bits)
        if otp_key_bits.shape != (self.cfg.tau_otp_bits,) or not np.isin(otp_key_bits, [0, 1]).all():
            raise ValueError(f"Khoa OTP phai dung {self.cfg.tau_otp_bits} bit.")
        digest = self.compute_axu2_digest(message)
        return np.bitwise_xor(digest, otp_key_bits.astype(np.uint8, copy=False))

    def verify(self, message: bytes, tag_bits: np.ndarray, otp_key_bits: np.ndarray) -> bool:
        """Kiem tra the xac thuc ITS; chi chap nhan khi khop tuyet doi toan bo tau bit."""
        expected = self.sign(message, otp_key_bits)
        return bool(np.array_equal(expected, np.asarray(tag_bits)))

    def execute_ping_pong_round(
        self,
        transcript_alice: bytes,
        transcript_bob: bytes,
        otp_key_bits: np.ndarray,
    ) -> Tuple[bool, AuthRoundRecord]:
        """
        Mo phong mot vong xac thuc tri hoan Ping-Pong (Kiktenko et al., 2020 Fig. 1):
          - Vong chan: Alice tao 1 the cho TOAN BO ban tin gui+nhan trong vong, Bob kiem tra.
          - Vong le:   Bob tao 1 the cho TOAN BO ban tin gui+nhan trong vong, Alice kiem tra.
        Chi tieu thu 1 the (tau bit OTP) moi vong QKD thay vi xac thuc tung goi tin rieng le!
        """
        round_idx = self.rounds_executed
        direction = "Alice->Bob" if (round_idx % 2 == 0) else "Bob->Alice"

        if round_idx % 2 == 0:
            tag = self.sign(transcript_alice, otp_key_bits)
            ok = self.verify(transcript_bob, tag, otp_key_bits)
        else:
            tag = self.sign(transcript_bob, otp_key_bits)
            ok = self.verify(transcript_alice, tag, otp_key_bits)

        self.rounds_executed += 1
        self.total_otp_bits_consumed += self.cfg.tau_otp_bits
        msg_bits = max(len(transcript_alice), len(transcript_bob)) * 8
        eps_r = self.theoretical_eps_round(self.cfg, msg_bits=msg_bits)
        self.eps_cumulative_sum += eps_r
        record = AuthRoundRecord(
            round_index=round_idx,
            direction=direction,
            message_bits=msg_bits,
            otp_bits_consumed=self.cfg.tau_otp_bits,
            verified=ok,
            eps_round=eps_r,
            eps_cumulative=self.eps_cumulative_sum,
        )
        return ok, record
