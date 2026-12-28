"""Các điều khiển dùng chung của bài 2–5 và thí nghiệm đổi cặp."""
import streamlit as st
from matplotlib.figure import Figure

from core.lesson import LINKS, bb84_example
from core.lesson_switch import ROUTES, switched_sessions
from core.lesson_two_way import budget, two_way_session


MEASUREMENTS = {"Không thêm lỗi": 0, "Lỗi tại 3": 3, "Lỗi tại 6": 6}
SINGLE = "Một phiên"
SWITCH = "Đổi cặp trong mạng"
TWO_WAY = "Kiểm tra hai chiều"
REPLIES = {"Nhận bình thường": "ok", "Thẻ phản hồi bị mất": "lost",
           "Alice kiểm nhầm phiên": "wrong_session"}
DEFAULTS = dict(measurement="Không thêm lỗi", mismatch=False, pair="L1",
                ber=5, trial=1, lab=SINGLE, reply="Nhận bình thường")


def initialize():
    for key, value in DEFAULTS.items():
        st.session_state.setdefault(key, value)


def reset_example():
    st.session_state.update(DEFAULTS)


def _save(name):
    st.session_state[name] = st.session_state["input_" + name]


def shared(name):
    # Streamlit xóa trạng thái của widget khi chuyển bài. Giữ giá trị đã chọn
    # ở một khóa riêng, để các bài dùng chung ví dụ mà không cần mở cùng lúc.
    key = "input_" + name
    st.session_state[key] = st.session_state[name]
    return dict(key=key, on_change=_save, args=(name,))


def measurement():
    case = st.radio("Kết quả đo trong bài 2, 3 và 5", list(MEASUREMENTS),
                    horizontal=True, **shared("measurement"))
    return bb84_example(MEASUREMENTS[case])


def same_number():
    return not st.checkbox("Bob ghi số phiên tăng thêm 1", **shared("mismatch"))


def puf_controls():
    left, right = st.columns(2)
    ber = left.select_slider("BER trung bình mục tiêu của PUF", [0, 2, 5, 10, 15],
                             format_func=lambda v: f"{v}%", **shared("ber"))
    trial = right.number_input("Lượt mô phỏng", 1, 10000, **shared("trial"))
    return ber, trial


def retained(t, accepted):
    a, b = t.bits("A", t.rest), t.bits("B", t.rest)
    st.markdown(f"**Góc nhìn người mô phỏng** · Ở vị trí 1, 4, 6, Alice còn **{a}** và Bob còn **{b}**.")
    if not accepted:
        st.warning("Bob từ chối bản ghi. Số liệu QBER hiển thị để học, không dùng bản ghi này để chấp nhận phiên.")
    elif a != b:
        st.info("Thẻ khớp nhưng hai chuỗi khác nhau. Bit 6 được giữ kín nên vắng mặt trong bản ghi mà Bob kiểm tra.")
    elif t.errors:
        st.info("Thẻ khớp vì hai bên ghi nhận cùng một việc là phép đo tại 3 cho hai bit khác nhau. MAC không sửa lỗi đo.")
    else:
        st.info("Thẻ khớp và ba bit còn lại tình cờ trùng. Thử chọn “Lỗi tại 6” để kiểm tra hai nhận xét này riêng rẽ.")
    st.caption("Hai chuỗi còn lại chưa phải khóa QKD cuối. Người học được nhìn cả hai chuỗi để đối chiếu.")


def exchange_diagram(a, b, checks):
    """Sơ đồ các đường truyền, chỉ hiển thị kết quả đã tính của hai bên."""
    navy, teal, purple, rust, grey = "#183957", "#087664", "#6252a1", "#ae4723", "#586b80"
    bg = "#f3f7fa"
    fig = Figure(figsize=(8.3, 3.8), facecolor=bg)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, 100), ylim=(0, 100))
    ax.set_axis_off()

    def node(x, y, label, color):
        ax.text(x, y, label, color="white", va="center", ha="center",
                fontsize=11, weight="bold",
                bbox=dict(boxstyle="round,pad=.5", fc=color, ec="none"))

    def arrow(x, x2, y, color, style="->", dashed=False):
        ax.annotate("", xy=(x2, y), xytext=(x, y),
                    arrowprops=dict(arrowstyle=style, mutation_scale=15,
                                    color=color, lw=1.55, ls="--" if dashed else "-"))

    node(50, 91, "KDC · cấp khóa", navy)
    for x, who, name in ((13, "Alice", a), (87, "Bob", b)):
        ax.annotate("", xy=(x, 75), xytext=(x, 91),
                    arrowprops=dict(arrowstyle="->", color=navy, lw=1.6, mutation_scale=14))
        ax.plot([x, 50], [91, 91], color=navy, lw=1.5, zorder=0)
        ax.text((x+50)/2 + (-5 if x < 50 else 5), 94, f"Gói cho {name}",
                ha="center", color=navy, fontsize=10)
        node(x, 69, f"{who} · {name}", teal)
        ax.text(x, 57.5, "Tái tạo bí mật", color=teal, fontsize=9.7, ha="center")
        ax.plot([x, x], [54, 5], lw=1, color="#9faebc")

    def transfer(y, label, color, direction="right", lost=False):
        start, end = (13, 87) if direction != "left" else (87, 13)
        if lost:
            end = 30
            ax.text(end-1.5, y, "×", va="center", ha="center", fontsize=18, weight="bold", color=rust)
        arrow(start, end, y, color, "<->" if direction == "both" else "->", lost)
        ax.text(50, y+2, label, fontsize=10.3, weight="bold", color=color, ha="center")

    transfer(49, "1   Trạng thái lượng tử", purple)
    transfer(35, "2   Cơ sở và mẫu kiểm tra công khai", grey, "both")
    transfer(21, "3   Thẻ 1 · Bob kiểm " + ("khớp" if checks.bob_ok else "không khớp"),
             teal if checks.bob_ok else rust)
    if not checks.bob_ok:
        ax.text(50, 9, "4   Bob dừng, không gửi thẻ 2", color=grey, fontsize=10.3,
                weight="bold", ha="center")
    elif checks.alice_ok is None:
        transfer(7, "4   Thẻ 2 · thất lạc trên đường về", rust, "left", lost=True)
    else:
        transfer(7, "4   Thẻ 2 · Alice kiểm " + ("khớp" if checks.alice_ok else "không khớp"),
                 teal if checks.alice_ok else rust, "left")
    return fig


def _clean_example():
    reset_example()
    st.session_state.update(lab=TWO_WAY, ber=0)


def two_way_lab():
    st.markdown("## Bob kiểm xong, Alice đã biết kết quả chưa?")
    st.write("Bob chỉ gửi thẻ xác nhận sau khi kiểm thẻ của Alice thành công. Alice cần nhận và tự kiểm thẻ phản hồi. Chọn một tình huống rồi đọc sơ đồ từ trên xuống.")
    reply = st.radio("Chiều Bob gửi về Alice", list(REPLIES), horizontal=True, **shared("reply"))
    a, b = LINKS[st.session_state.pair]
    with st.expander("Đổi ví dụ BB84, số phiên hoặc mức nhiễu"):
        measurement()
        same_number()
        puf_controls()
        st.caption("Lựa chọn dùng chung với bài 2–5. Chọn cặp ở mục Một phiên. Mỗi lần đổi thông số là chạy lại thí nghiệm.")
        st.button("Về L1, lượt 1, không lỗi và BER 0%", on_click=_clean_example)
    state = st.session_state
    t = bb84_example(MEASUREMENTS[state.measurement])
    result = two_way_session(state.pair, state.ber/100, state.trial, t,
                             not state.mismatch, REPLIES[reply])
    st.caption(f"{state.pair} · Lượt {state.trial} · BER chip {state.ber}% · {state.measurement} ở BB84 · "
               + ("Bob nhầm số phiên" if state.mismatch else "Hai bên ghi cùng số phiên"))
    st.pyplot(exchange_diagram(a, b, result))
    st.caption("Mỗi thiết bị dùng PUF, sửa lỗi và trích xuất để khôi phục bí mật mở gói của mình. KDC biết khóa xác thực. Hai gói cấp khóa được giả định toàn vẹn.")
    left, right = st.columns(2)
    left.metric("Bob kiểm thẻ 1", "Khớp" if result.bob_ok else "Không khớp")
    right.metric("Alice kiểm thẻ 2", {True:"Khớp", False:"Không khớp",
                                     None:"Chưa kiểm"}[result.alice_ok])
    if not result.bob_ok:
        st.warning("Bob không gửi phản hồi vì thẻ đầu không khớp. Vì vậy đổi tình huống chiều về chưa làm thay đổi kết quả. Hãy kiểm tra số phiên và BER ở mục Đổi ví dụ.")
    elif result.alice_ok is None:
        st.warning("Bob đã gửi thẻ 2 nhưng Alice không nhận được. Alice chỉ thấy thiếu phản hồi. Người mô phỏng mới biết thẻ bị mất ở đâu.")
    elif not result.alice_ok:
        st.warning(f"Alice nhận được thẻ nhưng dùng phiên {state.trial+1} thay cho phiên {state.trial} để đối chiếu. Bob đã kiểm thành công ở chiều đầu.")
    else:
        st.success("Cả hai phép kiểm bản ghi đều đạt. Bob chưa có thêm một thông báo cho biết Alice đã nhận được thẻ 2.")
    st.write(f"**Người học thấy** · QBER mẫu {t.qber:.0%}. Ở vị trí 1, 4, 6, Alice còn "
             f"**{t.bits('A', t.rest)}** và Bob còn **{t.bits('B', t.rest)}**. "
             "Hai thẻ chỉ kiểm tra bản ghi công khai, chưa xác minh các bit giữ kín.")
    with st.expander("Thẻ nào đã được tạo?"):
        st.write(f"**Thẻ 1** · {a} gửi {b} · `{result.tag_ab}`. Dữ liệu kiểm gồm loại bản tin, chiều gửi và bản ghi công khai của bài 2.")
        if result.tag_ba is not None:
            st.write(f"**Thẻ 2** · {b} gửi {a} · `{result.tag_ba}`. Phản hồi xác nhận bản ghi, gắn với thẻ 1 và có chiều gửi ngược lại.")
        else:
            st.write("**Thẻ 2** chưa được tạo.")
        st.write(f"Đã dùng **{result.used_mask_bits} bit mặt nạ**. Thẻ đã tạo vẫn tính ngay cả khi thất lạc. Mỗi thẻ dài 64 bit.")
    with st.expander("Tại sao cần nhiều ô nhớ hơn khi kiểm cả hai chiều?"):
        st.write("Bài này tách hai phần khóa riêng. Mỗi phần có 317 bit chọn hàm băm và 64 bit mặt nạ. KDC cấp 768 bit, dùng 381 bit đầu cho chiều đi và 381 bit tiếp theo cho chiều về, còn dư 6 bit.")
        rows = []
        for n in (1, 2):
            d = budget(n, state.ber/100)
            rows.append({"Cấu hình":"Một chiều" if n == 1 else "Hai chiều",
                         "Cấp (bit)":d["allocated"], "Cần sẵn (bit)":d["required"],
                         "Ô mỗi nút":d["cells"], "Cả hai giải mã đúng":f"{100*d['both_decode']:.2f}%".replace(".", ",")})
        st.dataframe(rows, hide_index=True)
        st.caption("Cùng BER, chuỗi dài hơn cần khôi phục nhiều khối hơn. Cột cuối là xác suất lý thuyết giải mã đúng mọi khối, giả sử các lỗi bit độc lập và KDC không nhiễu. Đây là hai cấu hình được chọn cho bài học.")
    st.markdown("**Phản biện** · Hai thẻ trong một phiên cho hai kết quả cục bộ. Đây chưa phải xác thực danh tính hoàn chỉnh hay tạo khóa QKD cuối. Phần này chưa xử lý nhiều phiên liên tiếp.")
    st.caption("Cách tách khóa theo chiều là lựa chọn của bài học. [Kiktenko và cộng sự](https://arxiv.org/pdf/1903.10237) mô tả cách đổi chiều thẻ qua các vòng khác nhau.")


@st.cache_data(show_spinner=False)
def _run_schedule(capacity, wrong):
    return switched_sessions(capacity, wrong)


def _wiring():
    fig = Figure(figsize=(8, 1.9), layout="constrained", facecolor="#f4f8fb")
    for ax, (mode, links) in zip(fig.subplots(1, 2), ROUTES.items()):
        ax.set(xlim=(-.2, 1.2), ylim=(-.38, 1.6))
        ax.set_axis_off()
        ax.text(.5, 1.4, mode, ha="center", weight="bold", color="#133553")
        for name, color in zip(links, ("#087961", "#31568a")):
            a, b = LINKS[name]
            ya, yb = 2-int(a[1]), 2-int(b[1])
            ax.annotate("", xy=(.90, yb), xytext=(.10, ya),
                        arrowprops=dict(arrowstyle="->", lw=2, color=color))
            ax.text(.24, ya + (yb-ya)*.18, name, color=color,
                    ha="center", va="center", bbox=dict(fc="#f4f8fb", ec="none", pad=1))
            for x, y, node in [(0, ya, a), (1, yb, b)]:
                ax.text(x, y, node, color="white", weight="bold", ha="center", va="center",
                        bbox=dict(boxstyle="round,pad=.35", fc=color, ec="none"))
    st.pyplot(fig)


def network_lab():
    st.markdown("## Khi A1 chuyển từ B1 sang B2, ai cấp khóa?")
    st.write("Bộ chuyển mạch ghép đường quang. KDC cấp khóa xác thực riêng cho từng cặp được ghép. Theo dõi A1 trong ba đợt liên tiếp.")
    _wiring()
    st.caption("BAR ghép thẳng A1 → B1 và A2 → B2. CROSS ghép chéo A1 → B2 và A2 → B1. Mũi tên chỉ chiều kiểm thẻ từ bên phát sang bên thu.")
    capacity = st.radio("Số thử thách đăng ký trước cho mỗi nút", [1, 2, 3], index=1,
                        horizontal=True, key="capacity")
    wrong = st.checkbox("Ở đợt 2, B2 ghi nhầm số phiên của L3", key="wrong_l3")
    st.caption("Một thử thách là mã chọn nhóm ô nhớ để đọc. Trong bài này, mỗi lần cấp khóa dùng một thử thách mới ở từng đầu. KDC đăng ký cả bốn nút một lần trước đợt 1.")
    runs = _run_schedule(capacity, wrong)
    rows = []
    for r in runs:
        status = {None: "Chưa có khóa", True: "Thẻ khớp", False: "Sai thẻ"}[r.verified]
        rows.append({"Đợt": f"{r.round_id} · {r.mode}", "Tuyến": r.link, "Cặp": f"{r.a} → {r.b}",
                     "Lượt còn ở A": f"{r.before_a} → {r.after_a}",
                     "Lượt còn ở B": f"{r.before_b} → {r.after_b}", "Bob": status})
    st.dataframe(rows, hide_index=True)
    if capacity < 3:
        st.info(f"Từ đợt {capacity+1}, mỗi nút đã hết thử thách. Chưa cấp được khóa nên chưa có thẻ để Bob kiểm. Tăng lên 3 và so lại.")
    else:
        st.success("Cả sáu lần ghép đều được cấp khóa. Khi trở lại BAR ở đợt 3, A1 và B1 dùng thử thách mới.")
    if wrong and capacity >= 2:
        st.warning("L3 được cấp khóa nhưng thẻ không khớp. L4 vẫn khớp. Lượt cấp khóa của A1 và B2 đã dùng, dù Bob từ chối bản ghi.")
    elif wrong:
        st.caption("L3 chưa có khóa ở đợt 2. Chọn ít nhất 2 thử thách mỗi nút để thấy ảnh hưởng của nhầm số phiên.")
    with st.expander("Đối chiếu các thử thách đã dùng tại A1"):
        st.dataframe([{"Đợt": r.round_id, "Đầu nhận": r.b,
                       "Mã thử thách A1": str(r.challenge_a) if r.challenge_a is not None else "Chưa cấp"}
                      for r in runs if r.a == "A1"], hide_index=True)
        st.write("Hai mã khác nhau vẫn có thể chọn một số ô nhớ trùng nhau. Bảng chỉ kiểm tra việc dùng mỗi mã một lần trong lịch này.")
    st.markdown("**Phản biện** · Mạng 2 bên phát × 2 bên thu có 4 cặp khả dĩ. Nếu chuẩn bị sẵn một bí mật cho mỗi cặp thì có 4 quan hệ. Dùng KDC cũng có 4 quan hệ thiết bị–KDC. Điểm khác là mỗi thiết bị chỉ cần đăng ký với trung tâm. Còn phải tính cả dữ liệu đăng ký và khả năng cấp tiếp.")
    st.caption("Thí nghiệm riêng với PUF không nhiễu và mẫu BB84 gốc. Thay lựa chọn sẽ chạy lại cả lịch từ đầu. Mỗi cặp dùng một thẻ một chiều. Chưa mô phỏng truyền quang thực, bộ đệm khóa hay xác thực hai chiều.")
    st.caption("[Konteli và cộng sự • Hình 1–2](https://arxiv.org/pdf/2510.17552) cung cấp ví dụ BAR/CROSS. Bài này ghép mô hình KDC riêng dựa trên [Nikolopoulos và Fischlin • mục 2.4](https://www.mdpi.com/2076-3417/14/1/464).")
