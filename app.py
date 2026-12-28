"""Start the public workbench with python -m streamlit run app.py."""
import streamlit as st

st.set_page_config(page_title="PLA · Phòng thực hành QKD", layout="wide",
                   initial_sidebar_state="expanded", page_icon=":material/hub:")
st.markdown("""
<style>
.block-container{max-width:1280px;padding:2.35rem 3.3rem 4rem}
[data-testid=stSidebar] [data-testid=stSidebarUserContent]{padding-top:2rem}
[data-testid=stSidebar] [role=radiogroup]{gap:.75rem}
[data-testid=stSidebar] label p{font-weight:550}
[data-testid=stMetricValue]{font-size:1.5rem;line-height:1.5}
[data-testid=stMetric]{min-width:100px}
h1{font-size:2.05rem!important;font-weight:720;letter-spacing:-.04em;padding-bottom:.45rem!important}
h2{font-size:1.42rem!important;letter-spacing:-.02em}
h3{font-size:1.19rem!important}
.kicker{color:#066e67;font-weight:700;font-size:.76rem;letter-spacing:.13em}
.side-title{font-weight:760;font-size:1.6rem;letter-spacing:-.04em;line-height:1.15;margin:.4rem 0 1rem}
.flow{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-bottom:10px}
.stage{padding:14px 15px;background:#eef5f5;border-radius:9px;position:relative;min-width:0}
.stage b,.stage small{display:block;overflow-wrap:anywhere}
.stage small{color:#405c6b;font-size:.81rem}
.stage b{font-size:1.16rem;line-height:1.5;margin:3px 0}
.stage.good{background:#e5f5ef;color:#07594e}
.stage.stop{background:#fff0e6;color:#8b4015}
.stage.info{background:#ecf3ff;color:#20477c}
.seq{background:#13374a;color:#edf9fb;border-radius:11px;padding:16px 21px;line-height:1.6}
.seq b{display:block;font-size:1.15rem;color:#9ae5d3;margin-bottom:4px}
.seq small{font-size:.9rem}
.bits{overflow-x:auto}
.bits table{border-collapse:collapse;width:100%;text-align:center;font-variant-numeric:tabular-nums}
.bits td,.bits th{padding:8px 10px;border:2px solid white;border-radius:6px}
.bits th{color:#25445c;background:#f0f4f8;font-size:14px}
.bits td{min-width:30px;font-size:15px;padding:7px 4px}
.bits th:first-child{text-align:left;white-space:nowrap}
.bits .keep{background:#e1f2ec;color:#005949}.bits .drop{background:#f4f6f7;color:#657889}
.bits .sample{background:#e1ecff;color:#174994}.bits .different{background:#ffe7ce;color:#893b05;font-weight:750}
@media(max-width:830px){.block-container{padding:3rem 1rem}.flow{grid-template-columns:repeat(2,minmax(0,1fr))}
h1{font-size:1.65rem!important}.stage{padding:10px}.stage b{font-size:.98rem}}
</style>""", unsafe_allow_html=True)

pages = ["Theo dõi một phiên", "Đối chiếu 20 tình huống", "Chip và cấp khóa",
         "Mạng bốn nút", "Đo sợi quang", "Dự toán khóa ròng"]
with st.sidebar:
    st.markdown('<div class="kicker">PLA / QKD</div><div class="side-title">Phòng thực hành<br>mạng lượng tử</div>', unsafe_allow_html=True)
    page = st.radio("Nội dung", pages, label_visibility="collapsed", key="nav")
    st.divider()
    st.caption("GỢI Ý LẦN ĐẦU")
    st.write("Chọn **Lỗi tại 6** rồi **Lỗi tại 3**. Theo dõi QBER, hai thẻ và phần bit còn lại.")
    st.caption("Dữ liệu mô phỏng có thể lặp lại. Không dùng cho khóa thật.")
    st.link_button("Mã nguồn và hướng dẫn ↗", "https://github.com/manhhoang160805-hust/PLAforQKDNetworks")
st.markdown(f'<div class="kicker">PHYSICAL LAYER AUTHENTICATION　/　{pages.index(page)+1:02d}</div>', unsafe_allow_html=True)
if page == pages[0]:
    from views.session import render
elif page == pages[1]:
    from views.session import render_matrix as render
elif page == pages[2]:
    from views.chip import render
elif page == pages[3]:
    from views.network import render
elif page == pages[4]:
    from views.optical import render
else:
    from views.budget import render
render()
