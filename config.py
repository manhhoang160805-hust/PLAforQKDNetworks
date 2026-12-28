"""
Các tham số minh họa của mô phỏng PLA-QKD. Đây là lựa chọn cho bài học,
chưa hiệu chuẩn theo phần cứng thực tế. Các mô hình tham khảo:
  - Decoy-State BB84 Finite-Key: Lim et al., Phys. Rev. A 89, 022307 (2014) [arXiv:1311.7129]
  - Wegman-Carter Ping-Pong Key Recycling: Kiktenko et al. (2020) [arXiv:1903.10237]
  - PUF-driven QKD Post-Processing: Nikolopoulos & Fischlin, Appl. Sci. 14(1):464 (2024) [arXiv:2302.07623]
  - Dynamic Switched QKDN + PUF: Konteli et al., OFC (2026) [arXiv:2510.17552]
  - OTDR Optical Fiber Reflectokey: Smirnov et al., Sensors 23(14):6390 (2023)
  - Spontaneous Raman Scattering (SpRS) Coexistence: Zischler et al. (2025/2026) [arXiv:2510.02807]
"""

from dataclasses import dataclass

# --- Hang so vat ly co ban (SI) ---
H_PLANCK = 6.62607015e-34      # J*s
K_BOLTZMANN = 1.380649e-23     # J/K
C_VACUUM = 2.99792458e8        # m/s
N_FIBER_GROUP = 1.4682         # Chiet suat nhom chuan soi SMF-28 (ITU-T G.652.D)
V_GROUP_FIBER = C_VACUUM / N_FIBER_GROUP  # ~2.0419e8 m/s


@dataclass(frozen=True)
class WegmanCarterConfig:
    """Tham so he bam pho quat Polynomial + Toeplitz + OTP (Kiktenko et al., 2020)."""
    w: int = 63
    prime_p: int = (1 << 63) + 29        # So nguyen to nho nhat > 2^63
    lam: int = 2                          # So nhanh bam da thuc doc lap
    tau_otp_bits: int = 64                # Do dai the xac thuc & khoa OTP moi vong (bit)
    max_msg_bits: int = 64 * 1024 * 1024  # 64 Mbits tong thong diep hau xu ly / vong


@dataclass(frozen=True)
class PufConfig:
    """Tham so PUF phan cung va Fuzzy Extractor (Golay [23,12,7] / Rep3-Golay [69,12])."""
    output_key_bits: int = 384            # Du cho L_rec (317 bit khi tau=64) + K_OTP_0 (64 bit)
    min_entropy_per_bit: float = 0.90     # Gia su bias vat ly nhe (h_min < 1.0)
    extractor_sec_bits: int = 40          # Leftover Hash Lemma: eps_ext = 2^-40 (can +80 bit du phong)
    use_repetition_3: bool = True         # Ket hop lap 3 + Golay [23,12,7] chong nhieu nhiet do cao
    sigma_process: float = 1.0            # Do lech chuan dien ap nguong che tao SRAM V_th


@dataclass(frozen=True)
class OpticalOtdrConfig:
    """Tham so vat ly soi quang ITU-T G.652.D va he do OTDR (Smirnov et al., 2023)."""
    fiber_length_km: float = 20.0         # Chieu dai tuyen soi (km)
    spatial_step_m: float = 5.0           # Buoc roi rac hoa khong gian dz (m)
    pulse_duration_ns: float = 500.0      # Do rong xung do OTDR tau_p (ns) -> cua so ~51 m
    alpha_c_db_km: float = 0.20           # Suy hao soi G.652.D tai 1550/1625 nm (dB/km)
    alpha_o_db_km: float = 0.34           # Suy hao soi G.652.D tai O-band 1310 nm (dB/km)
    otdr_wavelength_nm: float = 1625.0    # Buoc song giam sat L-band (tranh giao thoa QKD)
    num_pulses_avg: int = 1024            # So xung trung binh hoa khu nhieu (2^10 theo Smirnov 2023)
    receiver_noise_db_single: float = 0.35  # Nhieu bo thu don xung (dB) -> sau 1024 xung ~0.011 dB
    temp_kelvin: float = 300.0            # Nhiet do soi quang (K)
    raman_slope_cR: float = 0.0286        # 1/(W*km*THz), bang I Zischler et al. (2025)
    raman_peak_df_thz: float = 13.2       # Dinh loi Raman soi silica ~13.2 THz


@dataclass(frozen=True)
class QkdDecoyConfig:
    """Cấu hình ví dụ cho BB84 ba cường độ, tham khảo Lim et al. (2014)."""
    mu1: float = 0.60                     # Cuong do xung tin hieu (signal)
    mu2: float = 0.18                     # Cuong do xung moi yeu (weak decoy)
    mu3: float = 0.00                     # Cuong do xung chan khong (vacuum decoy)
    p_mu1: float = 0.55                   # Xac suat phat signal
    p_mu2: float = 0.30                   # Xac suat phat weak decoy
    p_mu3: float = 0.15                   # Xac suat phat vacuum decoy (du mau cho Hoeffding)
    p_x_basis: float = 0.75               # Xac suat chon co so X (can bang Z-basis uoc luong pha)
    eta_det: float = 0.20                 # Hieu suat luong tu dau thu SPAD/SNSPD (20%)
    p_dark_per_gate: float = 1.0e-6       # Xac suat dem toi moi cua so thu (1 detector)
    e_misalignment: float = 0.015         # Sai lech quang hoc he thong (1.5%)
    f_ec: float = 1.16                    # He so hieu suat ma sua loi LDPC
    eps_sec: float = 1.0e-10              # Tham so bao mat bi mat (secrecy)
    eps_cor: float = 1.0e-15              # Tham so dung dan (correctness)
    rep_rate_hz: float = 1.0e8            # Tan so phat xung 100 MHz
    gate_width_ns: float = 1.0            # Do rong cua so thu photon (1 ns)
    filter_bw_ghz: float = 100.0          # Bang thong bo loc quang WDM tai dau thu (100 GHz ~ 0.8 nm)
    alpha_qkd_db_km: float = 0.20         # Suy hao tai buoc song QKD (mac dinh C-band 1550 nm)
    qkd_wavelength_nm: float = 1550.0     # Buoc song kenh luong tu
