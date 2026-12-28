"""PUF noise and capacity study."""
import streamlit as st

from config import PufConfig
from core.chip_study import repeat_reads
from core.cases import csv_bytes
from core.puf_fuzzy_extractor import PufFuzzyExtractor
from core.lesson import sketch_example


@st.cache_data(max_entries=24, show_spinner=False)
def compare(ber, n, bits, seed):
    return [repeat_reads(ber/100, n, rep, bits, seed) for rep in (False, True)]


def render():
    st.title("Chip và cấp khóa")
    st.write("Cùng một chip có thể cho kết quả đọc khác nhau. Thử đổi số bit sai, sau đó so hai cách sửa lỗi.")
    with st.expander("Tính tay với ba bit", expanded=True):
        l, r = st.columns([2, 3])
        word = l.radio("Đăng ký 101, lần sau đọc được", ["101", "100", "000"], index=1, horizontal=True)
        helper, noisy, fixed, restored = sketch_example(word)
        l.write(f"Khôi phục **{restored}** · " + ("đúng chuỗi đăng ký" if restored == "101" else "khác chuỗi đăng ký"))
        r.code(f"Trợ giúp     101 ⊕ 111 = {helper}\nĐọc lại      {word} ⊕ {helper} = {noisy}\n"
               f"Đa số        {noisy} → {fixed}\nKhôi phục    {fixed} ⊕ {helper} = {restored}", language=None)
        st.caption("Ví dụ lặp ba để minh họa sửa lỗi. Mô hình SRAM bên dưới còn dùng mã Golay và trích xuất Toeplitz.")
    st.subheader("Đo lại một chip nhiều lần")
    l, m, r, f = st.columns(4)
    ber = l.slider("BER mục tiêu (%)", 0, 20, 5)
    n = m.selectbox("Số lần đọc", [1, 10, 25, 50, 100, 200], index=2)
    bits = r.selectbox("Đầu ra (bit)", [384, 768])
    seed = f.number_input("Hạt giống", 1, 100000, 17)
    with st.spinner("Đang đọc lại chip và đối chiếu kết quả…"):
        rows = compare(ber, n, bits, seed)
    for col, row in zip(st.columns(2), rows):
        with col.container(border=True):
            col_title = row["Mã"]
            col_hits = row["Số lần khớp"]
            col_bits = row["Số ô"]
            st.metric(f"{col_title} · {col_bits} ô", f"{col_hits} / {n} lần khớp")
            st.progress(row["Tỷ lệ khớp"])
            st.write(f"BER quan sát **{row['BER quan sát']:.2%}** · lượt đầu lệch **{row['Ô lệch lượt đầu']} ô**")
            st.caption(f"Khoảng Wilson 95% cho tỷ lệ khớp {row['Cận dưới 95%']:.2%} – {row['Cận trên 95%']:.2%}")
    st.write("Trên chip A1 mô phỏng, giữ nguyên dữ liệu đăng ký và thay nhiễu qua từng lần đọc. "
             "Khoảng ước lượng chỉ áp dụng cho điều kiện thử này. Đổi hạt giống để lấy loạt nhiễu mới.")
    curves = {"BER đặt (%)": list(range(21))}
    for rep, row in zip((False, True), rows):
        fe = PufFuzzyExtractor(PufConfig(output_key_bits=bits, use_repetition_3=rep))
        curves[row["Mã"]] = [100 * (1-fe.theoretical_failure_probability(i/100)) for i in range(21)]
    st.line_chart(curves, x="BER đặt (%)", y_label="P giải mã đúng (%)", height=295)
    st.caption("Đường lý thuyết giả sử lỗi bit độc lập. Tỷ lệ thực nghiệm phía trên đếm số lần trích lại đúng bí mật trên một chip cố định. "
               "Hai đại lượng có thể khác nhau. Mã lặp cần thêm ô nhớ.")
    st.download_button("Tải số liệu chip · CSV", csv_bytes(rows), "puf.csv", "text/csv", on_click="ignore")
    st.subheader("KDC thay đổi số quan hệ cấp khóa thế nào?")
    a, b = st.columns(2)
    m = a.slider("Số đầu phát", 1, 100, 2)
    n = b.slider("Số đầu thu", 1, 100, 2)
    a.metric("Nạp cho từng cặp phát – thu", m*n)
    b.metric("Đăng ký từng máy với KDC", m+n)
    st.write(f"Với {m} đầu phát và {n} đầu thu, có {m*n} cặp khả dĩ. "
             "KDC cần được tin cậy và vẫn cần dữ liệu thử thách cho mỗi lần cấp. "
             "Phép đếm trên chưa tính bộ nhớ, số lần cấp hay chi phí vận hành.")
    st.info("Để xem ảnh hưởng lên xác thực, mở Theo dõi một phiên → Nhiễu chip A rồi so với Đổi sang PSK.")
