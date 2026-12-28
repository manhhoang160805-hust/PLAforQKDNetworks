"""Bài thực hành OTDR. Đo lặp và phân biệt các sợi có cùng độ dài."""

import numpy as np

from config import OpticalOtdrConfig
from core.optical_pla_otdr import OpticalFiberSpan, OtdrPhysicalAuthenticator


def _weighted_score(diff: np.ndarray, variance: np.ndarray) -> float:
    """Trừ độ lệch nguồn chung, rồi so sai lệch từng điểm với nhiễu ở điểm đó.

    Điểm ít nhiễu được ưu tiên khi ước lượng độ lệch chung. Chia cho số
    mẫu như phép tính gốc để chỉ thay đổi cách xử lý phương sai.
    """
    offset = np.average(diff, weights=1.0 / variance)
    return float(np.mean((diff - offset) ** 2 / variance))


def lesson_otdr(distance_km: int = 20, seed: int = 303, *, pulses: int = 256,
                thermal_shift: float = 2.0) -> dict:
    """Đo hai sợi mô phỏng A, B với cùng chế độ đo và nhiễu độc lập.

    Mẫu đăng ký của A lý tưởng, không nhiễu. Ở cấu hình mặc định, mỗi lần đo lại dùng trung bình
    256 xung, nhiệt độ tăng 2 °C, công suất lệch +0,05 dB. Các đường trả về
    là tín hiệu sau khi bỏ xu hướng suy hao (dB), trục khoảng cách tính bằng km.

    Loạt đầu đo lại A 100 lần, chỉ thay đổi nhiễu thu. Loạt đối chứng gồm
    100 sợi khác, mỗi sợi đo một lần rồi so với mẫu của A và mẫu riêng
    của chính nó. Cả hai cách tính đều dùng hai ngưỡng minh họa gốc.
    Kết quả chưa đủ để chọn ngưỡng thực hoặc xác nhận danh tính thiết bị.
    """
    if type(seed) is not int or seed < 0:
        raise ValueError("Hạt giống cần là số nguyên không âm.")
    if type(pulses) is not int or pulses <= 0:
        raise ValueError("Số xung trung bình cần là số nguyên dương.")
    if not np.isfinite(thermal_shift) or not -20 <= thermal_shift <= 20:
        raise ValueError("Chọn độ lệch nhiệt từ −20 đến 20 °C.")
    cfg = OpticalOtdrConfig(fiber_length_km=distance_km, num_pulses_avg=pulses)
    meter = OtdrPhysicalAuthenticator(cfg)
    n_bins = distance_km * 1000.0 / cfg.spatial_step_m
    if not np.isfinite(n_bins) or round(n_bins) < 2 * meter.window_bins + 2:
        raise ValueError("Cần ít nhất hai điểm đo sau khi bỏ hai vùng biên.")

    fiber_a = OpticalFiberSpan.create_random_fiber("A", cfg, seed=seed)
    fiber_b = OpticalFiberSpan.create_random_fiber("B", cfg, seed=seed + 1)
    reference = meter.measure_reflectokey(fiber_a, add_noise=False)

    # Cắt biên và tính phương sai theo đúng phép sinh nhiễu trong measure_reflectokey.
    margin = meter.window_bins
    z_km = fiber_a.z_grid_m[margin:-margin] / 1000.0
    variance = meter.expected_noise_variance_profile(len(z_km))

    def measure(fiber, rng):
        return meter.measure_reflectokey(
            fiber, rng=rng, add_noise=True, thermal_shift_deg_c=thermal_shift,
            laser_power_jitter_db=0.05,
        )

    def scores(baseline, trace):
        correlation = meter.score_pearson_xcor(baseline, trace)
        old = meter.score_glrt_statistic(baseline, trace)
        weighted = _weighted_score(trace - baseline, variance)
        return correlation, old, weighted

    def accepts(baseline, trace):
        rho, old, weighted = scores(baseline, trace)
        return rho >= 0.70 and old <= 2.5, rho >= 0.70 and weighted <= 2.5

    # Ba luồng nhiễu độc lập cho hình minh họa, đo lặp và loạt đối chứng.
    display_rng, repeat_rng, control_rng = np.random.default_rng(seed).spawn(3)
    observed = measure(fiber_a, display_rng)
    other = measure(fiber_b, display_rng)
    correlation, old_score, weighted_score = scores(reference, observed)
    other_correlation, other_old_score, other_weighted_score = scores(reference, other)
    repeats = 100
    old_false_alarms = weighted_false_alarms = 0
    for _ in range(repeats):
        old_ok, weighted_ok = accepts(reference, measure(fiber_a, repeat_rng))
        old_false_alarms += int(not old_ok)
        weighted_false_alarms += int(not weighted_ok)

    control_fibers = 100
    old_false_accepts = weighted_false_accepts = 0
    old_control_false_alarms = weighted_control_false_alarms = 0
    for i in range(control_fibers):
        # Hạt giống của A và B đã dùng hai số đầu tiên.
        fiber = OpticalFiberSpan.create_random_fiber(f"C{i}", cfg, seed=seed + 2 + i)
        own_reference = meter.measure_reflectokey(fiber, add_noise=False)
        trace = measure(fiber, control_rng)
        # Khác sợi với A. Nếu chấp nhận thì đã nhận nhầm.
        old_ok, weighted_ok = accepts(reference, trace)
        old_false_accepts += int(old_ok)
        weighted_false_accepts += int(weighted_ok)
        # Đúng sợi với mẫu riêng. Nếu từ chối thì đã báo nhầm.
        old_ok, weighted_ok = accepts(own_reference, trace)
        old_control_false_alarms += int(not old_ok)
        weighted_control_false_alarms += int(not weighted_ok)

    return {
        "z_km": z_km,
        "reference": reference,
        "observed": observed,
        "other": other,
        "correlation": correlation,
        "other_correlation": other_correlation,
        "other_old_score": other_old_score,
        "other_weighted_score": other_weighted_score,
        "old_score": old_score,
        "weighted_score": weighted_score,
        "old_false_alarms": old_false_alarms,
        "weighted_false_alarms": weighted_false_alarms,
        "repeats": repeats,
        "control_fibers": control_fibers,
        "old_false_accepts": old_false_accepts,
        "weighted_false_accepts": weighted_false_accepts,
        "old_control_false_alarms": old_control_false_alarms,
        "weighted_control_false_alarms": weighted_control_false_alarms,
    }
