# Sparrow · Benchmark Adaptive Anytime

**12 tệp, 48 output đã kiểm tra.** D đạt 242 bộ, chênh +5 so với B. D tăng trên 5 tệp, bằng trên 7 và giảm trên 0. Thời gian trung bình của D gấp 4,24 lần B.

## Kết quả chính

| Cấu hình | Bộ | Dùng vải | Thừa (m²) | TB (s) | P95 (s) | Max (s) | Hợp lệ đầu (s) | Đạt số bộ cuối (s) |
|---|---|---|---|---|---|---|---|---|
| A · Tuần tự | 235 | 77,63% | 24,162 | 58,10 | 59,33 | 59,49 | 12,96 | 26,67 |
| B · Hình học + song song | 237 | 78,33% | 23,404 | 26,42 | 27,31 | 27,57 | 13,00 | 15,84 |
| C · Anytime 90 s | 240 | 79,12% | 22,549 | 88,40 | 88,47 | 88,48 | 0,52 | 24,17 |
| D · Anytime 90 / 120 s | 242 | 79,82% | 21,795 | 112,11 | 118,46 | 118,47 | 0,52 | 40,28 |

![Biểu đồ so sánh](comparison.png)

## Khi nào có thêm bộ?

| Bản | 30 s | 60 s | 90 s | Cuối | Thêm sau 30 s | Thêm sau 60 s | Thêm sau 90 s |
|---|---|---|---|---|---|---|---|
| A | 224 | 235 | 235 | 235 | 11 | 0 | 0 |
| B | 237 | 237 | 237 | 237 | 0 | 0 | 0 |
| C | 237 | 238 | 240 | 240 | 3 | 2 | 0 |
| D | 237 | 238 | 240 | 242 | 5 | 4 | 2 |

Mỗi cột “thêm sau” lấy số bộ cuối trừ số đã lưu ở mốc tương ứng trên từng tệp rồi cộng lại. Các khoảng này chồng lấn nhau. Không cộng ba cột. Kết quả được giữ nguyên sau khi dừng.

D có thêm 2 bộ trong phần thời gian sau 90 giây. Các tệp tăng ở giai đoạn này gồm set_000272 (+1 bộ, 93,31 s), set_000229 (+1 bộ, 91,51 s). Chênh lệch D và C còn chịu ảnh hưởng của quỹ đạo tìm kiếm khác nhau.

## Từng tệp

| Tệp | A | B | C | D | D − B | D (s) |
|---|---|---|---|---|---|---|
| set_000870 | 31 | 32 | 32 | 32 | +0 | 103,59 |
| set_000272 | 14 | 14 | 14 | 15 | +1 | 118,30 |
| set_000831 | 20 | 20 | 20 | 20 | +0 | 118,33 |
| set_000853 | 32 | 32 | 33 | 33 | +1 | 104,52 |
| set_000229 | 27 | 27 | 27 | 28 | +1 | 118,45 |
| set_000263 | 22 | 22 | 23 | 23 | +1 | 99,62 |
| set_000253 | 22 | 22 | 23 | 23 | +1 | 118,12 |
| set_000359 | 17 | 17 | 17 | 17 | +0 | 112,73 |
| set_000794 | 13 | 14 | 14 | 14 | +0 | 113,52 |
| set_000242 | 10 | 10 | 10 | 10 | +0 | 118,47 |
| set_000618 | 18 | 18 | 18 | 18 | +0 | 101,48 |
| set_000222 | 9 | 9 | 9 | 9 | +0 | 118,14 |

| So sánh | Chênh bộ | Tăng | Bằng | Giảm |
|---|---|---|---|---|
| B−A | 2 | 2 | 10 | 0 |
| C−A | 5 | 5 | 7 | 0 |
| D−A | 7 | 7 | 5 | 0 |
| C−B | 3 | 3 | 9 | 0 |
| D−B | 5 | 5 | 7 | 0 |
| D−C | 2 | 2 | 10 | 0 |

## Tài nguyên và tính hợp lệ

| Bản | Tổng wall (s) | CPU TB (s) | Tổng CPU (s) | Gap min (mm) | Worker lỗi | Worker quá giờ | Quá hạn chung | Sai hình học |
|---|---|---|---|---|---|---|---|---|
| A | 697,16 | 73,06 | 876,67 | 1,025741 | 0 | 0 | 0 | 0 |
| B | 317,00 | 60,04 | 720,48 | 1,026266 | 0 | 1 | 0 | 0 |
| C | 1060,74 | 244,31 | 2931,73 | 1,025124 | 0 | 0 | 0 | 0 |
| D | 1345,27 | 285,31 | 3423,67 | 1,025003 | 0 | 0 | 0 | 0 |

Hai bộ kiểm tra cục bộ kiểm lại số mảnh, phép biến đổi cứng, biên vải và khe hở tối thiểu 1 mm. Chưa chấm bằng hệ thống chính thức của ban tổ chức. Xem [mã băm và kết quả kiểm tra](checks.json).

Các lượt có worker gặp lỗi hoặc quá giờ gồm B / set_000853.json. Kết quả cuối của các lượt này vẫn qua kiểm tra.

## Cách đo và giới hạn

- A dùng bản tuần tự dựng lại. B dùng bản hình học song song (cờ D của chương trình cũ). A và B giữ ngân sách block 12/18/25 giây. C có hạn cứng 90 giây. D có mốc mềm 90 và hạn cứng 120 giây cho cả pipeline.
- Cùng seed 2026, cùng 12 tệp phân tầng theo độ phức tạp hình học, 4 nhóm CPU gồm 3 CPU logic mỗi nhóm. Mỗi cặp tệp và cấu hình chạy một lần. Thời gian thực và lịch CPU có thể làm thay đổi kết quả giữa các lần chạy.
- Wall là thời gian đồng hồ đơn điệu từ khi bắt đầu chương trình giải đến lúc có kết quả, gồm khởi tạo và ghi checkpoint. Tổng wall là tổng từng lượt, các lượt có chạy song song. CPU gồm thời gian CPU của tiến trình giải và worker. Đại lượng này không bao gồm bộ kiểm tra chạy lại sau benchmark.
- Những lượt có recovered = 1 đã ghi đầy đủ sự kiện kết thúc và metrics. Nhật ký ngoài thiếu thời gian và mã thoát của các lượt đó. Trường external_wall_s của các lượt đó được để trống. Bảng sử dụng wall_s nội bộ thống nhất cho cả bốn cấu hình.
- P95 nội suy tuyến tính. Thời gian hợp lệ đầu tiên tính từ lúc bắt đầu đến khi lưu nghiệm có ít nhất một bộ. Thời gian đạt số bộ cuối là lần đầu lưu được số bộ cao nhất, không tính các lần chỉ giảm chiều dài.
- Tỉ lệ sử dụng vải là trung bình trên các tấm cùng kích thước. Với cùng đầu vào và số bộ, giảm chiều dài chỉ giúp phần dư liền mạch hơn. Mẫu 12 tệp chưa đủ để kết luận về mốc 17.943 bộ trên 1.000 tệp.

[Dữ liệu từng lượt](metrics.csv) · [So sánh theo tệp](pairs.csv) · [Lịch sử tăng bộ](milestones.csv) · [Tổng hợp JSON](summary.json)
