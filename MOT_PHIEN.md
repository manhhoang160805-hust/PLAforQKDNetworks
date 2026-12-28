# Theo dõi một phiên từ chip đến bản ghi

**Physical Layer Authentication for QKD Networks** · Phiếu thực hành ET3310

Mở [bản học trên máy](http://127.0.0.1:8502), chọn **Đặt lại ví dụ bài 2–5**. Nút này đưa BER chip về 5%. Chọn lại 0% khi đối chiếu bảng ở mục 2. Trước mỗi lần bấm, thử đoán cột nào sẽ đổi. [Cách chạy lại](README.md)

Phiếu này theo mục **Một phiên** với một thẻ từ Alice sang Bob. Sau phần 2, chọn **Kiểm tra hai chiều** trong bài 5 để xem sơ đồ và cách Alice kiểm phản hồi của Bob.

## 1. Nếu có khóa rồi, tại sao còn làm QKD?

Hãy hình dung A1 hôm nay kết nối B1, lát nữa kết nối B2. Trước khi tin vào các bản tin trao đổi công khai, mỗi cặp cần có cách xác thực. Bài này chọn cách cấp cho cặp đó một bí mật ban đầu. QKD có mục đích tạo thêm khóa mới cho hai đầu qua giao thức phân phối khóa. [Scarani và cộng sự](https://arxiv.org/abs/0802.4155)

| Thời điểm | Ai làm gì? | Kết quả cần phân biệt |
|---|---|---|
| Đăng ký tin cậy | KDC tạo dữ liệu đăng ký cho từng thiết bị có PUF, tức phần cứng có đáp ứng phụ thuộc chip. | Chưa có khóa QKD. |
| Khởi tạo A1–B1 | KDC chọn khóa xác thực, bọc riêng cho A1 và B1. Mỗi bên đọc chip, sửa lỗi, trích lại bí mật riêng để mở gói. | Hai bên dự kiến có cùng **K_auth**. KDC biết khóa này. |
| Truyền lượng tử | Alice chuẩn bị các trạng thái, Bob đo. Hai bên công khai cơ sở đo và một mẫu bit. | Các bit giữ lại còn có thể lệch. |
| Xác thực bản ghi | Alice gửi thẻ MAC. Bob kiểm bằng bản ghi và khóa phía mình. | Bob quyết định có chấp nhận bản ghi theo phép kiểm này. |
| Sau phần mô phỏng | Giao thức đầy đủ còn phải đáp ứng yêu cầu xác thực hai phía, ước lượng tham số, sửa lỗi, xác minh và khuếch đại riêng tư. | Chỉ khi các điều kiện đều đạt mới có thể cấp **K_QKD**. |

**Phần vật lý ở đâu?** Chip SRAM cung cấp dữ liệu để tái tạo bí mật cục bộ. Bob nhận thẻ MAC qua kênh cổ điển, không trực tiếp đo chip của Alice. Vì thế, nên gọi đây là *xác thực bản ghi có hỗ trợ của PUF*. Bài 6 xét một đối tượng vật lý khác là sợi quang.

## 2. Điểm dễ trả lời sai nhất khi bảo vệ

Ở bài 2, chọn **Lỗi tại 6**. Cơ sở trùng tại 1, 3, 4, 6, 8. Hai bên công khai vị trí 3 và 8, đều đọc được `10`. Vì thế QBER mẫu bằng 0/2. Ba vị trí 1, 4, 6 cho `110` và `111`.

Sang bài 3, mở **Xem bản ghi công khai hai phía**. Có số phiên, định danh, hai chuỗi cơ sở, vị trí kiểm tra và hai mẫu. Bạn có thể thấy *cơ sở* ở vị trí 6, còn *giá trị bit* tại đó được giữ kín. Đó là lý do MAC vẫn khớp.

Sang bài 5, chọn **Một phiên**, L1, lượt 1. Trước mỗi dòng, đưa những lựa chọn còn lại về dòng gốc.

| Chỉ thay đổi một thứ | QBER mẫu | Bit còn lại A / B | MAC dùng PSK | MAC dùng PUF + KDC |
|---|---|---|---|---|
| Gốc, BER chip 0%, không lỗi, đúng số phiên | 0% | 110 / 110 | Khớp | Khớp |
| Lỗi tại 6 | 0% | 110 / 111 | Khớp | Khớp |
| Lỗi tại 3 | 50% | 110 / 110 | Khớp | Khớp |
| Bob ghi phiên 2 thay vì 1 | 0% | 110 / 110 | Không khớp | Không khớp |
| BER chip 15% | 0% | 110 / 110 | Khớp | Không khớp trong lượt này |

**Tại sao QBER 50% mà thẻ vẫn khớp?** Cả hai bản ghi cùng ghi rằng Alice công bố `10` còn Bob công bố `00`. Hai giá trị đo khác nhau, nhưng nội dung hai bên ghi lại giống nhau. Thẻ hợp lệ chưa cho phép dùng ba bit còn lại làm khóa.

**Tại sao nhiễu chip không đổi QBER?** Hai loại lỗi được tạo riêng. BER của PUF thuộc bước đọc bộ nhớ. QBER thuộc mẫu đo BB84. Kết quả cho thấy cách mô hình tách hai nguyên nhân.

## 3. Một lần thành công có đủ kết luận?

Với Rep3 + Golay, ở BER 10%, lý thuyết cho xác suất một đầu giải mã đúng toàn bộ các khối khoảng 72,33%. Giả sử hai đầu độc lập và cùng mức nhiễu, xác suất cả hai cùng đúng bằng khoảng 0,723346 × 0,723346 ≈ **52,32%**.

Đây là xác suất giải mã trong mô hình lỗi bit độc lập, phía KDC đọc lý tưởng. Tỷ lệ thành công của MAC còn phụ thuộc bản ghi và khóa thực sự được dùng. Muốn xem phép tính, mở **BER của chip ảnh hưởng thế nào đến cả cặp?** trong bài 5.

## 4. Vì sao tên đề tài có chữ Networks?

Chọn **Đổi cặp trong mạng**, đặt 2 thử thách mỗi nút và bật **Ở đợt 2, B2 ghi nhầm số phiên của L3**.

| Đợt | Cặp đang xét | Điều cần quan sát |
|---|---|---|
| 1 · BAR | A1 → B1, A2 → B2 | Mỗi nút dùng một thử thách, còn một. Hai thẻ khớp. |
| 2 · CROSS | A1 → B2, A2 → B1 | A1 đổi đối tác nên KDC cấp khóa cho cặp mới. L3 sai thẻ, L4 khớp. Mỗi nút còn 0 lượt. |
| 3 · BAR | A1 → B1, A2 → B2 | Hết dữ liệu cấp khóa. Cả hai cặp dừng trước bước tạo thẻ. |

Tăng lên 3 thử thách. Đợt cuối chạy được với dữ liệu cấp mới. **Thất bại trước khi cấp khóa và thất bại khi kiểm thẻ là hai kết quả khác nhau.** Số lượt hữu hạn là giả định của chương trình. Mạng không tự bổ sung lượt trong thí nghiệm này.

Với 2 đầu phát và 2 đầu thu có 4 cặp khả dĩ. Nếu nạp một bí mật cho mỗi cặp, có 4 quan hệ. Dùng KDC cũng có 4 quan hệ thiết bị–trung tâm. Lợi ích về số quan hệ hiện rõ hơn nếu có 10 đầu phát và 10 đầu thu, khi đó là 100 so với 20. Phép đếm này chưa tính dung lượng dữ liệu đăng ký hay chi phí vận hành KDC.

## 5. Ba điều cần nói rõ với giảng viên

- **Đã mô phỏng được gì?** Thiết bị tự khôi phục bí mật, KDC hỗ trợ cấp khóa cho từng cặp, Bob tự kiểm một thẻ cho bản ghi. Dữ liệu đối chiếu với khóa gốc dành cho người học.
- **Tin ai?** KDC biết khóa xác thực. Mô hình giả định đăng ký và chuyển gói cấp khóa toàn vẹn. Mục mở rộng thêm thẻ từ Bob về Alice cho bản ghi, chưa xác thực riêng các gói cấp khóa. Mô hình mượn ý tưởng [PUF với KDC ở hình 6–7](https://www.mdpi.com/2076-3417/14/1/464) và [ghép cặp BAR/CROSS ở hình 1–2](https://arxiv.org/pdf/2510.17552). Hai bài báo có quy trình riêng.
- **Đo sợi quang có xác nhận Bob không?** Bài 6 chỉ so dấu vết sợi. Ở 35 km, cách cũ từ chối nhầm 49/100 lần đo lại sợi A và 51/100 sợi so với mẫu riêng. Cách xét nhiễu theo vị trí cho 0/100 trong cả hai phép thử. Khi so 100 sợi khác với A, cả hai cách đều chấp nhận nhầm 0/100. Đây là kết quả mô phỏng với mẫu chuẩn lý tưởng, chưa đủ khẳng định sai số ngoài thực tế bằng 0. [Cơ sở đo OTDR](https://www.mdpi.com/1424-8220/23/14/6390)

**Tự kiểm cuối buổi** · Che ba cột bên phải của bảng ở phần 2. Nếu bạn điền lại được và giải thích từng dòng mà không nhìn mã, bạn đã phân biệt được lỗi đo, lỗi khôi phục bí mật và lỗi xác thực bản ghi.
