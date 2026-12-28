# Tự kiểm tra một phiên A1–B1

Mở [bản chính](http://127.0.0.1:8503) sau khi [khởi động ứng dụng](../README.md). Giao diện chạy lại khi thay lựa chọn. Chọn **Đặt lại** để quay về L1, lượt 1, hai chiều, BER chip 0%, không thêm lỗi.

## 1. Theo dõi một phiên

Đọc bốn ô theo thứ tự. Ô đầu cho biết hai máy có khôi phục đúng khóa khởi tạo theo thông tin của chương trình hay không. Ô thứ hai cho biết bao nhiêu bit trong mẫu bị lệch. Ô thứ ba là quyết định của Bob. Ô cuối là quyết định của Alice.

1. **Phiên chuẩn**. Đọc bảng từ trái sang phải. Loại vị trí 2, 5, 7 do khác cơ sở. So mẫu 3 và 8. Giữ riêng 1, 4 và 6. Mở “Dữ liệu nào thực sự được kiểm?” để xem bản ghi có hai mẫu và định danh phiên.
2. **Lỗi tại 6**. QBER mẫu bằng 0/2. Alice giữ 110, Bob giữ 111. Bản ghi chứa cơ sở tại 6, còn giá trị bit ở đó vẫn kín. Hai thẻ đều khớp.
3. **Lấy mẫu có vị trí 6**. Lần này so 3 và 6. Giữ nguyên lỗi tại 6, lỗi chuyển vào mẫu nên QBER bằng 1/2. Tập bit giữ kín cũng thay đổi.
4. **Lỗi tại 3**. Hai bên đều có thể ghi cùng một sự kiện “Alice công bố 10, Bob công bố 00”. Vì thế hai thẻ khớp dù QBER mẫu là 50%.
5. **Bob nhầm phiên**. Tìm trường `session` trong bảng. Chỉ thẻ đi được tạo. So với **Mất phản hồi** khi Bob đã tạo thẻ thứ hai. Alice đều ở trạng thái chưa kiểm nhưng số mặt nạ đã dùng khác nhau.
6. **Alice nhầm phiên**. Alice nhận được phản hồi và kiểm với số phiên sai. Trạng thái chuyển sang không khớp. Số phiên của hai bản ghi chiều đi vẫn giống nhau.

**Tự giải thích.** Nếu chỉ nhìn cột Alice, có suy ra được Bob đã kiểm chưa? Nếu chỉ nhìn QBER mẫu, có biết khóa xác thực hai đầu trùng nhau không? Mở [bảng kết quả](../examples/sessions.csv) để kiểm chứng từng câu bằng hai hàng có cùng một quan sát và khác nguyên nhân.

## 2. Tự chọn thông số

Ở cuối danh sách **Tình huống**, chọn **Tự chọn thông số**.

- Giữ A1–B1 và lượt 1. Chọn PUF + KDC, hai chiều, Rep3 + Golay. Đặt BER A bằng 15%, BER B bằng 0%. Giữ lựa chọn nhận bình thường. Ở lượt này Bob từ chối. Đổi sang PSK để tách ảnh hưởng của chip. PSK được nạp sẵn ở cả hai đầu.
- Trở về PUF + KDC, đưa BER về 0. Chọn hết thử thách. Màn hình dừng trước BB84. Chưa đo thì không có QBER để so.
- Bỏ hết thử thách, bật tự sinh bit. Thử 1, 1.000 rồi 5.000 vị trí. Một vị trí không đủ để vừa so vừa giữ. Ở các lượt lớn, so tỷ lệ lỗi đặt với tỷ lệ lỗi mẫu. Đổi số lượt để có một phép thử khác.
- Đổi sang kiểm một chiều. Bob có thể chấp nhận bản ghi nhưng Alice không có thẻ về để kiểm. Phí mặt nạ của thẻ đầu là 64 bit.

Đặt cùng số lượt khi so ảnh hưởng của một biến. Số lượt dùng để tái lập dữ liệu ngẫu nhiên. Ứng dụng không đếm số lần bạn bấm nút.

## 3. Đối chiếu 20 tình huống

Trang này chạy lại bộ ca trong `core/cases.py`. Chọn một hàng bằng danh sách **Đọc giải thích** dưới bảng. Đáp án dự kiến bao gồm trạng thái, QBER, tình trạng chuỗi giữ lại, số bit mặt nạ, hai kết quả kiểm và đối chiếu khóa gốc. Ví dụ Bob nhầm phiên phải dẫn đến từ chối. Nếu đúng như vậy, ca kiểm thử đạt.

Tỷ lệ đạt trên bộ ca có chủ đích không phải tỷ lệ thành công khi vận hành mạng. Đổi một biến mỗi lần trên trang phiên nếu muốn khảo sát thêm.

## 4. Chip và cấp khóa

Ở ví dụ ba bit, chọn 100 rồi 000. Quan sát dòng khôi phục khi một lỗi đổi thành hai. Tiếp theo giữ đầu ra 384 bit, hạt giống 17. Ở BER mục tiêu 5%, lần đọc đầu của Rep3 + Golay lệch 272/6.279 ô. Tăng số lần đọc lên 100 để xem tỷ lệ khớp trên cùng chip. Chuyển sang đầu ra 768 bit để thấy chi phí số ô và số khối.

Với 2 đầu phát và 2 đầu thu, quan hệ theo cặp là 2 × 2 = 4, quan hệ với KDC là 2 + 2 = 4. Thử 10 và 10 sẽ thấy 100 và 20. Phép so sánh đếm quan hệ, chưa tính dung lượng thử thách.

## 5. Mạng bốn nút

Chọn **Xác thực hai chiều**. Đặt ba thử thách mỗi nút, lỗi ngoài mẫu tại L3. Bộ chuyển mạch dùng lịch sau.

| Đợt | Trạng thái | Liên kết | Lượt mỗi nút sau đợt |
|---|---|---|---|
| 1 | BAR | L1 A1–B1, L2 A2–B2 | 2 |
| 2 | CROSS | L3 A1–B2, L4 A2–B1 | 1 |
| 3 | BAR | L1 A1–B1, L2 A2–B2 | 0 |

Cả sáu phiên khớp hai thẻ nhưng chỉ năm phiên giữ lại các chuỗi giống nhau. Đổi dung lượng sang hai và chọn Bob nhầm số phiên ở L3. L3 sai thẻ sau khi đã cấp. Đợt 3 chưa cấp được khóa. L4 vẫn hoàn thành ở đợt 2.

Chuyển sang **Điều phối kho khóa SDN**. Đối chiếu một tuyến trong hai bước liên tiếp. Số dư cuối bước trước phải bằng số dư đầu bước sau. Thử tăng nhu cầu rồi đổi chính sách. Theo dõi thiếu hụt riêng từng tuyến vì kho không dùng chung.

## 6. Đo sợi quang và dự toán khóa

Ở 35 km, mở kết quả trên mẫu sợi đúng và sợi khác. Trong loạt chuẩn 303, cách dùng chung mức nhiễu từ chối nhầm 49 trên 100 lần đo lại A. Trong cả năm loạt của `reproduce.py` có 235 trên 500. Loạt 303 đã nằm trong số 500 đó. Không cộng lại.

Ở dự toán khóa, chọn 20 km, X 75% và một thẻ. Thử 400 xung, ngay trước mốc, rồi ngay tại mốc. Với cấu hình mặc định, hai điểm cuối cho 64 rồi 65 bit trước phí, ròng 0 rồi 1 bit. Với 400 xung, 0 bit có nguyên nhân khác vì thiếu mẫu. Đổi sang hai thẻ để xem điểm bù mới.

## Khi không khớp kết quả

Kiểm tra đúng cổng, đúng liên kết, lượt, BER mỗi đầu, số chiều và chế độ mẫu. Bản tám bài dùng BER 5% khi nhấn nút đặt lại chung. Nút về L1 bên trong kiểm tra hai chiều dùng 0%. Hai bản có lựa chọn hạt giống riêng ở một số ví dụ có nhiễu. So chỉ số, cấu hình và nguyên nhân thay vì đối chiếu chuỗi thẻ giữa hai thí nghiệm.
