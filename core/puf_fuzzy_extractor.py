"""
puf_fuzzy_extractor.py — Phan he PLA-1: Hardware Root-of-Trust (PUF + Fuzzy Extractor + OTP-KDC).

Mô hình tham khảo. Dữ liệu giả lập có thể tái lập, không dùng làm khóa thật.
  1. Golay [23, 12, 7] Code-Offset Fuzzy Extractor & Leftover Hash Lemma:
     Dodis, Ostrovsky, Reyzin, Smith, SIAM J. Comput. 38(1), 97-139 (2008).
     - Moi khoi 23 bit sua duoc chinh xac toi da t = 3 loi (ma HOAN HAO: 2^11 = 2048 syndrome).
     - Cận trên tổn thất min-entropy trung bình mỗi khối là (n - k) = 11 bit (hoặc 57 bit với
       ma ghep Lap-3 + Golay [69, 12] cho moi truong nhiet do khac nghiet).
  2. Tich hop PUF vao QKD Network voi KDC bao ve CSDL CRP bang OTP:
     Nikolopoulos & Fischlin, Applied Sciences 14(1):464 (2024) [arXiv:2302.07623].
     - KDC khong luu dap ung ro k_j^(u), chi luu khoa to hop K_j^(u) = k_j^(Mu) XOR k_j^(u).
     - Mỗi thử thách chỉ được cấp một lần trong vòng đời của đối tượng KDC.
  3. Mo hinh chuyen mach dong N nut: Konteli et al., OFC (2026) [arXiv:2510.17552].
"""

from __future__ import annotations

import math
from functools import lru_cache
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple

import numpy as np

from config import PufConfig


class BinaryGolay2312:
    """
    Bo ma hoa va giai ma chinh xac Ma Golay Nhi phan Hoan hao [23, 12, 7].

    Da thuc sinh chuan: g(x) = x^11 + x^9 + x^7 + x^6 + x^5 + x + 1
    Tinh chat toan hoc:
      - n = 23, k = 12, d_min = 7, kha nang sua loi t = 3 bit/khoi.
      - Tong so mau loi trong so <= 3: C(23,0)+C(23,1)+C(23,2)+C(23,3) = 2048 = 2^11.
      - Do do bang tra cuu syndrome (2048 muc) giai ma CHINH XAC 100% moi mau loi <= 3 bit.
    """

    # Da thuc sinh g(x) = x^11 + x^9 + x^7 + x^6 + x^5 + x + 1 (bac 11 -> 12 he so)
    GEN_POLY_BITS = np.array([1, 0, 1, 0, 1, 1, 1, 0, 0, 0, 1, 1], dtype=np.uint8)

    def __init__(self):
        self.n = 23
        self.k = 12
        self.r = 11
        self.t = 3
        self.G, self.H = self._build_systematic_matrices()
        self._syndrome_weights = (1 << np.arange(self.r - 1, -1, -1, dtype=np.int32))
        self._syndrome_table = self._build_syndrome_table()

    def _poly_mod(self, dividend: np.ndarray, divisor: np.ndarray) -> np.ndarray:
        rem = dividend.copy()
        dlen = len(divisor)
        for i in range(len(rem) - dlen + 1):
            if rem[i] == 1:
                rem[i : i + dlen] ^= divisor
        return rem[-(dlen - 1) :]

    def _build_systematic_matrices(self) -> Tuple[np.ndarray, np.ndarray]:
        """Xay dung ma tran sinh he thong G = [I_12 | P] va ma tran kiem tra H = [P^T | I_11]."""
        P = np.zeros((self.k, self.r), dtype=np.uint8)
        for i in range(self.k):
            msg_poly = np.zeros(self.n, dtype=np.uint8)
            msg_poly[i] = 1  # tuong ung x^(22 - i)
            P[i, :] = self._poly_mod(msg_poly, self.GEN_POLY_BITS)
        G = np.hstack([np.eye(self.k, dtype=np.uint8), P])
        H = np.hstack([P.T, np.eye(self.r, dtype=np.uint8)])
        return G, H

    def _syndrome_to_int(self, syn: np.ndarray) -> int:
        return int(np.dot(syn.astype(np.int32), self._syndrome_weights))

    def _build_syndrome_table(self) -> Dict[int, np.ndarray]:
        """Xay dung bang tra cuu day du 2048 syndrome -> vector loi trong so 0..3."""
        table: Dict[int, np.ndarray] = {}
        zero_err = np.zeros(self.n, dtype=np.uint8)
        table[0] = zero_err
        # Trong so 1
        for i in range(self.n):
            e = np.zeros(self.n, dtype=np.uint8)
            e[i] = 1
            table[self._syndrome_to_int((self.H @ e) & 1)] = e
        # Trong so 2
        for i in range(self.n):
            for j in range(i + 1, self.n):
                e = np.zeros(self.n, dtype=np.uint8)
                e[i] = 1
                e[j] = 1
                table[self._syndrome_to_int((self.H @ e) & 1)] = e
        # Trong so 3
        for i in range(self.n):
            for j in range(i + 1, self.n):
                for l in range(j + 1, self.n):
                    e = np.zeros(self.n, dtype=np.uint8)
                    e[i] = 1
                    e[j] = 1
                    e[l] = 1
                    table[self._syndrome_to_int((self.H @ e) & 1)] = e
        return table

    def encode(self, msg12: np.ndarray) -> np.ndarray:
        """Ma hoa 12 bit thong tin -> 23 bit tu ma."""
        return ((msg12 @ self.G) & 1).astype(np.uint8)

    def decode(self, word23: np.ndarray) -> np.ndarray:
        """Giai ma 23 bit co nhieu -> 23 bit tu ma da sua loi (chinh xac neu <= 3 loi)."""
        syn = (self.H @ word23) & 1
        err = self._syndrome_table[self._syndrome_to_int(syn)]
        return np.bitwise_xor(word23, err)


@lru_cache(maxsize=1)
def _golay():
    """Only the fixed codebook is shared. No observations or keys are cached."""
    codec = BinaryGolay2312()
    for array in (codec.G, codec.H, codec._syndrome_weights, *codec._syndrome_table.values()):
        array.setflags(write=False)
    return codec


def _bit_vector(x, length):
    a = np.asarray(x)
    if a.shape != (length,) or not np.all((a == 0) | (a == 1)):
        raise ValueError(f"Cần một chuỗi gồm đúng {length} bit.")
    return a.astype(np.uint8, copy=False)


def _validate_rate(rate):
    if not 0 <= rate <= 0.5:
        raise ValueError("BER phải nằm trong đoạn 0 đến 0,5.")


class SiliconSramPuf:
    """
    Mo hinh vat ly SRAM-PUF (tuong tu chip Cypress CY62256NLL trong Konteli et al., OFC 2026).

    Moi te bao SRAM i co do lech dien ap nguong che tao co dinh (quenched disorder):
        V_th[i] ~ Normal(0, sigma_process^2)
    Khi doc o moi truong co nhieu nhiet / lao hoa (nhieu Gaussian sigma_noise):
        bit_out[i] = 1 if (V_th[i] + noise[i]) >= 0 else 0
    Xac suat lat bit noi tai (intra-chip BER):
        p_intra = (1/pi) * arctan(sigma_noise / sigma_process)
    (ket qua giai tich chinh xac cho 2 bien Gaussian doc lap co trung binh 0!).
    """

    def __init__(self, device_id: str, num_cells: int = 16384, seed: int | None = None, sigma_process: float = 1.0):
        if not device_id or num_cells <= 0 or not math.isfinite(sigma_process) or sigma_process <= 0:
            raise ValueError("Thiếu tên chip hoặc cấu hình chip không hợp lệ.")
        self.device_id = device_id
        self.num_cells = num_cells
        self.sigma_process = sigma_process
        rng = np.random.default_rng(seed)
        self._vth = rng.normal(0.0, sigma_process, size=num_cells)

    @staticmethod
    def sigma_noise_for_ber(target_ber: float, sigma_process: float = 1.0) -> float:
        """Tinh sigma_noise chinh xac de dat xac suat lat bit p_intra = target_ber."""
        if target_ber <= 0.0:
            return 0.0
        if target_ber >= 0.5:
            return 1e9
        return sigma_process * math.tan(math.pi * target_ber)

    def query(
        self,
        challenge_id: int,
        num_bits: int,
        target_ber: float = 0.0,
        rng: np.random.Generator | None = None,
    ) -> np.ndarray:
        """Truy van PUF bang challenge_id -> chon tap con te bao va doc ra num_bits."""
        _validate_rate(target_ber)
        if num_bits < 1 or num_bits > self.num_cells:
            raise ValueError(f"num_bits={num_bits} vuot qua so te bao PUF ({self.num_cells}).")
        idx_rng = np.random.default_rng(challenge_id * 2654435761 & 0xFFFFFFFF)
        cell_indices = idx_rng.choice(self.num_cells, size=num_bits, replace=False)
        v = self._vth[cell_indices]
        if target_ber > 0.0:
            noise_rng = rng if rng is not None else np.random.default_rng()
            sigma_n = self.sigma_noise_for_ber(target_ber, self.sigma_process)
            v = v + noise_rng.normal(0.0, sigma_n, size=num_bits)
        return (v >= 0.0).astype(np.uint8)


@dataclass
class FuzzyHelperData:
    """Du lieu tro giup cong khai P = (sketch, toeplitz_seed) cua Fuzzy Extractor."""
    sketch_bits: np.ndarray
    extractor_seed: np.ndarray
    num_blocks: int
    raw_bits_required: int
    residual_min_entropy_bits: float


class PufFuzzyExtractor:
    """
    Fuzzy Extractor xay dung theo Code-Offset Secure Sketch (Dodis et al., 2008):
      - Golay [23, 12, 7] sửa đến 3 lỗi / 23 bit. Dự trù mất đến 11 bit entropy/khối.
      - Che do nhieu cao (use_repetition_3=True): Ma ghep Repetition-3 + Golay [23, 12, 7]
        -> 69 bit PUF thô / khối 12 bit tin. Xác suất khôi phục phụ thuộc BER và số khối.
      - Toeplitz dùng ngân sách entropy theo Leftover Hash Lemma. Nguồn entropy và
        hạt giống độc lập là giả định khi tính ngân sách, chưa kiểm chứng trên chip.
    """

    def __init__(self, cfg: PufConfig):
        self.cfg = cfg
        if (cfg.output_key_bits < 1 or cfg.extractor_sec_bits < 0
                or not 0 < cfg.min_entropy_per_bit <= 1):
            raise ValueError("Cấu hình trích xuất không hợp lệ.")
        self.golay = _golay()
        self.rep = 3 if cfg.use_repetition_3 else 1
        self.block_raw_bits = self.golay.n * self.rep  # 23 hoac 69
        # Mat mat min-entropy toi da tren moi khoi (Dodis et al. 2008):
        #   n_block - k_block là số bit chỉ lớp kề của mã tuyến tính.
        self.leak_per_block = self.block_raw_bits - self.golay.k  # 11 hoac 57
        # Min-entropy con lai moi khoi (voi ty le min-entropy tho h_min):
        # Luu y: voi rep=3, 3 bit PUF doc lap co tong 3*h_min bit entropy, nhung lap 3 chi
        # giu 1 bit tin -> leakage = 69 - 12 = 57 bit. De residual > 0, can 69*h_min > 57
        # <=> h_min > 57/69 = 0.8261 (voi h_min = 0.90 -> residual = 5.1 bit/khoi!).
        self.residual_entropy_per_block = (
            self.block_raw_bits * cfg.min_entropy_per_bit - self.leak_per_block
        )
        if self.residual_entropy_per_block <= 0:
            raise ValueError(
                f"Min-entropy PUF ({cfg.min_entropy_per_bit}) qua thap de bu chi phi sua loi!"
            )

        # Theo Leftover Hash Lemma: H_tilde_inf >= L_out + 2*log2(1/eps_ext)
        required_entropy = cfg.output_key_bits + 2 * cfg.extractor_sec_bits
        self.num_blocks = math.ceil(required_entropy / self.residual_entropy_per_block)
        self.raw_bits_required = self.num_blocks * self.block_raw_bits
        self.total_residual_entropy = self.num_blocks * self.residual_entropy_per_block

    def _encode_concatenated(self, msg_blocks: np.ndarray) -> np.ndarray:
        """Ma hoa (num_blocks x 12) bit -> mang tu ma do dai raw_bits_required."""
        codewords = (msg_blocks @ self.golay.G) & 1
        if self.rep > 1:
            codewords = np.repeat(codewords, self.rep, axis=1)
        return codewords.reshape(-1)

    def _decode_concatenated(self, noisy_codewords: np.ndarray) -> np.ndarray:
        """Giai ma mang raw_bits_required -> mang tu ma da sua loi (num_blocks x 23)."""
        blocks = noisy_codewords.reshape(self.num_blocks, self.golay.n, self.rep)
        if self.rep > 1:
            # Quyet dinh da so (Majority Vote) tren moi nhom 3 bit
            reduced = (blocks.sum(axis=2) >= 2).astype(np.uint8)
        else:
            reduced = blocks[:, :, 0]
        # Giai ma Golay [23, 12, 7] -> lay lai 12 bit thong tin he thong
        recovered_codewords = np.array([self.golay.decode(b) for b in reduced], dtype=np.uint8)
        if self.rep > 1:
            recovered_full = np.repeat(recovered_codewords, self.rep, axis=1)
        else:
            recovered_full = recovered_codewords
        return recovered_full.reshape(-1)

    @staticmethod
    def _toeplitz_extract(input_bits: np.ndarray, seed_bits: np.ndarray, out_len: int) -> np.ndarray:
        """Trich xuat khoa deu bang ma tran Toeplitz (Leftover Hash Lemma)."""
        # Each row is a contiguous window in the seed, with offsets in reverse
        # order. Correlation avoids allocating two dense 768 × 11523 arrays.
        # uint8 accumulation preserves parity even when it wraps modulo 256.
        if seed_bits.size != input_bits.size + out_len - 1:
            raise ValueError("Chiều dài hạt giống Toeplitz không đúng.")
        return (np.correlate(seed_bits, input_bits, "valid")[::-1] & 1).astype(np.uint8)

    def generate(
        self, raw_puf_bits: np.ndarray, rng: np.random.Generator | None = None
    ) -> Tuple[np.ndarray, FuzzyHelperData]:
        """
        Pha Dang ky (Gen): Nhan raw_puf_bits W -> sinh (Key K, Helper Data P).
          1. Chon chuoi ngau nhien r (num_blocks * 12 bit), ma hoa thanh tu ma C = Enc(r).
          2. Tinh Secure Sketch S = W XOR C (cong khai).
          3. Chon seed Toeplitz ngau nhien -> Key K = Toeplitz(W, seed) do dai output_key_bits.
        """
        rng = rng if rng is not None else np.random.default_rng()
        w = _bit_vector(raw_puf_bits, self.raw_bits_required)

        rand_msg = rng.integers(0, 2, size=(self.num_blocks, self.golay.k), dtype=np.uint8)
        codeword = self._encode_concatenated(rand_msg)
        sketch = np.bitwise_xor(w, codeword)

        seed_len = self.raw_bits_required + self.cfg.output_key_bits - 1
        ext_seed = rng.integers(0, 2, size=seed_len, dtype=np.uint8)
        key = self._toeplitz_extract(w, ext_seed, self.cfg.output_key_bits)

        helper = FuzzyHelperData(
            sketch_bits=sketch,
            extractor_seed=ext_seed,
            num_blocks=self.num_blocks,
            raw_bits_required=self.raw_bits_required,
            residual_min_entropy_bits=self.total_residual_entropy,
        )
        return key, helper

    def reproduce(self, noisy_puf_bits: np.ndarray, helper: FuzzyHelperData) -> np.ndarray:
        """
        Pha Tai tao (Rep): Nhan W' = W XOR e va Helper Data P -> khoi phuc dung Key K.
          1. Tinh C' = W' XOR S = (W XOR e) XOR (W XOR C) = C XOR e.
          2. Giai ma C_hat = Dec(C'). Neu so loi moi khoi nam trong kha nang sua -> C_hat = C.
          3. Khoi phuc W_hat = S XOR C_hat = W -> tinh K_hat = Toeplitz(W_hat, seed).
        """
        w_prime = _bit_vector(noisy_puf_bits, self.raw_bits_required)
        if (helper.raw_bits_required, helper.num_blocks) != (self.raw_bits_required, self.num_blocks):
            raise ValueError("Dữ liệu trợ giúp không thuộc cấu hình này.")
        sketch = _bit_vector(helper.sketch_bits, self.raw_bits_required)
        seed = _bit_vector(helper.extractor_seed, self.raw_bits_required + self.cfg.output_key_bits - 1)
        c_prime = np.bitwise_xor(w_prime, sketch)
        c_hat = self._decode_concatenated(c_prime)
        w_hat = np.bitwise_xor(sketch, c_hat)
        return self._toeplitz_extract(w_hat, seed, self.cfg.output_key_bits)

    def theoretical_failure_probability(self, raw_ber: float) -> float:
        """Probability of at least one decoding error under independent bit noise."""
        _validate_rate(raw_ber)
        if raw_ber <= 0.0:
            return 0.0
        # Sau majority vote 3 bit: p_eff = 3*p^2 - 2*p^3
        p_eff = (3.0 * (raw_ber ** 2) - 2.0 * (raw_ber ** 3)) if self.rep == 3 else raw_ber
        # Golay [23,12,7] that bai khi co >= 4 loi trong 23 bit
        p_block_bad = math.fsum(
            math.comb(23, j) * (p_eff ** j) * ((1.0 - p_eff) ** (23 - j))
            for j in range(4, 24)
        )
        return -math.expm1(self.num_blocks * math.log1p(-p_block_bad))


class OtpProtectedPufKdc:
    """
    Trung tam Phan phoi Khoa KDC dua tren PUF bao ve bang OTP (Nikolopoulos & Fischlin, 2024).

    Giả định và quy ước của phép mô phỏng:
      - KDC so huu mot PUF rieng `PUF_Mu` cho tung nut mang `u` (co lap hoan toan).
      - CSDL CRP KHONG luu khoa ro `k_j^(u)`, chi luu:
            joint_key = k_j^(Mu) XOR k_j^(u)   (OTP-encrypted)
      - Mỗi challenge_id đã cấp được loại khỏi kho trong lịch hiện tại.
      - Khi chuyen mach quang ket noi cap bat ky (Alice, Bob), KDC sinh khoa khoi tao
        K_AUT^(0) chung cho Alice va Bob ma khong can nap PSK tinh O(N^2)!
    """

    def __init__(self, puf_cfg: PufConfig, seed: int = 2026):
        self.puf_cfg = puf_cfg
        self.fe = PufFuzzyExtractor(puf_cfg)
        self._rng = np.random.default_rng(seed)
        self._kdc_pufs: Dict[str, SiliconSramPuf] = {}
        # crp_db[node_id][challenge_id] = (joint_key_otp, helper_node, helper_kdc)
        self._crp_db: Dict[str, Dict[int, Tuple[np.ndarray, FuzzyHelperData, FuzzyHelperData]]] = {}
        self._used_challenges: Dict[str, Set[int]] = {}

    def enroll_node(
        self, node_id: str, node_puf: SiliconSramPuf, num_challenges: int = 16
    ) -> List[int]:
        """Pha dang ky ngoai tuyen (Enrollment - 1 lan duy nhat khi trien khai nut QKD)."""
        if type(num_challenges) is not int or num_challenges < 1 or node_id != node_puf.device_id:
            raise ValueError("Cần đúng tên thiết bị và số thử thách nguyên dương.")
        if node_id in self._crp_db:
            raise ValueError("Nút đã đăng ký trong lịch này.")
        if self.fe.raw_bits_required > node_puf.num_cells:
            raise ValueError("Không đủ ô SRAM cho cấu hình đã chọn.")
        kdc_puf = SiliconSramPuf(
            device_id=f"KDC_M_{node_id}",
            num_cells=node_puf.num_cells,
            seed=int(self._rng.integers(1, 2**31 - 1)),
            sigma_process=self.puf_cfg.sigma_process,
        )
        self._kdc_pufs[node_id] = kdc_puf
        self._crp_db[node_id] = {}
        self._used_challenges[node_id] = set()

        enrolled_ids: List[int] = []
        for idx in range(1, num_challenges + 1):
            c_id = int(self._rng.integers(10_000, 999_999_999))
            while c_id in self._crp_db[node_id]:
                c_id += 1
            raw_node = node_puf.query(c_id, self.fe.raw_bits_required, target_ber=0.0)
            raw_kdc = kdc_puf.query(c_id, self.fe.raw_bits_required, target_ber=0.0)

            k_node, h_node = self.fe.generate(raw_node, rng=self._rng)
            k_kdc, h_kdc = self.fe.generate(raw_kdc, rng=self._rng)

            # Ma hoa OTP truoc khi luu CSDL (Nikolopoulos & Fischlin, 2024 Sec. Security)
            joint_otp = np.bitwise_xor(k_kdc, k_node)
            self._crp_db[node_id][c_id] = (joint_otp, h_node, h_kdc)
            enrolled_ids.append(c_id)
        return enrolled_ids

    def bootstrap_pairwise_auth_key(
        self,
        node_a_id: str,
        puf_a: SiliconSramPuf,
        node_b_id: str,
        puf_b: SiliconSramPuf,
        puf_ber_a: float = 0.02,
        puf_ber_b: float = 0.02,
    ) -> Tuple[np.ndarray, np.ndarray, bool, Dict[str, int]]:
        """
        Thiet lap dong khoa xac thuc ban dau K_AUT^(0) cho cap (Alice, Bob):
          1. KDC chon thu thach chua dung c_A cho Alice va c_B cho Bob, xoa khoi DB & blacklist.
          2. KDC khoi phuc k_A = joint_A XOR k_MA va k_B = joint_B XOR k_MB (cuc bo).
          3. KDC sinh khoa phien ngau nhien K_sess, gui cho Alice duoi dang (K_sess XOR k_A)
             va cho Bob duoi dang (K_sess XOR k_B) kem (c_A, helper_A) / (c_B, helper_B).
          4. Alice va Bob doc PUF cục bo (co nhieu nhiet BER) -> Fuzzy Extractor -> giai ma K_sess!
        """
        _validate_rate(puf_ber_a)
        _validate_rate(puf_ber_b)
        if node_a_id == node_b_id or (puf_a.device_id, puf_b.device_id) != (node_a_id, node_b_id):
            raise ValueError("Cần hai đầu khác nhau và đúng định danh.")
        if min(puf_a.num_cells, puf_b.num_cells) < self.fe.raw_bits_required:
            raise ValueError("Không đủ ô SRAM để xử lý phiên.")
        if not self._crp_db.get(node_a_id) or not self._crp_db.get(node_b_id):
            raise RuntimeError("Het CRP chua su dung cho nut Alice hoac Bob!")

        c_a = next(iter(self._crp_db[node_a_id].keys()))
        c_b = next(iter(self._crp_db[node_b_id].keys()))

        # Tiêu thụ mỗi lượt một lần trong đối tượng KDC này.
        joint_a, h_a, h_ma = self._crp_db[node_a_id].pop(c_a)
        joint_b, h_b, h_mb = self._crp_db[node_b_id].pop(c_b)
        self._used_challenges[node_a_id].add(c_a)
        self._used_challenges[node_b_id].add(c_b)

        # KDC khoi phuc k_A va k_B tu PUF rieng cua KDC
        raw_ma = self._kdc_pufs[node_a_id].query(c_a, self.fe.raw_bits_required, target_ber=0.0)
        raw_mb = self._kdc_pufs[node_b_id].query(c_b, self.fe.raw_bits_required, target_ber=0.0)
        k_ma = self.fe.reproduce(raw_ma, h_ma)
        k_mb = self.fe.reproduce(raw_mb, h_mb)
        k_a_kdc = np.bitwise_xor(joint_a, k_ma)
        k_b_kdc = np.bitwise_xor(joint_b, k_mb)

        # KDC sinh khoa khoi tao phien K_AUT^(0) va boc OTP gui cho Alice & Bob
        k_session = self._rng.integers(0, 2, size=self.puf_cfg.output_key_bits, dtype=np.uint8)
        enc_for_a = np.bitwise_xor(k_session, k_a_kdc)
        enc_for_b = np.bitwise_xor(k_session, k_b_kdc)

        # Tai nut Alice va Bob: doc PUF vat ly (co nhieu thuc te) va giai ma K_session
        noisy_a = puf_a.query(c_a, self.fe.raw_bits_required, target_ber=puf_ber_a, rng=self._rng)
        noisy_b = puf_b.query(c_b, self.fe.raw_bits_required, target_ber=puf_ber_b, rng=self._rng)
        k_a_local = self.fe.reproduce(noisy_a, h_a)
        k_b_local = self.fe.reproduce(noisy_b, h_b)

        key_alice = np.bitwise_xor(enc_for_a, k_a_local)
        key_bob = np.bitwise_xor(enc_for_b, k_b_local)
        matched = bool(np.array_equal(key_alice, key_bob) and np.array_equal(key_alice, k_session))

        meta = {
            "challenge_a": c_a,
            "challenge_b": c_b,
            "remaining_crps_a": len(self._crp_db[node_a_id]),
            "remaining_crps_b": len(self._crp_db[node_b_id]),
        }
        return key_alice, key_bob, matched, meta
