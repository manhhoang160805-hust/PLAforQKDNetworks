"""Dự toán theo khối xung độc lập với ví dụ BB84 tám vị trí."""

import csv
from dataclasses import asdict, replace
from io import StringIO

import streamlit as st

from config import QkdDecoyConfig
from core.qkd_decoy_finite_key import (
    FiniteKeyMetrics,
    compute_decoy_bb84_finite_key,
    find_min_pulses_for_positive_key,
)


BASES = (50, 75, 90)
DEFAULT_PULSES = 100_000_000
LIMIT = 10**12


def _number(value, decimals=0):
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def _verdict(m: FiniteKeyMetrics):
    """Lý do cho từng kết quả, kể cả khi nhiều trường hợp đều trả về 0."""
    if m.insufficient_samples:
        return "Thiếu mẫu"
    if m.raw_secret_key_bits == 0:
        return "Không còn bit trước phí"
    if m.raw_secret_key_bits < m.auth_otp_cost_bits:
        return "Thiếu bit bù mặt nạ"
    if m.raw_secret_key_bits == m.auth_otp_cost_bits:
        return "Vừa đủ bù"
    return "Còn bit sau phí"


def compare(distance, pulses, config):
    """Giữ kênh và số xung cố định, chỉ thay p_X và số thẻ cần dự trù."""
    return {
        (px, tags): compute_decoy_bb84_finite_key(
            distance, pulses, replace(config, p_x_basis=px / 100),
            auth_otp_cost_bits=64 * tags,
        )
        for px in BASES for tags in (1, 2)
    }


def _csv(rows, config):
    """Giá trị không làm tròn để có thể đối chiếu bằng chương trình."""
    out = StringIO(newline="")
    writer = None
    for (px, tags), m in rows.items():
        metrics = asdict(m)
        if m.insufficient_samples:
            metrics["phi_x_upper"] = None
        if not m.raw_secret_key_bits:
            metrics["auth_overhead_percent"] = None
        if m.n_x_total == 0:
            metrics["qber_x"] = None
        if m.n_z_total == 0:
            metrics["qber_z"] = None
        row = {
            "tags": tags, "status": _verdict(m),
            "balance_bits": m.raw_secret_key_bits - m.auth_otp_cost_bits,
            **metrics, **asdict(replace(config, p_x_basis=px / 100)),
        }
        if writer is None:
            writer = csv.DictWriter(out, row)
            writer.writeheader()
        writer.writerow(row)
    return out.getvalue().encode("utf-8-sig")


def _explain(m):
    if m.insufficient_samples:
        if min(m.n_x_total, m.n_z_total) <= 1:
            why = "Ít nhất một cơ sở chỉ có tối đa một lượt phát hiện theo kỳ vọng."
        else:
            why = "Cận dưới số sự kiện đơn photon ở ít nhất một cơ sở chưa vượt 1."
        st.warning(f"**Thiếu mẫu.** {why} Mô hình dừng trước khi ước lượng lỗi pha.")
        return
    diff = m.raw_secret_key_bits - m.auth_otp_cost_bits
    calculation = (
        f"{_number(m.raw_secret_key_bits)} − {m.auth_otp_cost_bits} = {_number(diff)} bit."
    )
    if diff < 0:
        st.warning(
            f"**{_verdict(m)}.** {calculation} "
            f"Cần thêm {_number(-diff)} bit để bù mặt nạ. Số cấp ra lấy tối thiểu bằng 0."
        )
    elif diff == 0:
        st.info(f"**Vừa đủ bù mặt nạ.** {calculation} Không còn bit để cấp cho ứng dụng.")
    else:
        st.success(f"**Còn bit sau phí.** {calculation}")


def _reset():
    st.session_state.update(
        budget_km=20.0, budget_px=75, budget_tags=1, budget_n=DEFAULT_PULSES,
        budget_eta=20, budget_error=1.5,
    )


def _set_n(n):
    st.session_state.budget_n = n


def render():
    st.header("Sau khi bù chi phí xác thực, còn bao nhiêu bit?")
    st.write(
        "Ví dụ này tính riêng một khối xung BB84 ba cường độ. "
        "Hai đầu dùng cơ sở X để tạo khóa và Z để ước lượng lỗi pha. "
        "Các con số là dự toán từ mô hình kênh, độc lập với ví dụ tám vị trí."
    )

    a, b, c = st.columns(3)
    km = a.slider("Chiều dài tuyến (km)", 0.0, 110.0, 20.0, 0.5, key="budget_km")
    px = b.radio("Mỗi bên chọn X", BASES, index=1, horizontal=True,
                 format_func=lambda v: f"{v}%", key="budget_px")
    tags = c.radio("Mặt nạ cần bù", (1, 2), horizontal=True, key="budget_tags",
                   format_func=lambda v: f"{v} thẻ · {v * 64} bit")

    with st.expander("Hiệu suất đầu thu và sai lệch quang"):
        a, b = st.columns(2)
        eta = a.slider("Hiệu suất đầu thu (%)", 5, 80, 20, key="budget_eta")
        error = b.slider("Sai lệch quang học (%)", 0.5, 4.0, 1.5, 0.25, key="budget_error")
        st.caption("Giữ suy hao 0,20 dB/km và xác suất đếm tối 10⁻⁶ mỗi đầu dò. Không thêm nhiễu Raman.")

    config = QkdDecoyConfig(p_x_basis=px / 100, eta_det=eta / 100, e_misalignment=error / 100)
    threshold = find_min_pulses_for_positive_key(km, config, auth_otp_cost_bits=64 * tags)
    pulses = st.number_input(
        "Số xung phát trong một khối", min_value=1, max_value=LIMIT,
        value=DEFAULT_PULSES, step=1, key="budget_n",
    )
    st.button("Thử 400 xung", key="budget_short", on_click=_set_n, args=(400,))
    if threshold is not None:
        a, b = st.columns(2)
        a.button(f"Trước mốc · {_number(threshold - 1)} xung", key="budget_below",
                 disabled=threshold <= 1, on_click=_set_n, args=(threshold - 1,))
        b.button(f"Tại mốc · {_number(threshold)} xung", key="budget_at",
                 on_click=_set_n, args=(threshold,))
        st.caption(
            "Mốc là số xung đầu tiên dự toán còn ít nhất 1 bit ròng cho cấu hình đang chọn. "
            "Thử hai nút trên để so hai số xung liền kề."
        )
    else:
        st.caption("Chưa tìm thấy khối có khóa ròng dương trong phạm vi đến 10¹² xung.")
    st.button("Đặt lại · 20 km, 100 triệu xung, X 75%, 1 thẻ", key="budget_reset", on_click=_reset)

    rows = compare(km, pulses, config)
    m = rows[px, tags]
    a, b, c = st.columns(3)
    a.metric("Trước phí (bit)", _number(m.raw_secret_key_bits))
    b.metric("Bù mặt nạ (bit)", m.auth_otp_cost_bits)
    c.metric("Ròng (bit)", _number(m.net_secret_key_bits))
    _explain(m)
    st.caption(
        "Mỗi thẻ dùng một mặt nạ 64 bit. Mô hình giả định đã có khóa chọn hàm băm "
        "và mặt nạ cho lượt hiện tại. Chi phí đăng ký, khởi tạo và phiên bị hủy nằm ngoài phép tính."
    )

    st.subheader("Vì sao QBER gần nhau mà số bit còn lại khác nhau?")
    table = []
    for x in BASES:
        f = rows[x, tags]
        table.append({
            "Chọn X": f"{x}%",
            "QBER X dự kiến": f"{_number(100 * f.qber_x, 4)}%",
            "Đếm X kỳ vọng": _number(f.n_x_total, 2),
            "Đếm Z kỳ vọng": _number(f.n_z_total, 2),
            "Cận lỗi pha": "Thiếu mẫu" if f.insufficient_samples else f"{_number(100 * f.phi_x_upper, 2)}%",
        })
    st.dataframe(table, hide_index=True)
    st.write(
        "Khi mỗi bên tăng xác suất chọn X từ 75% lên 90%, xác suất cùng chọn Z "
        "giảm từ 25% × 25% = 6,25% xuống 10% × 10% = 1%. "
        "Số mẫu Z ít đi có thể làm cận lỗi pha lớn hơn, dù tỷ lệ lỗi bit dự kiến giữ nguyên."
    )
    table = []
    for x in BASES:
        table.append({
            "Chọn X": f"{x}%",
            "Trước phí (bit)": _number(rows[x, 1].raw_secret_key_bits),
            "Ròng 1 thẻ (bit)": _number(rows[x, 1].net_secret_key_bits),
            "Ròng 2 thẻ (bit)": _number(rows[x, 2].net_secret_key_bits),
            f"Kết quả với {tags} thẻ": _verdict(rows[x, tags]),
        })
    st.dataframe(table, hide_index=True)
    st.caption(
        "Cả hai bảng dùng cùng cự ly, số xung và thiết lập đầu thu. Các số đếm kỳ vọng "
        "có thể là số thập phân. Chênh lệch giữa hai cấu hình không chứng minh một lựa chọn luôn tối ưu."
    )
    st.download_button(
        "Tải 6 cấu hình và kết quả CSV", data=_csv(rows, config),
        file_name="du_toan_khoa.csv", mime="text/csv", key="budget_export",
    )
    st.caption(
        "CSV dùng xác suất từ 0 đến 1, để trống cận lỗi pha khi thiếu mẫu. "
        "Tham khảo [Lim và cộng sự (2014)](https://arxiv.org/abs/1311.7129). "
        "Mô hình chỉ dự toán độ dài, chưa tạo khóa cho ứng dụng."
    )


if __name__ == "__main__":
    render()
