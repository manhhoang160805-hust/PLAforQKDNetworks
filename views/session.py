"""Classroom session explorer, independent expected outcomes and exports."""
import json

import streamlit as st

from core.cases import CASES, csv_bytes, matrix, report_row, verdict
from core.lesson import LINKS
from core.lesson_two_way import PER_DIRECTION
from core.session import MODES, PATHS, SAMPLES, STATES, Scenario, explain, run

NAMES = [c.name for c in CASES]
CUSTOM = "Tự chọn thông số"


def select_case(name):
    st.session_state["demo_name"] = name


def options():
    left, right = st.columns([1, 2], vertical_alignment="bottom")
    name = left.selectbox("Tình huống", [*NAMES, CUSTOM], key="demo_name")
    with right.container(horizontal=True, gap="small"):
        for index in (0, 1, 2, 4):
            st.button(NAMES[index] if index else "Đặt lại",
                      on_click=select_case, args=(NAMES[index],))
    if name != CUSTOM:
        return CASES[NAMES.index(name)].scenario

    with st.container(border=True):
        l, m, r = st.columns(3)
        link = l.selectbox("Cặp đang xét", list(LINKS), format_func=lambda v: f"{v} · {' → '.join(LINKS[v])}")
        trial = m.number_input("Lượt mô phỏng", 1, 10000, 1)
        mode = r.selectbox("Nguồn khóa", list(MODES), format_func=MODES.get)
        if mode == "puf":
            l, m, r = st.columns(3)
            a = l.slider("BER chip A (%)", 0, 20, 0)
            b = m.slider("BER chip B (%)", 0, 20, 0)
            rep = r.radio("Sửa lỗi", ["Rep3 + Golay", "Golay"], horizontal=True) == "Rep3 + Golay"
            available = not st.checkbox("KDC đã hết thử thách của cặp này")
        else:
            a, b, rep, available = 0, 0, True, True
        if mode != "off":
            l, m = st.columns([1, 2])
            d = l.radio("Số chiều", [2, 1], horizontal=True)
            paths = list(PATHS) if d == 2 else ["ok", "first_lost", "bob"]
            path = m.selectbox("Vận chuyển và kiểm thẻ", paths, format_func=PATHS.get, key=f"path{d}")
        else:
            d, path = 2, "ok"
        random = st.checkbox("Tự sinh bit và cơ sở BB84", help="Giả định mọi vị trí đều thu được. Đổi lượt để có mẫu mới.")
        l, r = st.columns(2)
        if random:
            n = l.number_input("Số vị trí thu được", 1, 15000, 5000)
            error_pct = r.slider("Lỗi đo khi trùng cơ sở (%)", 0, 50, 2)
            st.caption("Chọn X và Z độc lập, xác suất 50%. Lấy ngẫu nhiên 20% vị trí cùng cơ sở, làm tròn xuống và lấy ít nhất một nếu có từ hai vị trí.")
            flips, sample = (), (3, 8)
        else:
            n, error_pct = 0, 2
            flips = tuple(sorted(l.multiselect("Đổi bit Bob ở vị trí", list(range(1, 9)))))
            sample = r.selectbox("Hai vị trí so mẫu", SAMPLES, index=SAMPLES.index((3, 8)),
                                 format_func=lambda pair: f"{pair[0]} và {pair[1]}")
    return Scenario(link, trial, mode, d, a, b, rep, available, path, flips, sample, n, error_pct)


def bit_table(t):
    if len(t.alice) > 8:
        st.caption("Hình minh họa 8 vị trí đầu. Các số tổng hợp dùng toàn bộ lượt đo.")
    ids = range(1, min(8, len(t.alice)) + 1)
    kinds = ["sample" if i in t.sample else "keep" if i in t.rest else "drop" for i in ids]
    labels = {"sample": "So", "keep": "Giữ", "drop": "Bỏ"}
    html = ["<div class='bits'><table><tr><th>Vị trí</th>", *[f"<th>{i}</th>" for i in ids], "</tr>"]
    for label, values in [("Cơ sở A", t.bases_a), ("Cơ sở B", t.bases_b), ("Bit A", t.alice),
                          ("Bit B", t.bob), ("Xử lý", [labels[k] for k in kinds])]:
        html.append(f"<tr><th>{label}</th>")
        for i, style in enumerate(kinds):
            if label == "Bit B" and style != "drop" and values[i] != t.alice[i]:
                style = "different"
            html.append(f'<td class="{style}">{values[i]}</td>')
        html.append("</tr>")
    st.markdown("".join(html) + "</table></div>", unsafe_allow_html=True)


def chip_summary(s, r):
    if s.mode == "off":
        return "Bỏ qua", "Tắt xác thực", "info"
    if s.mode == "psk":
        return "Nạp sẵn", f"{r.allocated} bit PSK", "info"
    if r.key_match is None:
        return "Hết lượt", "Chưa cấp khóa", "stop"
    return ("Mở đúng" if r.key_match else "Mở sai", f"{r.allocated} bit từ KDC",
            "good" if r.key_match else "stop")


def render():
    st.title("Theo dõi một phiên QKD")
    s = options()
    r = run(s)
    a, b = LINKS[s.link]
    t = r.trace
    info = [f"{s.link} · {a} → {b}", f"Lượt {s.trial}", MODES[s.mode]]
    if s.mode == "puf":
        info.extend(["Rep3 + Golay" if s.rep else "Golay", f"BER A/B {s.ber_a}% / {s.ber_b}%"])
    if s.mode != "off":
        info.append(f"{s.directions} chiều")
    st.caption("　·　".join(info))

    def card(name, primary, sub, color):
        return (f'<div class="stage {color}"><small>{name}</small>'
                f'<b>{primary}</b><small>{sub}</small></div>')

    def check(accepted):
        return {True: "good", False: "stop", None: ""}[accepted]

    q = "—" if r.qber is None else f"{r.qber:.2%}".replace(".00%", "%")
    sample = f"{t.errors} lỗi / {len(t.sample)} mẫu" if r.qber is not None else "Chưa ước lượng"
    flow = card("01　Khóa xác thực", *chip_summary(s, r))
    flow += card("02　QBER mẫu", q, sample, "info")
    flow += card("03　Bob kiểm thẻ đi", verdict(r.bob), f"{r.sent_bytes} byte đầu vào" if r.sent_bytes else "Chưa tạo thẻ", check(r.bob))
    flow += card("04　Alice kiểm thẻ về", verdict(r.alice) if s.directions == 2 else "Một chiều",
                 f"{r.receipt_bytes} byte đầu vào" if r.receipt_bytes else "Chưa tạo thẻ", check(r.alice))
    st.markdown(f'<div class="flow">{flow}</div>', unsafe_allow_html=True)

    lines = explain(s, r)
    st.markdown(f'<div class="seq"><b>{STATES[r.state]}</b><small>{lines[0]}</small></div>',
                unsafe_allow_html=True)
    if t and r.qber is not None:
        left, right = st.columns([3, 2], gap="medium")
        with left:
            st.subheader("Đọc từng vị trí")
            bit_table(t)
            st.caption(f"Trùng cơ sở {len(t.kept)}/{len(t.alice)}  ·  So mẫu {len(t.sample)}  ·  Giữ kín {len(t.rest)}")
        with right:
            st.subheader("Phần giữ kín")
            if len(t.rest) <= 12:
                st.markdown(f"**{a}**　`{t.bits('A', t.rest)}`　　 **{b}**　`{t.bits('B', t.rest)}`")
            errors = sum(t.alice[i - 1] != t.bob[i - 1] for i in t.rest)
            st.markdown(f"**{errors}/{len(t.rest)} bit lệch.** Chỉ người quan sát mô phỏng thấy cả hai phía.")
            for line in lines[1:]:
                st.write(line)
        with st.expander("Dữ liệu nào thực sự được kiểm?"):
            st.write("Hai bên lập bản ghi cục bộ. So sánh hai mẫu đã công bố và số phiên. "
                     "Giá trị các bit giữ kín không có trong bản ghi.")
            if s.mode == "off":
                st.warning("Đang tắt MAC. Bản ghi dưới đây chưa được xác thực.")
            public = json.loads(t.public_record(a, b, s.trial))
            st.dataframe([{"Trường": k, "Alice": str(v)[:140],
                           "Bob": str(s.trial+1 if k == "session" and s.path == "bob" else v)[:140]}
                          for k, v in public.items()], hide_index=True, width="stretch")
            if s.n:
                st.caption("Xem tối đa 140 ký tự mỗi trường. MAC dùng toàn bộ bản ghi.")
            if s.directions == 2 and r.receipt_bytes:
                st.caption("Thẻ về ràng buộc chiều gửi, bản ghi của Bob và thẻ đi. "
                           + ("Alice dùng nhầm số phiên khi kiểm phản hồi." if s.path == "alice" else ""))
    elif t:
        st.info(f"Có {len(t.kept)} vị trí cùng cơ sở trên {len(t.alice)}. Không gán QBER bằng 0 khi thiếu mẫu.")
    else:
        st.info("Chọn phiên chuẩn hoặc kiểm tra lịch sử dụng thử thách trong mục Mạng bốn nút.")
    if s.mode != "off":
        with st.expander(f"Chi phí thẻ  ·  {r.masks} bit mặt nạ đã dùng"):
            st.write(f"Nếu đủ {s.directions} chiều, cần sẵn {s.directions} × {PER_DIRECTION} bit "
                     f"(317 bit chọn hàm băm và 64 bit mặt nạ mỗi chiều). "
                     f"Phiên này có {r.allocated} bit ban đầu, đã tạo {r.masks // 64} thẻ. "
                     "Thẻ bị thất lạc sau khi gửi vẫn tốn mặt nạ.")
    st.caption("Tình huống độc lập, chưa tạo khóa QKD cuối. Giả định KDC đáng tin và gói cấp khóa toàn vẹn.")
    st.download_button("Tải kết quả phiên · CSV", csv_bytes([report_row(s, r)]),
                       "phien_qkd.csv", "text/csv", on_click="ignore")


def render_matrix():
    st.title("Đối chiếu 20 tình huống")
    st.write("Chạy lại từng tình huống và so với đáp án đã định trước. Một thẻ bị từ chối đúng dự kiến vẫn được tính là một phép thử đạt.")
    with st.spinner("Đang tính lại từng phiên…"):
        rows = matrix()
    metrics = st.columns(3)
    metrics[0].metric("Đúng dự kiến", f"{sum(r['Đúng dự kiến'] for r in rows)} / {len(rows)}")
    metrics[1].metric("Khớp hai thẻ nhưng còn lỗi", sum(r["Alice"] == "Khớp" and r["Bit giữ lại"] == "Khác" for r in rows))
    metrics[2].metric("Chưa kiểm thẻ đi", sum(r["Bob"] == "Chưa kiểm" for r in rows))
    st.caption("Đối chiếu trạng thái, QBER, tính đồng nhất của bit giữ kín, mặt nạ, hai kết quả kiểm và việc cấp đúng khóa. Đây là bộ tình huống chọn sẵn, không dùng để ước lượng tần suất lỗi.")
    columns = ["Tình huống", "Đúng dự kiến", "Bob", "Alice", "QBER mẫu", "Bit giữ lại", "Mặt nạ (bit)"]
    st.dataframe([{k: row[k] for k in columns} for row in rows], hide_index=True, width="stretch", height=430)
    name = st.selectbox("Đọc giải thích", NAMES)
    row = rows[NAMES.index(name)]
    st.write(f"**Dự kiến** · {row['Dự kiến']}　 **Quan sát** · {row['Kết quả']}")
    st.write(row["Diễn giải"])
    st.download_button("Tải bảng đối chiếu · CSV", csv_bytes(rows), "20_tinh_huong.csv", "text/csv", on_click="ignore")
