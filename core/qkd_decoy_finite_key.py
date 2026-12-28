"""Dự toán khóa hữu hạn cho BB84 ba cường độ, dùng số đếm kỳ vọng.

Tham khảo Lim et al. (2014), Phys. Rev. A 89, 022307, arXiv:1311.7129.
Hàm chỉ trả về số liệu thống kê và độ dài ước tính, không sinh khóa thực.
Trong mô hình kênh đối xứng, cơ sở X tạo khóa và Z ước lượng lỗi pha.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Integral, Real

from config import QkdDecoyConfig


def _integer(name: str, value: int, minimum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} phải là số nguyên từ {minimum} trở lên.")


def _validate(cfg, distance, pulses, raman, fee, loss, duty):
    _integer("Số xung", pulses, 1)
    _integer("Phí mặt nạ", fee, 0)
    probabilities = (cfg.p_mu1, cfg.p_mu2, cfg.p_mu3)
    values = (
        distance, raman, loss, duty, *probabilities, cfg.mu1, cfg.mu2, cfg.mu3,
        cfg.p_x_basis, cfg.f_ec, cfg.rep_rate_hz, cfg.eps_sec, cfg.eps_cor,
        cfg.alpha_qkd_db_km, cfg.p_dark_per_gate, cfg.e_misalignment, cfg.eta_det,
    )
    if any(isinstance(x, bool) or not isinstance(x, Real) or not math.isfinite(x) for x in values):
        raise ValueError("Các thông số phải là số hữu hạn.")
    if min(distance, loss, cfg.alpha_qkd_db_km, raman, cfg.p_dark_per_gate) < 0:
        raise ValueError("Cự ly, suy hao và xác suất nhiễu phải không âm.")
    if raman + cfg.p_dark_per_gate > 0.5:
        raise ValueError("Tổng xác suất nền mỗi đầu dò vượt miền của mô hình hai đầu dò.")
    if not (0 <= cfg.e_misalignment <= 0.5 and 0 <= cfg.eta_det <= 1 and 0 <= duty <= 1):
        raise ValueError("Kiểm tra sai lệch quang, hiệu suất đầu thu và tỷ lệ hoạt động.")
    if cfg.f_ec < 1 or cfg.rep_rate_hz <= 0:
        raise ValueError("Hệ số sửa lỗi phải từ 1 trở lên và tốc độ phát phải dương.")
    if not all(0 < x < 1 for x in (cfg.p_x_basis, cfg.eps_sec, cfg.eps_cor)):
        raise ValueError("Xác suất chọn X và các tham số epsilon phải nằm trong (0, 1).")
    if not (cfg.mu1 > cfg.mu2 + cfg.mu3 and cfg.mu2 > cfg.mu3 >= 0):
        raise ValueError("Cường độ cần thỏa μ₁ > μ₂ + μ₃ và μ₂ > μ₃ ≥ 0.")
    if min(probabilities) <= 0 or not math.isclose(sum(probabilities), 1, abs_tol=1e-12):
        raise ValueError("Các xác suất chọn cường độ phải dương và có tổng bằng 1.")


def binary_entropy(p: float) -> float:
    """Entropy nhị phân h_2(p) = -p log2(p) - (1-p) log2(1-p)."""
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return float(-p * math.log2(p) - (1.0 - p) * math.log2(1.0 - p))


@dataclass
class FiniteKeyMetrics:
    distance_km: float
    total_pulses: int
    p_bg_per_detector: float
    qber_x: float
    qber_z: float
    n_x_total: float
    s_x_0_lower: float
    s_x_1_lower: float
    phi_x_upper: float
    leak_ec_bits: float
    raw_secret_key_bits: int
    auth_otp_cost_bits: int
    net_secret_key_bits: int
    secret_key_rate_bps: float
    auth_overhead_percent: float
    n_z_total: float = 0.0
    insufficient_samples: bool = False


def _gamma_lim2014(a: float, b: float, c: float, d: float) -> float:
    """
    Độ lệch do lấy mẫu không hoàn lại theo Lim et al. (PRA 89, 022307, 2014), Eq. (5):
        gamma(a, b, c, d) = sqrt( ((c+d)*(1-b)*b / (c*d*ln(2))) * log2( (c+d)/(c*d*(1-b)*b) * 1/a^2 ) )
    """
    if c <= 0.0 or d <= 0.0 or b <= 0.0 or b >= 1.0:
        return 0.5
    prefactor = ((c + d) * (1.0 - b) * b) / (c * d * math.log(2.0))
    arg = ((c + d) / (c * d * (1.0 - b) * b)) * (1.0 / (a * a))
    if arg <= 1.0:
        return 0.0
    return math.sqrt(prefactor * math.log2(arg))


def compute_decoy_bb84_finite_key(
    distance_km: float,
    total_pulses: int,
    cfg: QkdDecoyConfig,
    p_raman_per_detector: float = 0.0,
    auth_otp_cost_bits: int = 64,
    extra_loss_db: float = 0.0,
    duty_cycle_factor: float = 1.0,
) -> FiniteKeyMetrics:
    """
    Ước lượng độ dài từ số đếm kỳ vọng theo cấu hình đã cho.

    Khi thiếu mẫu, phi_x_upper = 0.5 là giá trị thay thế nội bộ. Không hiển thị
    như tỷ lệ quan sát. Giá trị qber_x, qber_z cũng là 0.5 khi mẫu số bằng 0.
    Phí chỉ bao gồm các bit mặt nạ giả định cần bù, không gồm chi phí đăng ký.
    """
    _validate(cfg, distance_km, total_pulses, p_raman_per_detector,
              auth_otp_cost_bits, extra_loss_db, duty_cycle_factor)
    total_pulses = int(total_pulses)
    auth_otp_cost_bits = int(auth_otp_cost_bits)
    p_bg = cfg.p_dark_per_gate + p_raman_per_detector
    total_loss_db = cfg.alpha_qkd_db_km * distance_km + extra_loss_db
    eta_sys = cfg.eta_det * (10.0 ** (-total_loss_db / 10.0))

    mus = (cfg.mu1, cfg.mu2, cfg.mu3)
    probs = (cfg.p_mu1, cfg.p_mu2, cfg.p_mu3)
    p_x = cfg.p_x_basis
    p_z = 1.0 - p_x

    # Xác suất nguồn phát 0 hoặc 1 photon (tau_0, tau_1) theo Eq. (3)
    tau_0 = sum(pk * math.exp(-k) for k, pk in zip(mus, probs))
    tau_1 = sum(pk * k * math.exp(-k) for k, pk in zip(mus, probs))

    # Số lượt phát hiện và số lỗi kỳ vọng với từng cường độ k ở hai cơ sở X và Z
    # Mô hình kênh quang đối xứng dùng trong dự toán
    #   D_k = 1 - (1 - 2*p_bg) * exp(-eta_sys * k)
    #   E_k * D_k = p_bg + e_mis * (1 - exp(-eta_sys * k))
    n_x_k = {}
    n_z_k = {}
    m_x_k = {}
    m_z_k = {}
    for k, pk in zip(mus, probs):
        d_k = 1.0 - (1.0 - 2.0 * p_bg) * math.exp(-eta_sys * k)
        d_k = min(1.0, max(0.0, d_k))
        e_d_k = p_bg + cfg.e_misalignment * (1.0 - math.exp(-eta_sys * k))
        e_d_k = min(0.5 * d_k, max(0.0, e_d_k))

        n_sent_x = total_pulses * (p_x ** 2) * pk
        n_sent_z = total_pulses * (p_z ** 2) * pk
        n_x_k[k] = n_sent_x * d_k
        n_z_k[k] = n_sent_z * d_k
        m_x_k[k] = n_sent_x * e_d_k
        m_z_k[k] = n_sent_z * e_d_k

    n_x = sum(n_x_k.values())
    n_z = sum(n_z_k.values())
    m_x = sum(m_x_k.values())
    m_z = sum(m_z_k.values())

    qber_x = (m_x / n_x) if n_x > 0 else 0.5
    qber_z = (m_z / n_z) if n_z > 0 else 0.5

    if n_x <= 1.0 or n_z <= 1.0:
        return FiniteKeyMetrics(
            distance_km=distance_km,
            total_pulses=total_pulses,
            p_bg_per_detector=p_bg,
            qber_x=qber_x,
            qber_z=qber_z,
            n_x_total=n_x,
            s_x_0_lower=0.0,
            s_x_1_lower=0.0,
            phi_x_upper=0.5,
            leak_ec_bits=0.0,
            raw_secret_key_bits=0,
            auth_otp_cost_bits=auth_otp_cost_bits,
            net_secret_key_bits=0,
            secret_key_rate_bps=0.0,
            auth_overhead_percent=0.0,
            n_z_total=n_z,
            insufficient_samples=True,
        )

    # Biên dao động Hoeffding (Lim et al., 2014 Eqs. 2-4): delta(n, eps_sec/21)
    log_term = math.log(21.0 / cfg.eps_sec)
    delta_nx = math.sqrt(0.5 * n_x * log_term)
    delta_nz = math.sqrt(0.5 * n_z * log_term)
    delta_mz = math.sqrt(0.5 * max(m_z, 1e-12) * log_term)

    def n_pm(counts_map, delta_val, k, pk, sign):
        return (math.exp(k) / pk) * max(0.0, counts_map[k] + sign * delta_val)

    mu1, mu2, mu3 = mus
    p1, p2, p3 = probs

    # 1. Cận dưới số sự kiện chân không s_{X,0} va s_{Z,0} (Eq. 2)
    nx_m3_minus = n_pm(n_x_k, delta_nx, mu3, p3, -1.0)
    nx_m2_plus = n_pm(n_x_k, delta_nx, mu2, p2, +1.0)
    s_x_0 = max(0.0, tau_0 * (mu2 * nx_m3_minus - mu3 * nx_m2_plus) / (mu2 - mu3))

    nz_m3_minus = n_pm(n_z_k, delta_nz, mu3, p3, -1.0)
    nz_m2_plus = n_pm(n_z_k, delta_nz, mu2, p2, +1.0)
    s_z_0 = max(0.0, tau_0 * (mu2 * nz_m3_minus - mu3 * nz_m2_plus) / (mu2 - mu3))

    # 2. Cận dưới số sự kiện đơn photon s_{X,1} va s_{Z,1} (Eq. 3)
    denom_s1 = mu1 * (mu2 - mu3) - (mu2 ** 2 - mu3 ** 2)
    nx_m2_minus = n_pm(n_x_k, delta_nx, mu2, p2, -1.0)
    nx_m3_plus = n_pm(n_x_k, delta_nx, mu3, p3, +1.0)
    nx_m1_plus = n_pm(n_x_k, delta_nx, mu1, p1, +1.0)
    s_x_1 = max(
        0.0,
        (tau_1 * mu1 / denom_s1)
        * (
            nx_m2_minus
            - nx_m3_plus
            - ((mu2 ** 2 - mu3 ** 2) / (mu1 ** 2)) * (nx_m1_plus - s_x_0 / tau_0)
        ),
    )

    nz_m2_minus = n_pm(n_z_k, delta_nz, mu2, p2, -1.0)
    nz_m3_plus = n_pm(n_z_k, delta_nz, mu3, p3, +1.0)
    nz_m1_plus = n_pm(n_z_k, delta_nz, mu1, p1, +1.0)
    s_z_1 = max(
        0.0,
        (tau_1 * mu1 / denom_s1)
        * (
            nz_m2_minus
            - nz_m3_plus
            - ((mu2 ** 2 - mu3 ** 2) / (mu1 ** 2)) * (nz_m1_plus - s_z_0 / tau_0)
        ),
    )

    # 3. Cận trên số lỗi đơn photon v_{Z,1} (Eq. 4) và tỷ lệ lỗi pha phi_X (Eq. 5)
    mz_m2_plus = n_pm(m_z_k, delta_mz, mu2, p2, +1.0)
    mz_m3_minus = n_pm(m_z_k, delta_mz, mu3, p3, -1.0)
    v_z_1 = max(0.0, tau_1 * (mz_m2_plus - mz_m3_minus) / (mu2 - mu3))

    insufficient = False
    if s_x_1 <= 1.0 or s_z_1 <= 1.0:
        insufficient = True
        phi_x = 0.5
        raw_l = 0
        leak_ec = cfg.f_ec * n_x * binary_entropy(qber_x)
    else:
        e_z_1 = min(0.5, v_z_1 / s_z_1)
        phi_x = min(0.5, e_z_1 + _gamma_lim2014(cfg.eps_sec / 21.0, e_z_1, s_z_1, s_x_1))
        leak_ec = cfg.f_ec * n_x * binary_entropy(qber_x)
        # Eq. (1) trong Lim et al. (PRA 89, 022307, 2014): 6*log2(21/eps_sec) + log2(2/eps_cor)
        finite_sec_overhead = 6.0 * math.log2(21.0 / cfg.eps_sec) + math.log2(2.0 / cfg.eps_cor)
        raw_l_float = s_x_0 + s_x_1 * (1.0 - binary_entropy(phi_x)) - leak_ec - finite_sec_overhead
        raw_l = max(0, int(math.floor(raw_l_float)))

    net_l = max(0, raw_l - auth_otp_cost_bits)
    # Tốc độ bit dự kiến có xét tỷ lệ thời gian hoạt động.
    block_duration_s = total_pulses / cfg.rep_rate_hz
    skr_bps = (net_l / block_duration_s) * duty_cycle_factor if block_duration_s > 0 else 0.0
    auth_pct = (100.0 * auth_otp_cost_bits / raw_l) if raw_l > 0 else 0.0

    return FiniteKeyMetrics(
        distance_km=distance_km,
        total_pulses=total_pulses,
        p_bg_per_detector=p_bg,
        qber_x=qber_x,
        qber_z=qber_z,
        n_x_total=n_x,
        s_x_0_lower=s_x_0,
        s_x_1_lower=s_x_1,
        phi_x_upper=phi_x,
        leak_ec_bits=leak_ec,
        raw_secret_key_bits=raw_l,
        auth_otp_cost_bits=auth_otp_cost_bits,
        net_secret_key_bits=net_l,
        secret_key_rate_bps=skr_bps,
        auth_overhead_percent=auth_pct,
        n_z_total=n_z,
        insufficient_samples=insufficient,
    )


def find_min_pulses_for_positive_key(
    distance_km: float,
    cfg: QkdDecoyConfig,
    auth_otp_cost_bits: int = 64,
    p_raman_per_detector: float = 0.0,
    extra_loss_db: float = 0.0,
    max_pulses: int = 10**12,
) -> int | None:
    """Chia đôi theo số xung nguyên, giả sử đầu ra dương từ mốc tìm được trở đi.

    Kiểm tra cả giá trị giới hạn kể cả khi nó nằm giữa hai lần nhân đôi.
    """
    _integer("Trần số xung", max_pulses, 1)
    max_pulses = int(max_pulses)

    def positive(n):
        return compute_decoy_bb84_finite_key(
            distance_km=distance_km, total_pulses=n, cfg=cfg,
            p_raman_per_detector=p_raman_per_detector,
            auth_otp_cost_bits=auth_otp_cost_bits, extra_loss_db=extra_loss_db,
        ).net_secret_key_bits > 0

    lo, hi = 1, min(1000, max_pulses)
    while not positive(hi):
        if hi == max_pulses:
            return None
        lo, hi = hi + 1, min(2 * hi, max_pulses)
    while lo < hi:
        mid = (lo + hi) // 2
        if positive(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo
