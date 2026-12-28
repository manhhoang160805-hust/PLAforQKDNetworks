"""Teacher-facing results for the switched network. No secrets are displayed."""
import csv
from dataclasses import asdict
from io import StringIO

import streamlit as st
from matplotlib.figure import Figure

from core.lesson import LINKS
from core.network_lab import DISTANCES_KM, EVENTS, run_schedule, stock_timeline, summary


@st.cache_data(max_entries=28, show_spinner="Đang đăng ký các nút và kiểm từng phiên…")
def _simulate(capacity, event):
    return run_schedule(capacity, event)


def _csv(rows):
    out = StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8-sig")


def _count(n):
    return f"{n:,}".replace(",", " ")


def _status(value):
    return {None: "Chưa kiểm", True: "Khớp", False: "Không khớp"}[value]


def _schedule():
    st.write("Cùng một KDC cấp khóa cho hai cặp mỗi đợt. "
             "Theo dõi A1 khi chuyển từ B1 sang B2 rồi quay lại B1.")
    c1, c2 = st.columns([2, 3])
    capacity = c1.radio("Thử thách đăng ký mỗi nút", [0, 1, 2, 3], index=3,
                        key="network_capacity", horizontal=True)
    event = c2.selectbox("Tình huống tại L3 · A1 → B2", list(EVENTS), index=1,
                         format_func=EVENTS.get, key="network_event")
    sessions = _simulate(capacity, event)
    totals = summary(sessions)
    cards = []
    for first, second in zip(sessions[::2], sessions[1::2]):
        label = "Ghép thẳng" if first.mode == "BAR" else "Ghép chéo"
        routes = " · ".join(f"{s.link}  {' → '.join(LINKS[s.link])}" for s in (first, second))
        cards.append(
            f'<div class="stage"><small>ĐỢT {first.step} / {first.mode}</small>'
            f'<b>{label}</b><small>{routes}</small>'
            f'<small>A1 còn {first.left_a} lượt</small></div>'
        )
    st.markdown('<div class="flow" style="grid-template-columns:repeat(auto-fit,minmax(200px,1fr))">'
                + "".join(cards) + "</div>", unsafe_allow_html=True)
    count = totals["issued"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Đã cấp khóa", f"{count} / {totals['requested']}")
    c2.metric("Đủ hai thẻ khớp", f"{totals['confirmed']} / {count}" if count else "—")
    c3.metric("Bit giữ lại trùng", f"{totals['equal']} / {count}" if count else "—")
    c4.metric("Mặt nạ đã dùng", f"{totals['mask_bits']} bit")
    st.caption("Hai tỷ lệ ở giữa chỉ tính các phiên được cấp khóa. "
               "Người mô phỏng mới thấy cả hai chuỗi giữ lại. Các nút không dùng phép so này để kiểm thẻ.")

    rows = [{
        "Đợt": s.step, "Tuyến": s.link, "Cặp": " → ".join(LINKS[s.link]),
        "Còn A/B": f"{s.left_a} / {s.left_b}",
        "QBER mẫu": "—" if s.qber is None else f"{s.qber:.0%}",
        "Bob": _status(s.bob_ok) if s.issued_bits else "Chưa cấp",
        "Alice": _status(s.alice_ok) if s.issued_bits else "Chưa cấp",
        "Bit giữ lại": {True: "Trùng", False: "Khác", None: "—"}[s.retained_equal],
        "Mặt nạ (bit)": s.mask_bits,
    } for s in sessions]
    st.dataframe(rows, hide_index=True)
    l3 = next(s for s in sessions if s.link == "L3")
    if not l3.issued_bits:
        st.warning("**Chưa chạy được L3.** Hãy chọn ít nhất 2 thử thách mỗi nút để đến đợt CROSS.")
    else:
        st.info(f"**L3 · {EVENTS[event]}.** {l3.explanation}")
    if count < totals["requested"]:
        st.write(f"**{totals['requested'] - count} yêu cầu chưa được cấp.** "
                 "Tăng số thử thách rồi đối chiếu. Mỗi lần cấp trừ một lượt ở mỗi đầu, kể cả khi thẻ sai.")
    else:
        st.write("**Thử tiếp** · Hạ số thử thách từ 3 xuống 2. Đợt cuối còn đường nối. "
                 "Vì sao cả hai cặp lại dừng trước khi kiểm thẻ?")
    with st.expander("Điều kiện, chi phí và giới hạn"):
        st.write(f"Mỗi lần cấp dùng 768 bit cho một cặp. Tổng cộng {_count(totals['issued_bits'])} bit "
                 "đã cấp, trong đó mỗi thẻ đã tạo dùng một mặt nạ 64 bit. Một thẻ mất trên đường "
                 "về vẫn tiêu hao mặt nạ. Nếu Bob dừng ở thẻ 1, không có thẻ 2.")
        st.write("BER chip 0%, hạt giống KDC 44831. Mỗi lựa chọn chạy lại lịch từ đầu. "
                 "Trong cùng lịch, KDC chỉ đăng ký một lần và dùng thử thách mới cho mỗi lần cấp. "
                 "KDC được tin cậy, gói cấp khóa được giả định toàn vẹn. "
                 "Bản ghi dùng mẫu 3 và 8, giữ kín 1, 4, 6. Dù hai thẻ khớp, vẫn cần "
                 "đánh giá tham số và hậu xử lý để có khóa QKD cuối.")
    export = [dict(seed=44831, capacity=capacity, **asdict(s), explanation=s.explanation)
              for s in sessions]
    st.download_button("Tải kết quả sáu phiên", _csv(export),
                       f"network_{capacity}_{event}.csv", "text/csv", key="network_sessions_csv")


def _plot(rows, initial):
    fig = Figure(figsize=(9, 3.2), layout="constrained")
    ax = fig.subplots()
    for link, color in zip(LINKS, ("#174873", "#087568", "#bc532c", "#7250aa")):
        values = [initial] + [r.after for r in rows if r.link == link]
        ax.plot(range(len(values)), [v / 1000 for v in values],
                label=f"{link} · {DISTANCES_KM[link]} km", marker="o", ms=3, color=color)
    ax.set_xticks(range(len(values)))
    ax.set_xlabel("Bước điều phối · 0 là số dư ban đầu")
    ax.set_ylabel("Tồn kho (kbit)")
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", alpha=.17)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncols=4, frameon=False, fontsize=9)
    for spine in ("right", "top"):
        ax.spines[spine].set_visible(False)
    st.pyplot(fig)


def _inventory():
    st.write("Mỗi tuyến có kho riêng và yêu cầu cấp khóa ở mọi bước. "
             "Bộ điều khiển SDN chỉ chọn được hai tuyến để nạp trước khi phục vụ nhu cầu.")
    st.caption("Dự toán riêng bằng mô hình BB84 ba cường độ. Không cộng ba bit còn lại của bài tám vị trí vào kho.")
    c1, c2 = st.columns([3, 2])
    policies = {"alternate": "Luân phiên BAR và CROSS", "reserve": "Ưu tiên tuyến có số dư thấp nhất"}
    policy = c1.radio("Cách chọn cặp tuyến", list(policies),
                      format_func=policies.get, key="network_policy")
    pulses = c2.selectbox("Xung mỗi tuyến được nạp", [400, 20_000_000, 50_000_000, 100_000_000],
                          index=2, format_func=_count, key="network_pulses")
    c1, c2, c3 = st.columns(3)
    steps = c1.slider("Số bước", 2, 16, 8, key="network_steps")
    initial = c2.slider("Kho ban đầu mỗi tuyến (kbit)", 0, 300, 100, 10, key="network_initial") * 1000
    demand = c3.slider("Nhu cầu mỗi tuyến mỗi bước (kbit)", 0, 200, 60, 10, key="network_demand") * 1000
    rows = stock_timeline(steps, initial, demand, pulses, policy)
    generated = sum(r.added for r in rows)
    delivered = sum(r.delivered for r in rows)
    short = sum(r.missing for r in rows)
    final = sum(r.after for r in rows if r.step == steps)
    for c, label, value in zip(st.columns(4), ("Nạp ròng", "Đã cấp", "Thiếu", "Còn lại"),
                               (generated, delivered, short, final)):
        c.metric(label + " (bit)", _count(value))
    st.caption("Tổng bốn kho · "
               f"{_count(4 * initial)} ban đầu + {_count(generated)} nạp − {_count(delivered)} cấp = {_count(final)} còn.")
    _plot(rows, initial)
    first = next((r for r in rows if r.missing), None)
    if first:
        st.warning(f"**Thiếu từ bước {first.step} tại {first.link}.** "
                   f"Có {_count(first.before)} bit, nạp {_count(first.added)}, "
                   f"cần {_count(first.demand)}, thiếu {_count(first.missing)} bit. "
                   "Số dư tuyến khác không thể bù trực tiếp cho tuyến này.")
    elif not demand:
        st.info("Nhu cầu bằng 0 nên chưa có lần cấp nào cho ứng dụng.")
    else:
        st.success("Mọi yêu cầu đều được đáp ứng trong lịch này. Tăng nhu cầu hoặc giảm số xung để tìm bước thiếu.")
    st.write("**Lịch nạp** · " + " → ".join(r.mode for r in rows[::4]))
    selected = st.radio("Xem sổ kho của tuyến", list(LINKS), horizontal=True, key="network_detail")
    st.dataframe([{
        "Bước": r.step, "Chế độ": r.mode, "Đầu kỳ": r.before, "Nạp": r.added,
        "Nhu cầu": r.demand, "Cấp": r.delivered, "Thiếu": r.missing, "Cuối kỳ": r.after,
    } for r in rows if r.link == selected], hide_index=True)
    st.caption("Đơn vị trong bảng là bit. Từng hàng thỏa đầu kỳ + nạp = cấp + cuối kỳ và nhu cầu = cấp + thiếu.")
    with st.expander("Quy ước điều phối"):
        st.write("BAR nạp L1 và L2. CROSS nạp L3 và L4. Cách ưu tiên so số dư nhỏ nhất của mỗi nhóm "
                 "trước khi nạp, chọn nhóm thấp hơn. Khi hòa, đổi chế độ so với bước trước, bắt đầu bằng BAR.")
        st.write("Mỗi khối dùng cấu hình mặc định, xác suất chọn X 75%, bù 128 bit cho hai mặt nạ, "
                 "lấy phần ròng tối thiểu bằng 0. Giả định xác thực thành công và có sẵn khóa ban đầu. "
                 "Mô hình bỏ qua độ trễ chuyển mạch, giới hạn dung lượng, chi phí đăng ký và nợ nhu cầu sang bước sau.")
    records = [dict(policy=policy, pulses=pulses, distance_km=DISTANCES_KM[r.link],
                    initial_bits=initial, **asdict(r)) for r in rows]
    st.download_button("Tải sổ bốn kho (CSV)", _csv(records), "stock.csv",
                       "text/csv", key="network_inventory_csv")


def render():
    st.title("Đổi đối tác trên mạng bốn nút")
    section = st.radio("Thí nghiệm", ["Xác thực hai chiều", "Điều phối kho khóa SDN"],
                       horizontal=True, key="network_section")
    if section == "Xác thực hai chiều":
        _schedule()
    else:
        _inventory()
