# Sparrow · Báo cáo đo trên dữ liệu IT Hackathon 2026

[Benchmark Adaptive Anytime mới](anytime/benchmark.md) · [Xem output A/B/C/D](anytime/benchmark.html)

**Ngày 15/12/2026** · [Mở biểu đồ tương tác và xem sơ đồ cắt](compare.html)

Trên 12 file chạy với ngân sách 12/18/25 giây, D xếp thêm 2 bộ và giảm 54,72% thời gian trung bình. Lượt chạy trên toàn bộ 1.000 file dùng thời gian tìm kiếm ngắn hơn 500 lần. Hai phép đo trả lời những câu hỏi khác nhau. Chưa có phép đo 1.000 file với ngân sách chuẩn.

A là bản tuần tự dựng lại từ mô tả. B thêm khởi tạo theo hình học. C chỉ chạy song song. D kết hợp cả hai. Cả bốn dùng cùng engine Rust và cách kiểm tra. Đường đỏ biểu diễn A, đường xanh dương biểu diễn D.

## 1. So sánh chính trên 12 file

| Cấu hình | Bộ | Vải dùng | Vải thừa (m²) | Giây/file | Giây CPU/file | RAM đỉnh (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| A | 235 | 77,63% | 24,162 | 58,107 | 71,324 | 72,4 |
| D | 237 | 78,33% | 23,404 | 26,311 | 59,547 | 90,8 |

D tăng số bộ trên **2 file**, bằng trên 10 và giảm trên 0. Thời gian trung bình thay đổi -54,72%. Tổng vải thừa của D trừ A bằng -0,758 m². Chênh lệch âm nghĩa là tiết kiệm vải.

D đạt ít nhất số bộ cuối của A trên 12/12 file. Chỉ xét các file cả hai đạt mốc này, thời gian trung bình tới lần đầu lưu kết quả đạt mốc là 26,702 giây cho A và 15,356 giây cho D. Đây là thời gian ghi nhận trong bộ giải, không gồm khởi động ngoài tiến trình. Các file D hụt mốc vẫn được tính trong bảng tổng hợp.

Khe nhỏ nhất trên các nghiệm A/D là 1,02500 mm. Có 0 lỗi worker, 0 lần worker bị dừng do hạn giờ và 0 block không dùng được nghiệm cuối. Thời gian toàn trình lớn nhất là 59,974 giây.

![Từng file, ngân sách chuẩn](standard/comparison.png)

- Với **set_000794**, pitch của block một bộ giảm từ 448,42 xuống 425,35 mm. Cùng một chiều dài 6 m, số bộ tăng từ 13 lên 14. Phần vải dùng tăng từ 76,19% lên 82,05%.
- Với **set_000870**, cả hai lặp 10 block ba bộ. A ghép thêm một bộ ở đuôi. D ghép thêm hai bộ và đạt 32 thay vì 31 bộ.
- Thời gian trung bình từ khi điều phối tới khi nhận và kiểm tra xong các block giảm từ 57,91 xuống 26,11 giây. Mốc này có thể bao gồm xử lý nghiệm tạm. Đây là so sánh một lượt chạy ở mỗi cấu hình, chưa ước lượng biến động giữa các seed.

[Chi tiết theo file](standard/pairs.csv) · [Tất cả chỉ số](standard/metrics.csv) · [SVG](standard/comparison.svg)

## 2. Tách riêng hai thay đổi

Cùng 12 file. Ngân sách 0,60 / 0,90 / 1,25 giây, bằng 5% ngân sách chuẩn.

| Cấu hình | Bộ | Vải dùng | Vải thừa (m²) | Giây/file | Giây CPU/file | RAM đỉnh (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| A | 220 | 72,81% | 29,366 | 4,394 | 5,142 | 63,7 |
| B | 223 | 73,77% | 28,325 | 4,411 | 5,160 | 68,0 |
| C | 220 | 72,81% | 29,366 | 2,144 | 4,168 | 73,7 |
| D | 220 | 72,60% | 29,587 | 2,177 | 4,306 | 73,8 |

D tăng số bộ trên **2 file**, bằng trên 8 và giảm trên 2. Thời gian trung bình thay đổi -50,44%. Tổng vải thừa của D trừ A bằng 0,221 m². Chênh lệch âm nghĩa là tiết kiệm vải.

D đạt ít nhất số bộ cuối của A trên 10/12 file. Chỉ xét các file cả hai đạt mốc này, thời gian trung bình tới lần đầu lưu kết quả đạt mốc là 2,735 giây cho A và 1,527 giây cho D. Đây là thời gian ghi nhận trong bộ giải, không gồm khởi động ngoài tiến trình. Các file D hụt mốc vẫn được tính trong bảng tổng hợp.

Khe nhỏ nhất trên các nghiệm A/D là 1,02670 mm. Có 0 lỗi worker, 0 lần worker bị dừng do hạn giờ và 0 block không dùng được nghiệm cuối. Thời gian toàn trình lớn nhất là 5,426 giây.

Khi giữ lịch tuần tự, B tăng 3 bộ so với A. C giữ tổng số bộ và giảm thời gian. D có số bộ bằng A nhưng tổng WA cao hơn do bộ tăng và bộ giảm có diện tích khác nhau. Khởi tạo theo hình học không bảo đảm luôn tốt hơn. Chạy song song sử dụng thêm tài nguyên đồng thời, mức giảm thời gian chờ chưa thể quy hết cho thay đổi thuật toán.

[Bảng 48 kết quả](ablation/metrics.csv) · [So sánh A/D](ablation/comparison.png)

## 3. Kiểm tra độ phủ trên 1.000 file

Thử nhanh 24 / 36 / 50 mili giây cho các pha tìm kiếm của 3 block. Dùng lại trình thông dịch Python trong từng nhóm CPU, khởi động tiến trình Rust riêng cho từng block. Thời gian toàn trình còn bao gồm đọc ghi, khởi tạo LBF, kiểm tra và ghép. Nhiều trường hợp chi phí khởi tạo chiếm phần lớn thời gian. Có 1.000 file mà cả hai cấu hình xếp được ít nhất một bộ.

| Cấu hình | Bộ | Vải dùng | Vải thừa (m²) | Giây/file | Giây CPU/file | RAM đỉnh (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| A | 15.348 | 66,36% | 3.027,493 | 0,821 | 0,979 | 65,7 |
| D | 15.451 | 66,92% | 2.977,373 | 0,430 | 0,884 | 75,6 |

D tăng số bộ trên **250 file**, bằng trên 571 và giảm trên 179. Thời gian trung bình thay đổi -47,59%. Tổng vải thừa của D trừ A bằng -50,120 m². Chênh lệch âm nghĩa là tiết kiệm vải.

D đạt ít nhất số bộ cuối của A trên 821/1000 file. Chỉ xét các file cả hai đạt mốc này, thời gian trung bình tới lần đầu lưu kết quả đạt mốc là 0,601 giây cho A và 0,376 giây cho D. Đây là thời gian ghi nhận trong bộ giải, không gồm khởi động ngoài tiến trình. Các file D hụt mốc vẫn được tính trong bảng tổng hợp.

Khe nhỏ nhất trên các nghiệm A/D là 1,02500 mm. Có 0 lỗi worker, 0 lần worker bị dừng do hạn giờ và 0 block không dùng được nghiệm cuối. Thời gian toàn trình lớn nhất là 1,758 giây.

![Mỗi điểm là trung bình 25 file liên tiếp](train1000/mean-25.png)

[Biểu đồ 1.000 điểm](train1000/comparison.png) · [1.000 cặp số liệu](train1000/pairs.csv) · [2.000 dòng chi tiết](train1000/metrics.csv)

## 4. Kiểm tra ghép xen kẽ

Trong lượt rút ngắn, bộ kiểm tra loại một ứng viên trung gian của A ở set_000231 vì khe bằng 0. Nghiệm xuất cuối của file này đạt 17 bộ hợp lệ. Với đa giác lõm, tăng khoảng dịch để tránh va chạm ở chiều ghép thứ hai có thể gây va chạm ở chiều thứ nhất. Bản giao đã thêm kiểm tra đồng thời cả hai chiều ở cùng khoảng dịch. [Kết quả ghép lại từ các block đã lưu](replay.json) xác nhận cả 2.072 lượt đều giữ nguyên số bộ. Thời gian trên biểu đồ đo trước khi thêm bước kiểm tra này.

## 5. Phương pháp và giới hạn

- Máy Linux Intel Core i5-12450HX, 8 nhân vật lý, 12 CPU logic. Bốn nhóm CPU logic chạy các file khác nhau đồng thời. Mỗi cặp A/D dùng cùng nhóm ba CPU, đổi thứ tự theo từng lượt. File manifest liệt kê đầy đủ CPU và mẫu. Luồng phần cứng có thể dùng chung nhân, thời gian phụ thuộc tải máy.
- Xếp 1.000 file theo tổng số đỉnh sau khi nhân số lượng, chia 12 khoảng bằng nhau theo thứ hạng, rút một file mỗi khoảng với seed 2026. Seed block là 2027/2028/2029. Mẫu dùng để nghiên cứu, không đại diện cho điểm chính thức hay bộ test ẩn.
- Thời gian toàn trình đo bằng đồng hồ đơn điệu. CPU là thời gian xử lý chương trình và các tiến trình con trong hàm giải. RAM là đỉnh RSS cộng dồn lấy mẫu khoảng 15 ms khi các block chạy, có thể đếm lặp trang nhớ chia sẻ. Mốc 120 giây là giới hạn trên mỗi input. Các thí nghiệm dừng khi hoàn tất ba block và ghép đuôi, chưa dùng hết 120 giây để thử nhiều seed.
- Lượt toàn tập đã tiếp tục sau lần ngắt ở lượt thứ 370. Chỉ số chỉ tính từng lần chạy hoàn tất. Không thay đổi tham số hoặc chọn kết quả cao nhất giữa các lần chạy lại.
- Điểm theo đề là tổng WA. Số bộ và tỷ lệ dùng vải giúp giải thích điểm. Bản cũ dựng lại không có mã nguồn lịch sử để đối chiếu. Không sử dụng số liệu 17.943 bộ hay 77,8% làm dữ liệu thực nghiệm.
- Toàn bộ 2.072 tệp kết quả được đọc lại và chấm bằng bộ kiểm tra hình học cục bộ. Đã đối chiếu thêm 72 JSON của lượt chuẩn và lượt tách cải tiến bằng bộ kiểm tra Giác Đủ Bộ viết riêng. Tất cả khớp số bộ và WA trong sai số 0,01 mm². Sai số đỉnh lớn nhất là 1.87e-12 mm. **Chưa kiểm tra bằng checker chính thức của BTC.**
