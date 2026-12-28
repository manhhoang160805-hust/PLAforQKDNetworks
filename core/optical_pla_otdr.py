"""
optical_pla_otdr.py — Phan he PLA-2: Giam sat & Xac thuc Kenh Quang bang Dau van tay Soi quang OTDR
va Mo hinh Cong sinh Tan xa Raman Tu phat (SpRS).

Can cu chinh thong:
  1. Mo hinh vat ly OTDR Rayleigh Backscattering "Reflectokey":
     Smirnov et al., "An Optical-Fiber-Based Key for Remote Authentication of Users and
     Optical Fiber Lines", Sensors 23(14):6390 (2023) [doi:10.3390/s23146390], Eqs. (10)-(12).
  2. Thuoc do danh gia dau van tay quang (XCOR-C, Euclidean Distance):
     Goki et al., "Optical Systems Identification through Rayleigh Backscattering",
     Sensors 23(11):5269 (2023) [doi:10.3390/s23115269], Eqs. (2)-(3).
  3. Mo hinh nhieu Tan xa Raman Tu phat (SpRS) khi ghep kenh co dien/OTDR chung soi QKD:
     Zischler et al., "Accurate and Effective Model for Coexistence of Classical and Quantum
     Signals In Optical Fibers", arXiv:2510.02807 (2025/2026), Eqs. (8)-(10), Table I.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np

from config import (
    C_VACUUM,
    H_PLANCK,
    K_BOLTZMANN,
    OpticalOtdrConfig,
    V_GROUP_FIBER,
)


def db_per_km_to_neper_per_m(alpha_db_km: float) -> float:
    """Chuyen he so suy hao (dB/km) sang Neper/m: alpha_Np = alpha_dB * ln(10) / 10 / 1000."""
    return (alpha_db_km * math.log(10.0) / 10.0) / 1000.0


def silica_raman_gain_efficiency(delta_f_thz: float, c_r: float = 0.0286, peak_df: float = 13.2) -> float:
    """
    Xap xi pho he so loi Raman g_R(Delta f) [1/(W*km)] cua soi silica SMF-28.
      - Vung tang tuyen tinh (0 < df <= 13.2 THz): g_R(df) = c_R * df voi c_R = 0.0286
        tu Bang I cua Zischler et al., arXiv:2510.02807 (2025).
      - Vung sau dinh (df > 13.2 THz): xap xi hai doan ham mu (he so 0.95 va 0.18) de mo phong
        duoi da phonon; tai do lech tan lon (~44.36 THz giua 1310 nm va 1625 nm) can pho do
        thuc nghiem de xac nhan do chinh xac tuyet doi.
    """
    df = abs(delta_f_thz)
    if df <= 0.0:
        return 0.0
    g_peak = c_r * peak_df
    if df <= peak_df:
        return c_r * df
    if df <= 15.5:
        # Suon doc nhanh ngay sau dinh 13.2 THz
        return g_peak * math.exp(-0.95 * (df - peak_df))
    # Duoi da phonon o do lech tan so lon (vi du O-band 1310 nm vs C/L-band 1550-1625 nm)
    g_155 = g_peak * math.exp(-0.95 * (15.5 - peak_df))
    return g_155 * math.exp(-0.18 * (df - 15.5))


def compute_sprs_coexistence_noise(
    fiber_length_km: float,
    probe_avg_power_dbm: float,
    qkd_wavelength_nm: float,
    probe_wavelength_nm: float,
    filter_bw_ghz: float,
    detector_gate_ns: float,
    detector_eta: float,
    cfg: OpticalOtdrConfig,
    direction: str = "co",
) -> Dict[str, float | str]:
    """
    Uoc luong cong suat nhieu Tan xa Raman Tu phat (SpRS) va xac suat photon nhieu
    tren moi cua so thu QKD theo Zischler et al. (2025/2026), Eqs. (8)-(10):
      - eta_ih = (1 + Psi_ih) * h * f_q * B_s * g_R(df)   neu f_q < f_probe (Stokes)
      - eta_ih = Psi_ih       * h * f_q * B_s * g_R(df)   neu f_q > f_probe (Anti-Stokes)
      - Psi_ih = 1 / (exp(h*|f_q - f_probe| / (k_B * T)) - 1)
    """
    positive = (qkd_wavelength_nm, probe_wavelength_nm, filter_bw_ghz,
                detector_gate_ns, cfg.temp_kelvin, cfg.raman_peak_df_thz)
    nonnegative = (fiber_length_km, cfg.alpha_c_db_km, cfg.alpha_o_db_km, cfg.raman_slope_cR)
    if (not all(math.isfinite(v) and v > 0 for v in positive)
            or not all(math.isfinite(v) and v >= 0 for v in nonnegative)
            or not math.isfinite(probe_avg_power_dbm) or not 0 <= detector_eta <= 1):
        raise ValueError("Kiểm tra cự ly, bước sóng, băng lọc, nhiệt độ, công suất và hiệu suất thu.")
    f_q = C_VACUUM / (qkd_wavelength_nm * 1e-9)
    f_p = C_VACUUM / (probe_wavelength_nm * 1e-9)
    df_hz = abs(f_q - f_p)
    if df_hz == 0:
        raise ValueError("Mô hình Raman yêu cầu hai bước sóng phân biệt.")
    df_thz = df_hz * 1e-12
    bs_hz = filter_bw_ghz * 1e9

    # He so chiem phonon Bose-Einstein (Eq. 9)
    exponent = (H_PLANCK * df_hz) / (K_BOLTZMANN * cfg.temp_kelvin)
    psi = 1.0 / math.expm1(exponent) if exponent < 700.0 else 0.0

    g_r = silica_raman_gain_efficiency(df_thz, cfg.raman_slope_cR, cfg.raman_peak_df_thz)
    if f_q < f_p:
        # Stokes (buoc song QKD dai hon xung do -> nhieu lon hon nhieu!)
        eta_km = (1.0 + psi) * H_PLANCK * f_q * bs_hz * g_r
        regime = "Stokes"
    else:
        # Anti-Stokes (buoc song QKD ngan hon xung do, vi du 1310 nm vs 1625 nm -> nhieu rat thap!)
        eta_km = psi * H_PLANCK * f_q * bs_hz * g_r
        regime = "Anti-Stokes"

    # He so suy hao theo bang tan (Neper/km)
    alpha_q_db = cfg.alpha_o_db_km if qkd_wavelength_nm < 1400.0 else cfg.alpha_c_db_km
    alpha_p_db = cfg.alpha_o_db_km if probe_wavelength_nm < 1400.0 else cfg.alpha_c_db_km
    a_q = alpha_q_db * math.log(10.0) / 10.0
    a_p = alpha_p_db * math.log(10.0) / 10.0

    p_launch_w = 1e-3 * (10.0 ** (probe_avg_power_dbm / 10.0))
    L = fiber_length_km

    if direction == "co":
        if abs(a_q - a_p) < 1e-9:
            p_sprs_w = eta_km * p_launch_w * L * math.exp(-a_q * L)
        else:
            p_sprs_w = eta_km * p_launch_w * (math.exp(-a_p * L) - math.exp(-a_q * L)) / (a_q - a_p)
    elif direction == "counter":
        loss = a_q + a_p
        effective_km = -math.expm1(-loss * L) / loss if loss else L
        p_sprs_w = eta_km * p_launch_w * effective_km
    else:
        raise ValueError("direction phai la 'co' hoac 'counter'.")

    # Chuyen doi cong suat nhieu -> so photon trung binh / cua so thu & xac suat bam nhieu
    # (Chia doi do bo tach phan cuc PBS 2 dau thu doc lap trong BB84)
    photons_per_gate_total = (p_sprs_w * (detector_gate_ns * 1e-9)) / (H_PLANCK * f_q)
    p_raman_per_detector = -math.expm1(-0.5 * detector_eta * photons_per_gate_total)

    return {
        "regime": regime,
        "delta_f_thz": df_thz,
        "phonon_psi": psi,
        "eta_raman_per_km": eta_km,
        "p_sprs_w": p_sprs_w,
        "p_sprs_dbm": 10.0 * math.log10(p_sprs_w / 1e-3) if p_sprs_w > 0 else -math.inf,
        "p_raman_per_detector": p_raman_per_detector,
    }


@dataclass
class OpticalFiberSpan:
    """
    Mo hinh tuyen soi quang don mode G.652.D mang ho so bat dong nhat vi mo doc nhat
    (quenched silica refractive index & core-diameter fluctuations).
    """
    fiber_id: str
    length_km: float
    spatial_step_m: float
    z_grid_m: np.ndarray
    scattering_fluctuation: np.ndarray  # delta_f(z) ~ bien thien tan xa tuong doi quanh 1.0

    @classmethod
    def create_random_fiber(
        cls,
        fiber_id: str,
        cfg: OpticalOtdrConfig,
        seed: int | None = None,
        fluctuation_std: float = 0.045,
    ) -> "OpticalFiberSpan":
        """
        Tao mot tuyen soi quang vat ly co ho so tan xa Rayleigh ngau nhien nhung co dinh.
        Do lech chuan ~4.5% tao dao dong reflectogram co ~0.04-0.08 dB quanh duong suy hao
        tuyen tinh, phu hop voi ket qua do thuc nghiem tren soi SMF-28e cua Smirnov et al. (2023) Fig. 2b.
        """
        rng = np.random.default_rng(seed)
        n_pts = int(round((cfg.fiber_length_km * 1000.0) / cfg.spatial_step_m))
        z_grid = np.arange(n_pts, dtype=np.float64) * cfg.spatial_step_m
        # Pho khong gian rong (white spatial noise loc nhe theo do phan giai vat ly soi)
        raw_white = rng.normal(0.0, 1.0, size=n_pts)
        # Lam min nhe 2 diem de phan anh tinh lien tuc cua loi keo soi nhung van giu pho rong
        kernel = np.array([0.25, 0.50, 0.25])
        smooth = np.convolve(raw_white, kernel, mode="same")
        smooth = smooth / (np.std(smooth) + 1e-12) * fluctuation_std
        return cls(
            fiber_id=fiber_id,
            length_km=cfg.fiber_length_km,
            spatial_step_m=cfg.spatial_step_m,
            z_grid_m=z_grid,
            scattering_fluctuation=smooth,
        )


class OtdrPhysicalAuthenticator:
    """
    Bo xac thuc tang vat ly cho tuyen soi quang (PLA-2) su dung OTDR Reflectokey
    va kiem dinh gia thuyet nhi phan (GLRT & Pearson XCOR-C).
    """

    def __init__(self, cfg: OpticalOtdrConfig):
        self.cfg = cfg
        # Do rong cua so tich chap xung chu nhat trong mien khong gian: delta/2 = v_g * tau_p / 2
        # Theo Smirnov Eq. (11)-(12), tin hieu tan xa nguoc tich phan tren cua so ~ v_g * tau_p / 2
        pulse_spatial_m = 0.5 * V_GROUP_FIBER * (cfg.pulse_duration_ns * 1e-9)
        self.window_bins = max(3, int(round(pulse_spatial_m / cfg.spatial_step_m)))
        self.pulse_kernel = np.ones(self.window_bins, dtype=np.float64) / self.window_bins
        # Do lech chuan nhieu sau trung binh hoa M xung: sigma_avg = sigma_single / sqrt(M)
        self.noise_std_db = cfg.receiver_noise_db_single / math.sqrt(cfg.num_pulses_avg)
        self.alpha_np_m = db_per_km_to_neper_per_m(cfg.alpha_c_db_km)

    def measure_reflectokey(
        self,
        fiber: OpticalFiberSpan,
        rng: np.random.Generator | None = None,
        add_noise: bool = True,
        laser_power_jitter_db: float = 0.0,
        thermal_shift_deg_c: float = 0.0,
        tap_loss_db: float = 0.0,
        tap_position_ratio: float = 0.5,
        substitute_fraction: float = 0.0,
        impostor_fiber: OpticalFiberSpan | None = None,
    ) -> np.ndarray:
        """
        Mo phong phep do OTDR theo Smirnov et al. (2023), Eq. (11)-(12) va trich xuat Reflectokey:
          1. Tinh ho so tan xa hieu dung r(z) = 1 + delta(z) (co xet trau soi / dich nhiet).
          2. Nhan suy hao hai chieu exp(-2 * alpha * z) va suy hao cuc bo neu co tan cong trich quang (tap).
          3. Tich chap voi bao xung chu nhat F(2z - v_g*t) -> chuyen sang dB (10*log10(P_s)).
          4. Cong nhieu bo thu + dao dong cong suat nguon laser (jitter dB).
          5. Tru xu huong suy hao tuyen tinh danh dinh -> thu vector dau van tay Reflectokey h_f.
        """
        rng = rng if rng is not None else np.random.default_rng()
        n = len(fiber.z_grid_m)
        fluct = fiber.scattering_fluctuation.copy()

        # Mo phong tan cong trau soi / dinh tuyen lai (Fiber Substitution / Rerouting)
        if substitute_fraction > 0.0:
            if impostor_fiber is None:
                impostor_fiber = OpticalFiberSpan.create_random_fiber(
                    "impostor", self.cfg, seed=int(rng.integers(1, 2**31 - 1))
                )
            sub_len = max(1, int(round(n * min(1.0, substitute_fraction))))
            start = (n - sub_len) // 2
            fluct[start : start + sub_len] = impostor_fiber.scattering_fluctuation[start : start + sub_len]

        # Mo phong troi nhiet do: gian no nhiet + nhiet-quang lam dich nhe toa do quang (~1e-5 / degC)
        if abs(thermal_shift_deg_c) > 0.0:
            # Dich chuyen nho chieu dai quang -> noi suy tuyen tinh ho so
            scale = 1.0 + 1.0e-5 * thermal_shift_deg_c
            z_shifted = np.clip(fiber.z_grid_m * scale, 0.0, fiber.z_grid_m[-1])
            fluct = np.interp(z_shifted, fiber.z_grid_m, fluct)

        # Suy hao 2 chieu + suy hao buoc nhay (step loss) khi Eve uon soi/trich quang (tap)
        two_way_loss_db = 2.0 * self.cfg.alpha_c_db_km * (fiber.z_grid_m / 1000.0)
        if tap_loss_db > 0.0:
            tap_idx = int(round(n * np.clip(tap_position_ratio, 0.05, 0.95)))
            # Suy hao mot chieu tap_loss_db => hai chieu OTDR mat 2 * tap_loss_db sau diem tap!
            two_way_loss_db[tap_idx:] += 2.0 * tap_loss_db

        attenuation_linear = 10.0 ** (-two_way_loss_db / 10.0)
        backscatter_profile = np.clip(1.0 + fluct, 0.1, None) * attenuation_linear

        # Tich chap voi bao xung OTDR (Eq. 11-12 Smirnov 2023)
        ps_conv = np.convolve(backscatter_profile, self.pulse_kernel, mode="same")
        reflectogram_db = 10.0 * np.log10(np.maximum(ps_conv, 1e-30))

        # Bo vung bien cua so tich chap o 2 dau soi (tranh hieu ung mep)
        margin = self.window_bins
        valid_z_km = fiber.z_grid_m[margin:-margin] / 1000.0
        valid_refl = reflectogram_db[margin:-margin]

        # Tru duong suy hao tuyen tinh danh dinh (-2 * alpha * z) -> con lai Reflectokey
        nominal_trend = -2.0 * self.cfg.alpha_c_db_km * valid_z_km
        key_trace = valid_refl - nominal_trend

        # Cong dao dong cong suat nguon laser (DC offset toan cuc) va nhieu bo thu
        if laser_power_jitter_db != 0.0:
            key_trace = key_trace + laser_power_jitter_db
        if add_noise:
            # Nhieu bo thu tang nhe o cuoi tuyen do SNR giam theo exp(-2*alpha*z), nhung van on dinh o 20 km
            local_noise_std = self.noise_std_db * (10.0 ** (0.05 * self.cfg.alpha_c_db_km * valid_z_km))
            key_trace = key_trace + rng.normal(0.0, local_noise_std)

        return key_trace

    @staticmethod
    def score_pearson_xcor(ref_trace: np.ndarray, obs_trace: np.ndarray) -> float:
        """He so tuong quan cheo Pearson XCOR-C (Goki et al., 2023 Eq. 2); gia tri cao -> H0."""
        a = ref_trace - np.mean(ref_trace)
        b = obs_trace - np.mean(obs_trace)
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom < 1e-15:
            return 0.0
        return float(np.dot(a, b) / denom)

    def score_glrt_statistic(self, ref_trace: np.ndarray, obs_trace: np.ndarray) -> float:
        """
        Thong ke GLRT phuong sai co dinh (T_0, ban cu - giu lai de doi chung voi T_w):
          Chia toan bo nang luong phan du cho K * sigma_0^2 (gia dinh phuong sai khong doi theo z).
          Luu y: Do nhieu bo thu trong measure_reflectokey tang theo 10^(0.05*alpha*z), ky vong cua
          T_0 se tang dan theo chieu dai soi (tu ~1.64 o 20 km len ~2.88 o 40 km).
        """
        diff = obs_trace - ref_trace
        residual = diff - np.mean(diff)
        denom = len(residual) * (self.noise_std_db ** 2)
        return float(np.dot(residual, residual) / max(denom, 1e-18))

    def expected_noise_variance_profile(self, num_points: int) -> np.ndarray:
        """Phuong sai nhieu theo vi tri z_i khop voi phep sinh nhieu trong measure_reflectokey."""
        z_valid_km = (self.window_bins + np.arange(num_points, dtype=np.float64)) * self.cfg.spatial_step_m / 1000.0
        return (self.noise_std_db ** 2) * (10.0 ** (0.1 * self.cfg.alpha_c_db_km * z_valid_km))

    def score_weighted_glrt_statistic(
        self,
        ref_trace: np.ndarray,
        obs_trace: np.ndarray,
        noise_variance: np.ndarray | None = None,
    ) -> float:
        """
        Thong ke GLRT co trong so theo phuong sai nhieu cuc bo (T_w):
          - Uoc luong do lech cong suat nguon theo trong so nghich dao phuong sai:
                mu_hat_w = sum(w_i * d_i) / sum(w_i), voi w_i = 1 / sigma_i^2
          - Chuan hoa tung phan du theo dung sigma_i^2 tai vi tri z_i:
                T_w = mean( (d_i - mu_hat_w)^2 / sigma_i^2 )
          -> Duoi H0 (soi sach, mau chuan ly tuong), ky vong T_w on dinh quanh 1.0 o moi cu ly 20-40 km.
        """
        diff = obs_trace - ref_trace
        var = self.expected_noise_variance_profile(len(diff)) if noise_variance is None else np.asarray(noise_variance, dtype=np.float64)
        weights = 1.0 / np.maximum(var, 1e-18)
        offset = float(np.sum(weights * diff) / np.sum(weights))
        return float(np.mean(((diff - offset) ** 2) / np.maximum(var, 1e-18)))

    def verify_link(
        self,
        ref_trace: np.ndarray,
        obs_trace: np.ndarray,
        glrt_threshold: float = 2.5,
        xcor_threshold: float = 0.70,
        use_weighted_glrt: bool = True,
    ) -> Tuple[bool, Dict[str, float]]:
        """
        Quyet dinh chap nhan H0 (tuyen phu hop mau dang ky) hay H1 (bat thuong vat ly tren tuyen).
        Mac dinh dung T_w (GLRT co trong so theo phuong sai cuc bo) de tranh troi nguong theo cu ly;
        dong thoi tra ve ca T_0 (glrt_unweighted) de doi chung.
        """
        glrt_w = self.score_weighted_glrt_statistic(ref_trace, obs_trace)
        glrt_0 = self.score_glrt_statistic(ref_trace, obs_trace)
        glrt_used = glrt_w if use_weighted_glrt else glrt_0
        xcor = self.score_pearson_xcor(ref_trace, obs_trace)
        ed = float(np.linalg.norm((obs_trace - np.mean(obs_trace)) - (ref_trace - np.mean(ref_trace))))
        authentic = bool((glrt_used <= glrt_threshold) and (xcor >= xcor_threshold))
        return authentic, {
            "glrt": glrt_used,
            "glrt_weighted": glrt_w,
            "glrt_unweighted": glrt_0,
            "xcor": xcor,
            "euclidean_dist": ed,
        }
