"""Chạy từ thư mục dự án bằng python -m streamlit run app_hoc.py."""
from pathlib import Path
import json
import streamlit as st
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from config import QkdDecoyConfig
from core.lesson import LINKS, decoding_rates, one_session, puf_reading, sketch_example
from core.lesson_otdr import lesson_otdr
from core.qkd_decoy_finite_key import compute_decoy_bb84_finite_key
from hoc_tung_buoc import (SINGLE, SWITCH, TWO_WAY, initialize, measurement, network_lab,
                           puf_controls, reset_example, retained, same_number, shared, two_way_lab)

st.set_page_config(page_title="PLA và QKD • ET3310", page_icon="🔑", layout="centered")
st.markdown("""
<style>
.block-container {max-width: 940px; padding-top: 3.1rem; padding-bottom: 3rem}
h1 {font-size: 2.06rem !important; letter-spacing: -.035em}
h2 {font-size: 1.35rem !important}
.eyebrow {font-size: .78rem; color: #12877e; font-weight: 700; letter-spacing: .09em}
.note {border-left: 3px solid #118578; padding: .45rem 1rem; margin: .6rem 0 1rem;
background: rgba(25,157,142,.07); line-height: 1.54}
[data-testid="stMetricValue"] {font-size:1.64rem}
[data-testid="stSidebar"] [role="radiogroup"] {gap:.87rem}
</style>
""", unsafe_allow_html=True)
chapters = ["01  Bài toán", "02  BB84 và QBER", "03  Xác thực bản tin", "04  Nhận dạng phần cứng",
            "05  Hai chip, một khóa", "06  Đo sợi quang", "07  Khóa ròng", "08  Tự bảo vệ bài"]
if "part" not in st.session_state:
    st.session_state.part = chapters[0]
initialize()


def goto(i):
    st.session_state.part = chapters[i]


def open_lab(lab):
    st.session_state.lab = lab
    goto(4)


def title(label, question, intro):
    st.markdown(f'<div class="eyebrow">ET3310　 /　 {label.upper()}</div>', unsafe_allow_html=True)
    st.title(question)
    st.write(intro)


def critique(s):
    st.markdown(f'<div class="note"><b>Phản biện</b><br>{s}</div>', unsafe_allow_html=True)


def reading(source):
    st.caption(source)


def count(n):
    return f"{n:,}".replace(",", ".")


def pct(v, places=2):
    return f"{v*100:.{places}f}%".replace(".", ",")


def table(rows):
    st.dataframe(rows, hide_index=True)


def metrics(values):
    for col, (label, value) in zip(st.columns(len(values)), values):
        col.metric(label, value)


def record_box(result):
    with st.expander("Xem bản ghi công khai hai phía"):
        st.caption("Các trường được biểu diễn bằng byte theo cùng một thứ tự. Vị trí tính từ 1.")
        a, b = json.loads(result["tx"]), json.loads(result["rx"])
        table([{"Trường": key, "Bên gửi": str(a[key]), "Bên nhận": str(b[key])} for key in a])
        st.markdown(f"Thẻ do {a['sender']} gửi · `{result['tag_hex']}` · 16 chữ số hệ 16 tương ứng 64 bit.")
        st.caption("Bản ghi chỉ chứa các trao đổi công khai của bài tập 8 vị trí. Không đưa bit giữ kín vào thẻ dưới dạng bản tin công khai.")


with st.sidebar:
    st.markdown("### Physical Layer Authentication for QKD Networks")
    st.caption("Học qua một ví dụ • Lý thuyết mật mã")
    chapter = st.radio("Chọn phần", chapters, key="part", label_visibility="collapsed")
    st.divider()
    st.button("Đặt lại ví dụ bài 2–5", on_click=reset_example)
    st.caption("Bài 2, 3 và hai mục kiểm thẻ ở bài 5 dùng chung ví dụ BB84. Bài 4 và 5 cùng mức BER và số lượt nhưng đọc những nhóm ô khác nhau. Mỗi lần đổi thông số là chạy lại mô phỏng. Không dùng khóa mô phỏng cho dữ liệu thật.")
    st.caption("Để so bảng hai chiều ở BER 0%, mở bài 5 → Kiểm tra hai chiều → Đổi ví dụ rồi chọn nút về L1.")
    sheet = Path(__file__).resolve().with_name("MOT_PHIEN.md")
    if sheet.is_file():
        st.download_button("Tải phiếu thực hành", sheet.read_bytes(), file_name=sheet.name, mime="text/markdown")
i = chapters.index(chapter)
st.progress((i+1)/len(chapters), text=f"Bài {i+1} / {len(chapters)}")

if i == 0:
    title("Từ slide tới đề tài", "Bob đang kiểm tra điều gì?",
          "Trong sơ đồ mã hóa đối xứng, Alice và Bob đã có khóa chung. Bài này lùi lại một bước. Họ muốn tạo thêm khóa bằng phân phối khóa lượng tử (QKD). Làm sao Bob biết bản tin thỏa thuận đến từ bên đang giữ bí mật đã cấp cho Alice?")
    st.markdown("## Ba việc dễ bị lẫn")
    st.markdown("""
| Câu hỏi | Bằng chứng trong mô hình |
|---|---|
| Chip có khôi phục được bí mật đăng ký? | Đọc đặc trưng phần cứng (PUF), sửa lỗi và tái tạo khóa cục bộ. |
| Bản ghi đến từ bên giữ khóa và còn nguyên vẹn? | Bob kiểm tra mã xác thực bản tin (MAC) bằng bản sao khóa của mình. |
| Đây có còn là tuyến quang đã đăng ký? | OTDR so đường tán xạ với mẫu tham chiếu. |
""")
    st.markdown("## Thứ tự một phiên mô phỏng")
    st.markdown("""
1. **Trước phiên** · Đăng ký chip với trung tâm tin cậy KDC. Hai đầu nhận khóa xác thực ban đầu **K_auth**, hoặc đã có khóa chia sẻ trước (PSK).
2. **Trong phiên** · Alice phát trạng thái lượng tử. Hai bên trao đổi công khai cơ sở và mẫu kiểm tra. MAC ràng buộc bản ghi với khóa xác thực. OTDR có thể giám sát riêng tuyến quang.
3. **Sau khi đủ điều kiện** · QKD còn cần ước lượng lỗi, sửa lỗi, xác minh và khuếch đại riêng tư để có **K_QKD**. Ứng dụng như AES có thể dùng khóa được cấp sau đó.
""")
    critique("PUF cung cấp đặc trưng vật lý cho bước khởi tạo. Chỉ đọc đúng chip chưa chứng minh danh tính qua mạng. Bài 5 cho phép so sánh một thẻ với hai thẻ trên cùng bản ghi. Chưa có dữ liệu ứng dụng được mã hóa.")
    st.markdown("## Thử trước khi xem công thức")
    st.write("Lần đầu học, mở bài 2 và chọn **Lỗi tại 6**. Sang bài 3, dự đoán thẻ có khớp không. Khi đã hiểu từng khối, quay lại đây để mở nhanh bài 5.")
    col_a, col_b, col_c = st.columns(3)
    col_a.button("Theo dõi một phiên", on_click=open_lab, args=(SINGLE,))
    col_b.button("Kiểm tra hai chiều", on_click=open_lab, args=(TWO_WAY,))
    col_c.button("Thử đổi cặp trong mạng", on_click=open_lab, args=(SWITCH,))
    st.caption("Có thể tải phiếu thực hành ở thanh bên để so năm tình huống và xem cách giải thích từng kết quả.")
    reading("Ôn nhanh • K_auth dùng để kiểm tra bản ghi. K_QKD là đầu ra mong muốn sau khi hoàn thành giao thức phân phối khóa.")

elif i == 1:
    title("BB84", "Gửi 8 vị trí, vì sao chỉ còn 3 bit?",
          "Cơ sở là cách chuẩn bị hoặc đo qubit. Ví dụ Z dùng hai hướng ngang và dọc, X dùng hai hướng chéo. Trong mô hình lý tưởng, cùng cơ sở thì kết quả khớp. Khác cơ sở thì kết quả ngẫu nhiên, có thể trùng do may mắn. Hai bên loại vị trí khác cơ sở.")
    t = measurement()
    case = st.session_state.measurement
    rows = []
    for j in range(1,9):
        rows.append({"Vị trí":j, "Bit Alice":t.alice[j-1], "Cơ sở Alice":t.bases_a[j-1],
                     "Cơ sở Bob":t.bases_b[j-1], "Bit Bob":t.bob[j-1],
                     "Xử lý":"Loại" if j not in t.kept else "Công khai kiểm tra" if j in t.sample else "Giữ lại"})
    table(rows)
    st.caption("Người học thấy cả hai phía. Trong phiên thật, hai bên giữ kín các bit còn lại. Tám kết quả và mẫu 3, 8 được chọn trước để dễ tính tay.")
    metrics([("Trùng cơ sở", "5 / 8"),("Lỗi trong mẫu", f"{t.errors} / 2"),("QBER mẫu",pct(t.qber,0))])
    st.write(f"Giữ 1, 3, 4, 6, 8. So hai vị trí 3 và 8 rồi bỏ chúng. Ở 1, 4, 6, Alice còn **{t.bits('A',t.rest)}** và Bob còn **{t.bits('B',t.rest)}**.")
    if case == "Lỗi tại 6":
        st.warning("Mẫu không chứa vị trí 6. Hai chuỗi vẫn khác nhau dù QBER mẫu bằng 0%.")
    elif case == "Lỗi tại 3":
        st.info("Mẫu có một lỗi trong hai bit. QBER mẫu bằng 50% dù phần còn lại tình cờ trùng.")
    else:
        st.info("Thử chọn “Lỗi tại 6”. Trước khi chọn, hãy dự đoán QBER của mẫu có đổi không.")
    critique("Tỷ lệ lỗi bit lượng tử (QBER) trong mẫu là số bit sai chia số bit đem so. Nó không đo danh tính. Ba bit còn lại chưa qua hậu xử lý, chưa thể gọi là khóa bí mật cuối.")
    reading("[Scarani và cộng sự • Hai kênh của QKD](https://arxiv.org/abs/0802.4155)")

elif i == 2:
    title("Một thẻ Wegman–Carter", "Bản ghi có đúng như Alice gửi?",
          "Alice và Bob đã có bí mật chung PSK. Alice tạo thẻ từ bản ghi công khai và bí mật. Bob tự tính thẻ trên bản ghi mình nhận rồi so khớp. Bản ghi vẫn đọc được.")
    t = measurement()
    same = same_number()
    trial = st.session_state.trial
    r = one_session("PSK", st.session_state.pair, trial=trial, same_record=same, trace=t)
    st.caption(f"Cặp {r['a']} → {r['b']} · dùng khóa chia sẻ trước. Đổi cặp hoặc số lượt ở bài 5.")
    metrics([("QBER mẫu", pct(r["qber"],0)),("Số phiên Alice / Bob",f"{trial} / {trial if same else trial+1}"),
             ("Bob kiểm thẻ","Khớp" if r["verified"] else "Không khớp")])
    retained(t, r["verified"])
    record_box(r)
    st.markdown("## Thẻ được tạo thế nào?")
    st.code("t = H_k(bản ghi) XOR r",language=None)
    st.markdown("""
- **H_k** là phép băm được chọn bằng khóa bí mật. Code dùng hai phép băm đa thức, sau đó nén bằng ma trận Toeplitz.
- **r** là mặt nạ bí mật mới, dài 64 bit cho một thẻ. XOR là cộng từng bit theo modulo 2.
- **t** là thẻ 64 bit. Ví dụ này cần 317 bit chọn hàm băm và 64 bit mặt nạ, tổng 381 bit ban đầu.
""")
    critique("Sai số phiên có thể làm thẻ không khớp dù QBER bằng 0. Chỉ kết luận rằng kiểm tra thất bại. Lý do có thể là khác khóa hoặc khác bản ghi. Băm công khai đơn thuần không xác nhận nguồn. MAC dùng khóa chung nên cũng không phải chữ ký số.")
    reading("[Kiktenko và cộng sự](https://arxiv.org/abs/1903.10237) • Ở đây chỉ tính một thẻ, chưa triển khai lịch ping-pong nhiều vòng.")
elif i == 3:
    title("PUF và bộ trích xuất", "Cùng một chip, sao hai lần đọc lại khác?",
          "SRAM-PUF tận dụng sai khác chế tạo giữa các ô nhớ lúc cấp nguồn. Mô phỏng cho mỗi ô một độ lệch cố định rồi thêm nhiễu ở lần đọc. Ta muốn khôi phục cùng bí mật dù một số bit thay đổi.")
    st.markdown("## Thử sửa một nhóm 3 bit")
    s = st.radio("Đăng ký W = 101. Lần sau đọc được", ["101", "100", "000"], index=1, horizontal=True)
    helper,word,fixed,restored = sketch_example(s)
    st.code(f"Đăng ký   101 XOR 111 = {helper}   (lưu dữ liệu trợ giúp)\nĐọc lại   {s} XOR {helper} = {word}   (từ mã có thể có lỗi)\nĐa số     {word}         → {fixed}\nKhôi phục {fixed} XOR {helper} = {restored}",language=None)
    if restored=="101":
        st.success("Khôi phục đúng chuỗi gốc. Đổi sang 000 để xem khi đa số bị sai.")
    else:
        st.warning("Hai bit đã thay đổi. Mã lặp ba không khôi phục đúng trong trường hợp này.")
    st.caption("Ví dụ chỉ minh họa sửa lỗi bằng một từ mã 111. Trong dự án, từ mã được chọn ngẫu nhiên. Sau khi phục hồi đáp ứng, bộ trích xuất còn dùng băm Toeplitz để tạo 384 bit.")
    st.markdown("## Chạy mô hình SRAM trong dự án")
    ber, trial = puf_controls()
    st.caption("BER 5% nghĩa là trung bình khoảng 5 trên 100 bit đọc khác lúc đăng ký. Hiệu quả sửa lỗi còn tùy các bit lệch tập trung trong cùng một khối hay rải ra nhiều khối.")
    rows = []
    for rep in (False, True):
        x = puf_reading(ber/100, rep, 16 + trial)
        rows.append({"Mã sửa lỗi":"Rep3 + Golay" if rep else "Golay", "Bit thô":count(x["n"]),
                     "Số bit lệch":x["changed"],"Khóa lần này":"Khớp" if x["recovered"] else "Khác",
                     "Lỗi lý thuyết / nút":pct(x["theory"],4)})
    table(rows)
    st.write(f"Với Rep3 + Golay, A1 và B1 ở lần đọc chuẩn khác nhau tại **{count(x['between'])}/{count(x['n'])}** vị trí. Khoảng cách Hamming là số vị trí hai chuỗi khác nhau.")
    critique("Golay sửa tối đa 3 lỗi bất kỳ trong 23 bit. Rep3 lặp từng bit của từ mã ba lần trước khi ghép với dữ liệu PUF. Đổi lại, cần nhiều ô hơn. Cột cuối tính xác suất có khối giải mã sai khi lỗi độc lập. Một lần khớp không xác nhận xác suất đó hay độ bí mật của khóa.")
    reading("[Dodis và cộng sự • Sửa sai và trích xuất](https://www.cs.bu.edu/~reyzin/papers/fuzzy.pdf) · Giả định 0,90 bit min-entropy mỗi bit thô là đầu vào mô hình, chưa đo trên chip.")

elif i == 4:
    title("Trọng tâm • PUF, KDC và MAC", "Hai chip khác nhau, sao lại có khóa chung?",
          "Chip giúp mỗi thiết bị tái tạo bí mật riêng. Trung tâm phân phối khóa KDC chọn một khóa xác thực cho cặp thiết bị và bọc riêng cho từng đầu.")
    lab = st.radio("Chọn thí nghiệm", [SINGLE, TWO_WAY, SWITCH], horizontal=True, **shared("lab"))
    if lab == SWITCH:
        network_lab()
    elif lab == TWO_WAY:
        two_way_lab()
    else:
        st.markdown("## 1 · Ai biết khóa nào?")
        st.markdown("""
| Bí mật ví dụ | Ai có thể biết? | Dùng để làm gì? |
|---|---|---|
| 1011 | Alice và KDC | Mở gói gửi cho Alice |
| 0101 | Bob và KDC | Mở gói gửi cho Bob |
| 1100 | Alice, Bob và KDC | Minh họa khóa xác thực chung K_auth |
""")
        with st.expander("Tính tay hai gói bằng XOR"):
            st.code("KDC bọc cho Alice   1100 XOR 1011 = 0111\nAlice mở gói        0111 XOR 1011 = 1100\n\nKDC bọc cho Bob     1100 XOR 0101 = 1001\nBob mở gói          1001 XOR 0101 = 1100", language=None)
            st.write("XOR hai lần với cùng chuỗi trả lại giá trị ban đầu. Phép XOR tự nó không xác thực gói. Đây là ví dụ bốn bit riêng, không lấy ba bit từ bài 2 hoặc bài 4.")
        st.markdown("## 2 · So hai cách lấy khóa cho cùng bản ghi")
        link = st.radio("Cặp đang xét", list(LINKS), horizontal=True, **shared("pair"),
                        format_func=lambda x: f"{x} · {' → '.join(LINKS[x])}")
        ber, trial = puf_controls()
        t = measurement()
        same = same_number()
        compare = []
        for method in ("PSK", "PUF"):
            r = one_session(method, link, ber/100, trial, same, trace=t)
            compare.append({"Cách cấp khóa":"PSK có sẵn" if method=="PSK" else "PUF + KDC",
                            "Đầu vào":f"{r['available']} bit",
                            "Cả hai đúng khóa gốc?":"Có" if r["matched"] else "Không",
                            "QBER mẫu":pct(r["qber"],0), "Bob kiểm thẻ":"Khớp" if r["verified"] else "Không khớp"})
        table(compare)
        st.caption("Chỉ người mô phỏng thấy cột đối chiếu khóa gốc. Bob tự kiểm thẻ bằng khóa bên mình. PSK được nạp đúng từ đầu, nên không chịu nhiễu đọc chip.")
        st.markdown("## 3 · Đọc kết quả hàng PUF + KDC")
        retained(t, r["verified"])
        if not r["matched"]:
            st.write("Trong lượt này, có ít nhất một đầu khôi phục sai khóa. " + ("Hai bản ghi vẫn giống nhau." if same else "Số phiên cũng khác. Bỏ chọn ô nhầm số phiên để tách riêng từng nguyên nhân."))
        elif not same:
            st.write("Hai đầu đều có đúng khóa. Mở bản ghi bên dưới và tìm dòng **session** để giải thích kết quả.")
        record_box(r)
        with st.expander("BER của chip ảnh hưởng thế nào đến cả cặp?"):
            st.write("Với Rep3 + Golay, mỗi nút dùng 6.279 ô nhớ chia thành 91 khối. Gọi p là xác suất một đầu giải mã đúng toàn bộ các khối. Nếu hai đầu độc lập, cùng mức BER, xác suất cả hai cùng đúng là p × p.")
            rates = []
            for level in sorted({5, 10, 15, ber}):
                single, pair = decoding_rates(level/100)
                rates.append({"BER mục tiêu":f"{level}%", "Một đầu đúng":pct(single,4),
                              "Cả hai đúng":pct(pair,4)})
            table(rates)
            st.caption("Lý thuyết với lỗi bit độc lập, KDC đọc không nhiễu. Đây là xác suất giải mã đúng mọi khối trước bước trích xuất. Bảng không đo tỷ lệ MAC thành công hay xác suất nhận nhầm thiết bị.")
        st.write("**Thử tiếp** · Chọn L1, lượt 1, bỏ chọn nhầm số phiên. So BER 0% và 15%. Sau đó trở về 0% và đổi số phiên. Cột nào thay đổi trong từng trường hợp?")
        critique("PUF cung cấp 384 bit, dùng 317 + 64 bit cho một thẻ và để dư 3 bit. KDC biết khóa khởi tạo. Đăng ký, gói cấp khóa và dữ liệu trợ giúp được giả định toàn vẹn. Thẻ một chiều chỉ kiểm tra bản ghi, chưa có xác thực thiết bị hai chiều hay khóa QKD cuối.")
        reading("[Nikolopoulos và Fischlin • Hình 6–7](https://www.mdpi.com/2076-3417/14/1/464) · Cách bọc riêng cho từng đầu là lựa chọn của dự án.")
        col_a, col_b = st.columns(2)
        col_a.button("Kiểm tra hai chiều", on_click=open_lab, args=(TWO_WAY,))
        col_b.button("Thử đổi cặp trong mạng", on_click=open_lab, args=(SWITCH,))

elif i == 5:
    title("Mở rộng • OTDR", "Một sợi quang có thể bị nhận nhầm không?",
          "OTDR phát xung sáng và đo phần tán xạ ngược theo khoảng cách. Ta lấy dấu vết sợi A lúc đăng ký, so với lần đo lại A và một sợi B cùng độ dài.")
    km=st.select_slider("Chiều dài mỗi sợi (km)", [10,15,20,25,30,35,40], value=20)
    d=lesson_otdr(km)
    fig=Figure(figsize=(8,2.65),layout="constrained")
    ax=fig.subplots()
    for k,l,c in [("reference","A lúc đăng ký","#0c3963"),("observed","A đo lại","#12927f"),("other","B","#bd6230")]:
        ax.plot(d["z_km"][:180],d[k][:180],color=c,label=l,lw=1.35)
    ax.set_xlabel("Vị trí trên sợi (km)")
    ax.set_ylabel("Sai lệch (dB)")
    ax.legend(ncol=3,fontsize=8,loc="upper right")
    ax.grid(alpha=.16)
    st.pyplot(fig)
    st.caption("Hình phóng to 180 mẫu đầu sau khi bỏ biên và xu hướng suy hao. Tương quan Pearson r tính trên toàn bộ vùng đo hợp lệ. r gần 1 nghĩa là hai đường biến thiên gần cùng dạng.")
    metrics([("r của A với lần đo lại", f"{d['correlation']:.3f}"),("r của A với B",f"{d['other_correlation']:.3f}")])
    st.markdown("## Từ chối nhầm hay chấp nhận nhầm?")
    st.write("Hãy chọn 35 km. Hai hàng đầu lẽ ra phải được chấp nhận. Hàng cuối gồm các sợi khác A nên lẽ ra phải bị từ chối. Bảng đếm số lần quyết định sai.")
    tests = [
        ("Đo lại A 100 lần, so với A", "Từ chối nhầm", "false_alarms", "repeats"),
        ("100 sợi, mỗi sợi so với mẫu riêng", "Từ chối nhầm", "control_false_alarms", "control_fibers"),
        ("100 sợi trên, cùng so với mẫu A", "Chấp nhận nhầm", "false_accepts", "control_fibers")]
    table([{"Phép thử":name, "Loại lỗi":kind,
            "Nhiễu như nhau":f"{d['old_'+key]} / {d[size]}",
            "Nhiễu theo vị trí":f"{d['weighted_'+key]} / {d[size]}"}
           for name, kind, key, size in tests])
    st.markdown("Càng xa, mô hình càng thêm nhiều nhiễu. Cách cũ chia mọi sai lệch bình phương cho cùng phương sai. Cách mới ước lượng độ lệch chung có trọng số rồi chia theo phương sai từng vị trí.")
    with st.expander("Điều kiện của phép thử"):
        st.write("Hai luật cùng yêu cầu r ≥ 0,70 và điểm sai lệch ≤ 2,5. Mẫu đăng ký lý tưởng, trung bình 256 xung mỗi lần đo lại, nhiệt độ tăng 2 °C và nguồn lệch +0,05 dB. Hai hàng cuối dùng chung 100 lần đo trên 100 sợi khác A cùng độ dài, mỗi sợi đo một lần. Đây là loạt mới, khác loạt 300 lần trong bản phản biện.")
    critique("0/100 nghĩa là chưa quan sát thấy lỗi trong loạt thử này. Mẫu A lý tưởng, mức nhiễu đã biết theo mô hình. Cần hiệu chuẩn và đánh giá riêng trên dữ liệu thực. Dấu vết phù hợp với sợi A cũng chưa xác nhận danh tính đầu xa.")
    reading("[Smirnov và cộng sự • Dấu vết sợi quang](https://www.mdpi.com/1424-8220/23/14/6390)")
elif i == 6:
    title("Mở rộng • Độ dài khóa", "QBER như nhau, số bit dùng được có bằng nhau?",
          "Đây là phép tính riêng trên tuyến 20 km, không lấy ba bit ở bài 2. Nguồn phát chọn 3 mức cường độ để ước lượng số sự kiện đơn photon. Cơ sở X dành cho tạo khóa, Z giúp ước lượng lỗi pha.")
    n=st.select_slider("Số xung phát N", [400,17_135_999,17_136_000,20_000_000,100_000_000],value=100_000_000,format_func=count)
    rows=[]
    for p in (.50,.75,.90):
        fk=compute_decoy_bb84_finite_key(20,n,QkdDecoyConfig(p_x_basis=p),auth_otp_cost_bits=64)
        nz=fk.n_x_total*((1-p)/p)**2
        rows.append({"Chọn X":pct(p,0),"QBER dự kiến":pct(fk.qber_x,3),"Đếm Z kỳ vọng":f"{nz:,.2f}".replace(","," ").replace(".",","),
                     "Trước phí":count(fk.raw_secret_key_bits),"Ròng (bit)":count(fk.net_secret_key_bits)})
    table(rows)
    st.markdown("**Vì sao bài 3 cần 381 bit mà ở đây chỉ trừ 64?** Thẻ đầu tiên cần sẵn 317 bit chọn hàm băm và 64 bit làm mặt nạ. Bảng này chỉ dành 64 bit để bù mặt nạ cho một thẻ theo giả định tái sử dụng phần chọn hàm băm. Kết quả ròng lấy tối thiểu bằng 0, chưa trừ chi phí khởi tạo hay đăng ký.")
    if n==400:
        st.info("Ở 75% chọn X chỉ còn khoảng 0,75 lượt trùng Z được phát hiện theo kỳ vọng. Hàm dừng sớm vì thiếu mẫu. Không có phép đo lỗi pha 50% ở đây.")
    elif n in (17_135_999,17_136_000):
        st.info("Theo dõi hàng 75%. Từ 64 lên 65 bit trước phí thì phần ròng đổi từ 0 thành 1. Đây là mốc tính toán của cấu hình này.")
    else:
        st.info("Chọn X với xác suất 90% ở mỗi bên thì cùng chọn Z chỉ còn 10% × 10% = 1%. Mẫu nhỏ khiến cận lỗi pha kém chặt. Chọn X quá ít lại thiếu dữ liệu tạo khóa.")
    critique("Bảng dùng số đếm kỳ vọng và ước lượng chi phí sửa lỗi. Không có phép đo photon hay khóa cuối thực. So sánh ba cấu hình chưa đủ kết luận phương án nào tối ưu cho mọi tuyến.")
    reading("[Lim và cộng sự • Công thức (1)–(5)](https://arxiv.org/pdf/1311.7129) · 1550 nm, 0,20 dB/km, đầu thu 20%, sai lệch 1,5%, không thêm Raman.")

else:
    title("Kiểm tra cách hiểu", "Bạn có thể tự giải thích từng khối?",
          "Chọn một câu trả lời trước khi xem giải thích. Hãy chú ý điều mỗi phép đo thực sự kiểm tra.")
    questions=[
        ("1. QBER mẫu bằng 0 cho biết điều gì?",["Đúng thiết bị","Mẫu được so không có lỗi","Đã có khóa bí mật"],1,"Mẫu 3 và 8 không nói gì chắc chắn về bit 6 hay danh tính."),
        ("2. PUF hai chip khác nhau, vì sao vẫn có K_auth chung?",["KDC bọc cùng khóa cho hai bên","Golay biến mọi đáp ứng thành một chuỗi","OTDR cấp khóa"],0,"Mỗi chip chỉ khôi phục bí mật riêng. KDC biết khóa xác thực ban đầu."),
        ("3. Thẻ MAC khớp thì suy ra điều gì dưới giả định của bài?",["Mọi bit còn lại đều khớp","Sợi quang không đổi","Bản ghi phù hợp với bên nắm khóa"],2,"Thẻ kiểm tra bản ghi công khai. Các bit giữ kín chưa qua xác minh."),
        ("4. 0 lần báo nhầm trên 100 lần đo lại một sợi có đủ khẳng định hệ thống tốt?",["Đủ cho mọi tuyến","Chưa đủ, còn thiếu thử nghiệm trên nhiều sợi và tỷ lệ phát hiện"],1,"Kiểm tra sợi đúng mới trả lời một nửa bài toán phân loại."),
        ("5. Vì sao p_X từ 75% lên 90% có thể làm giảm khóa ròng?",["Ít mẫu Z hơn","MAC tự tăng độ dài","PUF mất khả năng sửa lỗi"],0,"Thiếu mẫu Z làm ước lượng lỗi pha thận trọng hơn.")
    ]
    with st.form("quiz"):
        answers=[st.radio(q,opts,index=None,key=f"answer{j}") for j,(q,opts,_,_) in enumerate(questions)]
        check=st.form_submit_button("Đối chiếu và giải thích")
    if check:
        total=sum(a==opts[correct] for a,(_,opts,correct,_) in zip(answers,questions))
        st.subheader(f"Bạn trả lời đúng {total}/{len(questions)} câu")
        for j,(a,(_,opts,correct,why)) in enumerate(zip(answers,questions),1):
            (st.success if a==opts[correct] else st.info)(f"Câu {j} · {opts[correct]}. {why}")
    critique("Đóng góp có thể trình bày là mô phỏng PUF, KDC và kiểm tra bản ghi QKD theo một hoặc hai chiều, kèm đo độ ổn định. Chưa có kiểm thử thiết bị ngoài đời, chứng minh an toàn đầu cuối hoặc chứng nhận tiêu chuẩn.")

st.divider()
left,right=st.columns(2)
if i>0:
    left.button("← Bài trước",on_click=goto,args=(i-1,))
right.button("Bài tiếp theo →" if i+1<len(chapters) else "Về bài 1",on_click=goto,
             args=((i+1)%len(chapters),),type="primary")
