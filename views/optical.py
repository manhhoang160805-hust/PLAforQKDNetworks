"""Hai phép thử riêng về nhận dạng tuyến và nhiễu khi ghép chung sợi."""
import csv
from io import StringIO

import streamlit as st
from matplotlib.figure import Figure

from config import OpticalOtdrConfig, QkdDecoyConfig
from core.lesson_otdr import lesson_otdr
from core.optical_pla_otdr import compute_sprs_coexistence_noise
from core.qkd_decoy_finite_key import compute_decoy_bb84_finite_key


@st.cache_data(max_entries=32, show_spinner=False)
def _simulate(km, seed, pulses, drift):
    return lesson_otdr(km, seed, pulses=pulses, thermal_shift=drift)


def _csv(rows):
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8-sig")


def comparisons(sample):
    rows = []
    for prefix, title in [("", "Đo lại A"), ("other_", "Đo B, so với A")]:
        rho = sample[prefix + "correlation"]
        old = sample[prefix + "old_score"]
        weighted = sample[prefix + "weighted_score"]
        rows.append({"Phép đo": title, "r": rho, "T₀": old, "Theo T₀": _decide(rho, old),
                     "Tw": weighted, "Theo Tw": _decide(rho, weighted)})
    return rows


def _decide(rho, score):
    return "Chấp nhận" if rho >= 0.70 and score <= 2.5 else "Từ chối"


def errors(sample):
    rows = []
    for title, field, total in (
        ("Đo lại A · từ chối nhầm", "false_alarms", "repeats"),
        ("So với mẫu riêng · từ chối nhầm", "control_false_alarms", "control_fibers"),
        ("So sợi khác với A · nhận nhầm", "false_accepts", "control_fibers"),
    ):
        n = sample[total]
        old, weighted = sample["old_" + field], sample["weighted_" + field]
        rows.append({"Phép thử": title, "Số lần": n, "Lỗi T₀": old, "Lỗi Tw": weighted,
                     "T₀ (%)": 100 * old / n, "Tw (%)": 100 * weighted / n})
    return rows


def raman(km, dbm, direction):
    rows = []
    for mode, q, probe, duty in [
        ("Tắt xung đo", 1550, None, 1.0),
        ("Cùng băng", 1550, 1530, 1.0),
        ("Tách băng", 1310, 1625, 1.0),
        ("Tách thời gian", 1550, None, 0.98),
    ]:
        cfg = QkdDecoyConfig(qkd_wavelength_nm=q, alpha_qkd_db_km=0.34 if q == 1310 else 0.20)
        probability = 0.0
        if probe is not None:
            probability = compute_sprs_coexistence_noise(
                km, dbm, q, probe, cfg.filter_bw_ghz, cfg.gate_width_ns, cfg.eta_det,
                OpticalOtdrConfig(fiber_length_km=km), direction=direction,
            )["p_raman_per_detector"]
        estimate = compute_decoy_bb84_finite_key(
            km, 100_000_000, cfg, p_raman_per_detector=probability,
            duty_cycle_factor=duty, auth_otp_cost_bits=64,
        )
        rows.append({"Chế độ": mode, "QKD (nm)": q, "Dò đồng thời (nm)": probe,
                     "P Raman": probability, "QBER X (%)": 100 * estimate.qber_x,
                     "Khóa ròng (kbit/s)": estimate.secret_key_rate_bps / 1000})
    return rows


def render():
    st.header("Dấu vết sợi quang có còn khớp mẫu?")
    st.write("OTDR phát xung sáng rồi đo ánh sáng tán xạ trở về. "
             "So sánh đúng sợi A và sợi B cùng chiều dài với mẫu A đã đăng ký.")
    a, b, c = st.columns(3)
    km = a.select_slider("Chiều dài sợi (km)", list(range(10, 41, 5)), value=35, key="otdr_km")
    seed = b.number_input("Hạt giống", 0, 999999, 303, key="otdr_seed")
    pulses = c.select_slider("Số xung lấy trung bình", [16, 64, 256, 1024], 256, key="otdr_avg")
    with st.expander("Điều kiện đo"):
        drift = st.slider("Thay đổi nhiệt độ (°C)", -20.0, 20.0, 2.0, key="otdr_temp")
        st.caption("Mẫu đăng ký lý tưởng, lệch công suất nguồn +0,05 dB. Giữ hạt giống để lặp lại phép thử.")
    result = _simulate(km, seed, pulses, drift)
    fig = Figure(figsize=(9, 2.6), layout="constrained")
    ax = fig.subplots()
    for key, label, color in (("reference", "Mẫu A", "#183957"), ("observed", "Đo lại A", "#008777"),
                              ("other", "Sợi B", "#c3682b")):
        ax.plot(result["z_km"][:180], result[key][:180], label=label, color=color, lw=1.3)
    ax.legend(ncol=3, fontsize=8)
    ax.set(xlabel="Vị trí (km)", ylabel="Sai lệch (dB)")
    ax.grid(alpha=0.15)
    st.pyplot(fig)
    st.caption("Hình phóng to 180 điểm đầu đã bỏ xu hướng suy hao. Điểm số dùng toàn bộ vùng đo hợp lệ. "
               "Chấp nhận khi tương quan r ≥ 0,70 và sai lệch chuẩn hóa ≤ 2,5.")
    scores = comparisons(result)
    st.dataframe(scores, hide_index=True)
    for row, correct in zip(scores, ("Chấp nhận", "Từ chối")):
        if row["Theo Tw"] != correct:
            st.warning(f"**{row['Phép đo']}** · Tw quyết định sai. Kỳ vọng “{correct}”. "
                       "Hãy xem cả r và Tw. Chỉ cần một tiêu chí không đạt là tuyến bị từ chối.")
    st.subheader("Đếm quyết định sai")
    counts = errors(result)
    st.dataframe(counts, hide_index=True)
    st.info("T₀ giả sử nhiễu đồng đều. Tw giảm trọng số các điểm xa khi nhiễu tăng. "
            "Bảng thống kê dùng loạt đo mới, độc lập với hai ví dụ trên hình. "
            "Hai hàng cuối dùng cùng các sợi đối chứng. Không thấy lỗi trong 100 lần chưa chứng minh "
            "xác suất lỗi bằng 0. Dấu vết sợi không xác nhận danh tính Bob.")
    meta = dict(km=km, seed=seed, pulses=pulses, drift_c=drift)
    st.download_button("Tải thống kê OTDR", _csv([{**meta, **r} for r in counts]),
                       "otdr.csv", "text/csv", key="opt_csv")
    st.subheader("Khi đo và truyền QKD trên cùng một sợi")
    left, right = st.columns(2)
    dbm = left.slider("Công suất dò trung bình (dBm)", -35, 5, -10, key="raman_power")
    direction = right.radio("Hướng truyền xung dò", ["Cùng chiều", "Ngược chiều"],
                            horizontal=True, key="raman_dir")
    rows = raman(km, dbm, "co" if direction == "Cùng chiều" else "counter")
    st.dataframe([{**r, "P Raman": f"{r['P Raman']:.2e}"} for r in rows], hide_index=True)
    st.caption("P Raman là xác suất một đầu dò ghi nhận nhiễu Raman tự phát trong một cửa sổ thu. "
               "Tách thời gian giả định không nhiễu chồng lấn, dành 2% thời gian cho đo. "
               "Ước lượng với 100 triệu xung, một thẻ 64 bit. Công suất dò chỉ tác động bảng này.")
    st.write("Tách băng có thể giảm nhiễu Raman nhưng kênh 1310 nm suy hao 0,34 dB/km "
             "thay vì 0,20 dB/km ở 1550 nm. Khối xung vẫn có thể cho 0 bit ròng. "
             "Phần đuôi phổ Raman ở độ lệch tần lớn là xấp xỉ của mô hình.")
    st.download_button("Tải dự toán Raman", _csv([dict(km=km, dbm=dbm, direction=direction, **r)
                                                 for r in rows]), "raman.csv", "text/csv", key="raman_csv")


if __name__ == "__main__":
    render()
