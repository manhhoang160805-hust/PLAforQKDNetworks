# Physical Layer Authentication for QKD Networks

## [▶ Mở mô phỏng ngay trên trình duyệt](https://manhhoang160805-hust.github.io/PLAforQKDNetworks/)

**Không cần cài Python hay đăng nhập GitHub.** Mở liên kết trên bằng trình duyệt để xem bài thực hành xác thực lớp vật lý cho mạng phân phối khóa lượng tử.

### Thử trong một phút

1. Mở [Phiên chuẩn](https://manhhoang160805-hust.github.io/PLAforQKDNetworks/#phien-1). Alice và Bob đều giữ `110`.
2. Chọn [Lỗi tại 6](https://manhhoang160805-hust.github.io/PLAforQKDNetworks/#phien-2). Hai thẻ vẫn khớp, QBER mẫu bằng 0%, nhưng Bob giữ `111`. Vị trí 6 nằm ngoài mẫu.
3. Mở [Tự đổi bit](https://manhhoang160805-hust.github.io/PLAforQKDNetworks/#thu), nhấn **Đưa 6 vào mẫu**. QBER đổi thành 50%. Bấm các số ở hàng **Bit Bob** để thử cách khác.

**Dùng khi không có mạng** · Chọn **Tải bản ngoại tuyến** cuối trang mô phỏng. Giữ tệp HTML vừa tải và nhấp đúp để mở lại. Nếu đã có [bản ZIP của dự án](https://github.com/manhhoang160805-hust/PLAforQKDNetworks/archive/refs/heads/main.zip), giải nén rồi mở `docs/index.html`.

Trình duyệt tính trực tiếp phần đổi bit và lấy mẫu. Các màn hình còn lại dùng 235 dòng kết quả từ Python, cho phép chọn 20 tình huống và các cấu hình chip, mạng, sợi, khóa ròng và kho SDN. Để tự chạy lại thuật toán, đổi tham số ngoài danh sách hoặc khảo sát nhiễu Raman, dùng bản Python bên dưới.

[Hướng dẫn thực hành](docs/THUC_HANH.md) · [Phiếu học một phiên](MOT_PHIEN.md) · [Bộ 20 kết quả](examples/sessions.csv) · [Phương pháp và giới hạn](docs/MO_HINH.md)

## Bản Python đầy đủ

**Windows, không cần gõ lệnh** · Cài Python 3.12 nếu máy chưa có, [tải ZIP](https://github.com/manhhoang160805-hust/PLAforQKDNetworks/archive/refs/heads/main.zip), giải nén toàn bộ và nhấp đúp `CHAY_MO_PHONG.bat` cạnh `app.py`. Lần đầu cần Internet để cài thư viện vào thư mục riêng `.venv`. Giữ cửa sổ lệnh khi sử dụng. Nếu trình duyệt chưa tự mở, chọn địa chỉ hiện trong cửa sổ. Nhấn Ctrl+C để dừng.

### Chạy từ dòng lệnh

Nếu đã tải ZIP và giải nén, mở terminal ở thư mục có `app.py` và bỏ qua hai lệnh đầu. Nếu dùng Git, chạy từ dòng đầu tiên.

**Windows PowerShell**

```powershell
git clone https://github.com/manhhoang160805-hust/PLAforQKDNetworks.git
Set-Location PLAforQKDNetworks
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503
```

**Linux hoặc macOS**

```bash
git clone https://github.com/manhhoang160805-hust/PLAforQKDNetworks.git
cd PLAforQKDNetworks
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503
```

Mở [ứng dụng trên máy](http://127.0.0.1:8503). Nhấn Ctrl+C trong terminal để dừng. Nếu cổng đang bận, chọn cổng khác trong lệnh và trong địa chỉ. Khi đã cài xong, các phép mô phỏng có thể chạy ngoại tuyến.

## Bắt đầu từ một phiên

```mermaid
flowchart TD
    P["SRAM-PUF của từng máy"] --> F["Sửa lỗi và trích xuất bí mật riêng"]
    F --> K["Mở hai gói khóa do KDC cấp"]
    K --> M["Xác thực bản ghi bằng MAC"]
    S["PSK nạp sẵn · đối chứng"] --> M
    B["BB84 · chọn cơ sở và đo"] --> T["Sàng lọc và lấy mẫu"]
    T --> R["Bản ghi công khai"]
    R --> M
    T --> H["Bit giữ kín · cần tiếp tục hậu xử lý"]
    M --> V["Bob kiểm thẻ đi"]
    V -->|Khớp và chọn hai chiều| A["Alice kiểm phản hồi nếu nhận được"]
```

| Màn hình | Thử thay đổi | Quan sát |
|---|---|---|
| Theo dõi một phiên | Lỗi 3, lỗi 6, số phiên, mất thẻ, nguồn khóa | Bảng bit, kết quả riêng từng bên, lý do, chi phí |
| Đối chiếu 20 tình huống | Chọn ca cần giải thích | Dự kiến và kết quả tính lại từ mô hình |
| Chip và cấp khóa | BER, Golay, Rep3 + Golay, 384 hoặc 768 bit | Tỷ lệ khớp, khoảng Wilson, số ô, chi phí đăng ký |
| Mạng bốn nút | Số thử thách, lỗi ở L3, chính sách nạp | Lịch BAR/CROSS/BAR hai chiều và sổ kho theo tuyến |
| Đo sợi quang | Chiều dài, dấu vết sợi và nhiễu | Từ chối nhầm, nhận nhầm và ảnh hưởng quang học |
| Dự toán khóa ròng | Số xung, cự ly, cơ sở X, một hoặc hai thẻ | Trước phí, sau phí, thiếu mẫu, điểm bắt đầu còn bit |

Muốn đổi nhiều biến, vào **Theo dõi một phiên → Tình huống → Tự chọn thông số**. Ở màn hình hẹp, bấm **»** góc trái để mở danh sách. Mỗi lần chọn là một lần tính lại độc lập. Riêng lịch mạng giữ trạng thái cấp khóa xuyên suốt ba đợt trong cùng lần chạy.

## Kiểm tra nhanh

| Ca hai chiều L1, lượt 1 | QBER mẫu | Bit A / B | Bob | Alice | Mặt nạ đã dùng |
|---|---|---|---|---|---|
| Chuẩn | 0% | 110 / 110 | Khớp | Khớp | 128 bit |
| Lỗi tại 6 | 0% | 110 / 111 | Khớp | Khớp | 128 bit |
| Lỗi tại 3 | 50% | 110 / 110 | Khớp | Khớp | 128 bit |
| Bob nhầm phiên | 0% | 110 / 110 | Không khớp | Chưa kiểm | 64 bit |
| Mất phản hồi | 0% | 110 / 110 | Khớp | Chưa kiểm | 128 bit |
| Alice nhầm phiên | 0% | 110 / 110 | Khớp | Không khớp | 128 bit |

Mẫu chỉ gồm vị trí 3 và 8. MAC bao phủ giá trị mẫu đã công bố và các trường công khai của phiên. Các bit giữ kín tại 1, 4, 6 nằm ngoài bản ghi. Chỉ người quan sát mô phỏng thấy cả hai chuỗi.

## Kiểm thử và xuất dữ liệu

Dùng Python của môi trường vừa tạo. Trên Linux hoặc macOS, thay `.\.venv\Scripts\python.exe` bằng `.venv/bin/python`.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe reproduce.py
.\.venv\Scripts\python.exe -m streamlit run app_hoc.py --server.address 127.0.0.1 --server.port 8502
```

- Lệnh đầu chạy kiểm thử chức năng và giao diện Streamlit.
- Lệnh thứ hai tạo sáu CSV trong `exports/`. Chọn `--output ten_thu_muc` để giữ riêng từng lần chạy. Những file trùng tên trong thư mục đích sẽ được ghi lại.
- Lệnh cuối mở [tám bài học từng bước](http://127.0.0.1:8502) ở một terminal khác nếu cần. Bài 5 có một phiên một chiều, kiểm hai chiều và lịch mạng một chiều. Bản chính ở cổng 8503 có lịch mạng hai chiều.

Để dựng lại bản web từ các CSV trong `examples/` và giao diện `web/demo.html`, chạy `python build_demo.py` bằng Python của môi trường đã cài. Lệnh `python build_demo.py --check` đối chiếu lại tệp `docs/index.html`. Bản web chứa dữ liệu và giao diện trong một tệp.

## Phạm vi kết luận

Đây là mô phỏng học tập dùng dữ liệu tổng hợp và hạt giống lặp lại được. Không dùng kết quả làm khóa cho hệ thống thật. Mô hình giả định đăng ký tin cậy, KDC trung thực và dữ liệu cấp khóa toàn vẹn. Chương trình không vận hành thiết bị lượng tử, chưa triển khai toàn bộ hậu xử lý BB84, chưa chứng minh an toàn đầu cuối và chưa chứng nhận tuân thủ tiêu chuẩn.

Phép đo OTDR, dự toán độ dài khóa hữu hạn và mô hình điều phối kho có giả định riêng. Không suy ra khóa thật từ ví dụ tám bit. Xem [cách tính, nguồn tham khảo và ranh giới của từng thí nghiệm](docs/MO_HINH.md).
