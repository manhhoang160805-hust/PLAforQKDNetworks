# Mô hình, cách chấm và phạm vi kết luận

**Câu hỏi của đề tài** là khi hai nút QKD được nối với nhau, mỗi bên có bằng chứng gì về thiết bị, bản tin công khai và tuyến sợi? Đây là ba phép kiểm khác nhau. Bản thử nghiệm dùng hai đặc trưng vật lý là đáp ứng SRAM trên thiết bị và dấu tán xạ ngược trên sợi quang. QKD phục vụ phân phối khóa. Chương trình chưa mã hóa dữ liệu ứng dụng.

| Quan sát | Có thể phát biểu | Chưa thể kết luận |
|---|---|---|
| Khôi phục đúng bí mật của chip | Lượt đọc này đủ để tái tạo bí mật đã đăng ký | Máy ở đầu kia đã nhận đúng khóa |
| Bob chấp nhận thẻ | Theo giả định về khóa, bản ghi Bob kiểm phù hợp với thẻ | Alice đã nhận phản hồi hoặc cả hai đã có khóa QKD |
| Hai thẻ khớp | Cả hai đều hoàn thành phép kiểm bản ghi theo mô hình | Tất cả bit giữ lại trùng nhau |
| QBER mẫu bằng 0% | Không thấy bit lệch trong tập đã công khai so sánh | Tất cả vị trí ngoài mẫu đều đúng |
| Dấu sợi khớp | Phép đo nằm trong ngưỡng so với mẫu đã đăng ký | Xác minh danh tính Bob hoặc xác minh được nội dung bản tin |
| Khóa ròng dự kiến dương | Ước tính còn bit sau các khoản đã tính | Hệ thống thật đã cấp được từng ấy bit |

## 1. Từ chip đến khóa xác thực

Mỗi thiết bị có một dãy đặc trưng SRAM mô phỏng. Khi đọc lại, nhiễu có thể làm một số ô đảo giá trị. Dữ liệu hỗ trợ được tạo lúc đăng ký. Phía thiết bị dùng dữ liệu này, mã sửa lỗi và phép trích xuất Toeplitz để tái tạo bí mật. Cách tách phần sửa lỗi và trích xuất dựa trên [Dodis và cộng sự](https://www.cs.bu.edu/~reyzin/papers/fuzzy.pdf).

- **Golay [23,12,7]** sửa được đến 3 lỗi trong mỗi khối 23 bit. **Rep3 + Golay** biểu quyết theo nhóm ba trước khi giải mã 23 bit. Tăng số ô là chi phí của cách thứ hai.
- Cấu hình giả định nguồn có tối thiểu 0,90 bit min-entropy trên mỗi bit thô theo mô hình cộng dồn. Chi phí entropy dự trù của dữ liệu hỗ trợ là 11 hoặc 57 bit mỗi khối. Các số này khác kích thước tệp lưu dữ liệu hỗ trợ. Chưa có phép đo entropy phần cứng hoặc đánh giá tương quan giữa nhiều lần đăng ký.
- Ví dụ đầu ra 384 bit kèm 80 bit dự phòng cần 464 bit entropy còn lại. Với Rep3, dự trù mỗi khối còn `69 × 0,90 − 57 = 5,1` bit. Cần làm tròn lên thành 91 khối, tức 6.279 ô.
- Phép đo lặp thay nhiễu trên cùng một chip. Khoảng Wilson 95% mô tả độ bất định của tỷ lệ khớp khi đọc lại theo cấu hình đó. Mô hình lý thuyết giả định lỗi độc lập. Mười lần đọc một chip không đại diện cho mười chip khác nhau.

Trung tâm phân phối khóa (KDC) đăng ký từng nút và có một PUF mô phỏng tương ứng. Cơ sở dữ liệu lưu XOR hai bí mật cùng dữ liệu hỗ trợ. Khi kết nối A–B, KDC tạo một khóa xác thực rồi bọc riêng cho hai bên. Mỗi nút mở gói bằng bí mật vừa tái tạo. Thiết kế tham khảo [Nikolopoulos và Fischlin, hình 6–7](https://www.mdpi.com/2076-3417/14/1/464). Cách bọc hai gói và lịch cấp là quy ước của dự án.

**Giới hạn tin cậy.** KDC biết khóa xác thực. Mô hình giả định đăng ký tin cậy, KDC trung thực, đọc PUF phía KDC không nhiễu và gói cấp khóa được chuyển toàn vẹn. Chưa thực hiện xác thực gói KDC trên đường truyền thật. Mỗi thử thách chỉ được cấp một lần trong một lịch. Chạy lại tạo một lịch mới. Đổi sang PSK là đối chứng khi hai đầu đã có cùng bí mật.

## 2. BB84 và kiểm bản ghi

Ví dụ tám vị trí được chọn để tính tay. Chế độ ngẫu nhiên trong [session.py](../core/session.py) bắt đầu từ N vị trí đã phát hiện, chọn độc lập hai cơ sở X/Z đồng xác suất và loại các vị trí khác cơ sở. Khi có ít nhất hai vị trí trùng cơ sở, lấy mẫu ngẫu nhiên không hoàn lại bằng một phần năm số vị trí trùng, làm tròn xuống và lấy ít nhất một. Khi thiếu mẫu, giao diện để trống QBER.

`QBER mẫu = số bit lệch trong mẫu / số bit trong mẫu`

Bản ghi gồm hai định danh, số phiên, hai chuỗi cơ sở, vị trí mẫu và hai dãy giá trị mẫu đã công bố. Các bit giữ kín không đi vào bản ghi. Trong ví dụ hai chiều, Bob kiểm thẻ đi trước. Nếu khớp, Bob tạo thẻ phản hồi ràng buộc cả chiều gửi và thẻ đầu. Thẻ đã tạo dù bị mất vẫn tính phí. Trạng thái **chưa kiểm** khác **đã kiểm và từ chối**. Xem [cách đóng gói phản hồi](../core/lesson_two_way.py).

| Hạng mục | Một chiều | Hai chiều |
|---|---:|---:|
| Khóa cho phép băm theo cấu hình | 317 bit | 634 bit |
| Mặt nạ nếu tạo đủ thẻ | 64 bit | 128 bit |
| Tổng yêu cầu | 381 bit | 762 bit |
| KDC cấp theo cấu hình | 384 bit | 768 bit |

Cấu trúc thẻ tham khảo [Kiktenko và cộng sự](https://arxiv.org/abs/1903.10237). Mỗi chiều dùng một phần khóa riêng. Bản mô phỏng chưa thực hiện tái sử dụng khóa băm xuyên nhiều phiên. Chi phí mặt nạ là một phần của vật liệu đã cấp. Cộng cả hai khoản sẽ tính trùng. Dự toán ròng bên dưới chỉ trừ mặt nạ theo giả định phần khởi tạo do nguồn riêng chi trả.

Trong [20 ca đối chiếu](../core/cases.py), mỗi đáp án dự kiến gồm bảy kết quả. Có trạng thái cuối, QBER, độ trùng của bit giữ lại, số bit mặt nạ, quyết định từng bên và đối chiếu cấp khóa. Một ca **đạt** khi khớp cả bảy, kể cả khi dự kiến Bob từ chối. Chỉ chương trình chấm biết đồng thời hai chuỗi giữ lại và khóa gốc. Các thiết bị không được dùng thông tin đó để quyết định.

## 3. Mạng chuyển mạch

Xem [lịch mạng và sổ kho](../core/network_lab.py). Mô hình ghép hai bộ phát với hai bộ thu lấy cảm hứng từ [nghiên cứu mạng QKD chuyển mạch](https://arxiv.org/abs/2510.17552). Có hai thí nghiệm độc lập.

1. **Cấp khóa qua ba đợt BAR → CROSS → BAR**. Mỗi phiên đã cấp trừ một thử thách ở từng đầu, kể cả khi mất thẻ. Bảy cấu hình sự kiện chỉ thay đổi L3. Mỗi lượt chạy dùng một KDC xuyên suốt lịch. Với m máy phát và n máy thu, chuẩn bị theo cặp cần m × n quan hệ, đăng ký với KDC cần m + n quan hệ. Tại 2 × 2 cả hai cùng bằng 4. Số quan hệ không cho biết dung lượng kho thử thách.
2. **Điều phối SDN**. Mỗi bước, hai tuyến được chọn nhận lượng khóa ròng dự báo, cả bốn tuyến đều có nhu cầu. Mỗi tuyến thỏa `cuối = đầu + nạp − cấp` và `thiếu = nhu cầu − cấp`. Chính sách ưu tiên chọn nhóm chứa tuyến có số dư nhỏ nhất. Không gộp kho, chuyển nợ hay tính trễ chuyển mạch. Sổ kho chưa nhận kết quả từng phiên của thí nghiệm 1.

## 4. Dấu vết sợi và nhiễu Raman

Phép đo dùng đường tán xạ ngược tổng hợp sau khi loại xu hướng suy hao, tham khảo [Smirnov và cộng sự](https://www.mdpi.com/1424-8220/23/14/6390). Trong [thí nghiệm OTDR](../core/lesson_otdr.py), mẫu đăng ký lý tưởng. Chấp nhận khi tương quan Pearson ít nhất 0,70 và điểm sai lệch tối đa 2,5. Đây là ngưỡng minh họa. T₀ dùng mức nhiễu chung, Tw dùng phương sai theo vị trí do chính mô hình dự báo.

- Đo lại A và so với A để đếm từ chối nhầm trên cùng sợi.
- Đo 100 sợi đối chứng. So mỗi sợi với mẫu riêng để đếm từ chối nhầm. Dùng lại chính các phép đo ấy để so với A và đếm nhận nhầm.
- Ở 35 km, qua 5 loạt 100 lần đo lại A, T₀ từ chối nhầm 235 lần và Tw 0 lần. Đây là kết quả trên các mẫu tổng hợp với phương sai đã biết. Chưa thể suy ra xác suất lỗi trên sợi ngoài thực tế.

Thí nghiệm ghép kênh ước tính nhiễu Raman tự phát qua xác suất ghi nhận trên một đầu dò trong một cửa sổ thu, tham khảo [mô hình SpRS](https://arxiv.org/abs/2510.02807). So sánh tắt dò, cùng băng, tách băng và tách thời gian. Tách băng thay cả suy hao. Tách thời gian giả định tránh chồng lấn và giảm 2% thời gian hoạt động. Công suất ở bảng này không thay đổi biểu đồ nhận dạng sợi.

## 5. Dự toán khóa hữu hạn

[Phần dự toán](../core/qkd_decoy_finite_key.py) dùng số đếm kỳ vọng cho BB84 ba cường độ, cơ sở X sinh khóa và Z ước lượng lỗi pha, tham khảo [Lim và cộng sự](https://arxiv.org/abs/1311.7129). Số xung phát ở đây khác số vị trí đã phát hiện ở trang phiên. Mô hình tính cận cho các sự kiện chân không và đơn photon, lỗi pha, chi phí sửa lỗi và hiệu chỉnh hữu hạn. Sau đó tính `ròng = max(0, trước phí − 64 × số thẻ)`.

Ở 20 km, xác suất chọn X là 75%, các thông số còn lại mặc định, mốc còn 1 bit ròng là 17.136.000 xung cho một thẻ và 17.149.538 xung cho hai thẻ. Tìm mốc bằng chia đôi với giả định sau khi dương thì tiếp tục dương, rồi kiểm tra ngay trước mốc. Đây là ngưỡng của cấu hình chọn. Kết quả bằng 0 có thể do thiếu mẫu, cận hữu hạn không dương hoặc chưa bù phí.

## Đối chiếu số liệu

Chạy [reproduce.py](../reproduce.py) theo [README](../README.md). Các tệp trong `examples/` là kết quả mẫu. Với cùng cấu hình, ưu tiên đối chiếu quyết định và số đếm, cho phép chênh lệch làm tròn ở chữ số cuối của số thực.

| CSV | Số dòng dữ liệu | Đơn vị của mỗi dòng |
|---|---:|---|
| [sessions](../examples/sessions.csv) | 20 | Một tình huống và lý do |
| [chip](../examples/chip.csv) | 16 | Một tổ hợp mã, độ dài đầu ra và BER, đọc 10 lần |
| [network](../examples/network.csv) | 84 | Một phiên trong 7 cấu hình × 2 dung lượng × 6 phiên |
| [inventory](../examples/inventory.csv) | 64 | Một tuyến trong 2 chính sách × 8 bước × 4 tuyến |
| [optical](../examples/optical.csv) | 15 | Một chiều dài và một hạt giống |
| [budget](../examples/budget.csv) | 36 | Một cấu hình số xung, xác suất X và số thẻ |
