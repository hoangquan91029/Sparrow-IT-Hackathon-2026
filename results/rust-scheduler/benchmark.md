# Sparrow · Điều phối thời gian bằng Rust

**242 → 244 bộ**. F tăng ở 2 tệp, bằng ở 10 tệp và giảm ở 0 tệp.

[Phát lại lịch tìm kiếm](benchmark.html) · [CSV](comparison.csv) · [12 nghiệm F](Output-F.zip)

![Kết quả theo tệp và thời gian](comparison.png)

| Chỉ số | E · Python | F · Rust |
|---|---:|---:|
| Tổng số bộ | 242 | 244 |
| Dùng vải trung bình | 79.744% | 80.233% |
| Vải thừa tổng (m²) | 21.877 | 21.348 |
| Thời gian ngoài trung bình (s) | 112.34 | 112.50 |
| Thời gian ngoài tối đa (s) | 118.43 | 118.51 |
| Thời gian nội bộ trung bình (s) | 112.27 | 112.49 |
| CPU trung bình (CPU·s) | 281.38 | 278.90 |
| Thời gian đạt cùng số bộ (s) | 34.12 | 32.79 |
| Lần đầu đạt mức cuối của mỗi bản (s) | 34.12 | 38.24 |
| Khe hở nhỏ nhất (mm) | 1.025000 | 1.025000 |
| Lượt tìm kiếm | 78 | 86 |
| Lượt thử lại với khởi tạo gốc hoặc từ nghiệm cũ | 16 | 27 |
| Lượt chuyển sang nén | 78 | 86 |
| Lượt thử xếp phần dư | 271 | 303 |
| Tổng số bộ ở giây 30 | 237 | 237 |
| Tổng số bộ ở giây 60 | 239 | 240 |
| Tổng số bộ ở giây 90 | 241 | 243 |
| Tổng số bộ ở giây 120 | 242 | 244 |

Thời gian đạt cùng số bộ dùng mức thấp hơn trong hai kết quả cuối trên từng tệp. Lấy thời điểm đầu tiên đạt hoặc vượt mức đó rồi tính trung bình 12 tệp. Khi một lượt kết thúc sớm, các mốc sau giữ nguyên số bộ cuối.

## Theo đầu vào

| Tệp | E | F | Δ | E (s) | F (s) | E dùng vải | F dùng vải | F đạt mức cuối (s) | Cách đạt |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| set_000870 | 33 | 33 | +0 | 99.93 | 105.76 | 84.43% | 84.43% | 49.43 | tail-core-repeat |
| set_000272 | 15 | 15 | +0 | 118.09 | 118.50 | 80.61% | 80.61% | 77.74 | tail-core-mixed |
| set_000831 | 20 | 20 | +0 | 117.28 | 115.17 | 78.56% | 78.56% | 16.90 | mixed |
| set_000853 | 33 | 34 | +1 | 118.25 | 118.48 | 79.44% | 81.84% | 76.12 | tail-core-repeat |
| set_000229 | 28 | 28 | +0 | 118.38 | 118.49 | 84.14% | 84.14% | 70.60 | tail-core-repeat |
| set_000263 | 23 | 23 | +0 | 113.25 | 101.99 | 83.35% | 83.35% | 93.25 | repeat |
| set_000253 | 22 | 23 | +1 | 95.93 | 97.80 | 76.24% | 79.71% | 40.60 | mixed |
| set_000359 | 17 | 17 | +0 | 98.04 | 112.53 | 75.73% | 75.73% | 4.46 | repeat |
| set_000794 | 14 | 14 | +0 | 118.41 | 118.51 | 82.05% | 82.05% | 16.01 | repeat |
| set_000242 | 10 | 10 | +0 | 118.23 | 118.48 | 79.91% | 79.91% | 4.32 | repeat |
| set_000618 | 18 | 18 | +0 | 118.43 | 105.95 | 79.12% | 79.12% | 5.84 | repeat |
| set_000222 | 9 | 9 | +0 | 113.88 | 118.37 | 73.34% | 73.34% | 3.60 | repeat |

## Những lần thay đổi số bộ so với E

- `set_000853` từ 33 lên 34 bộ. F đạt mức cuối ở giây 76.12 bằng cách nhân khối đã lấp chi tiết nhỏ.
- `set_000253` từ 22 lên 23 bộ. F đạt mức cuối ở giây 40.60 bằng cách ghép nhiều loại khối.

## Cách điều phối và giới hạn phép đo

- E là Adaptive Anytime với Tail Packing và hình học Rust, bộ điều phối Python. F chuyển vòng lặp điều phối, cấp vòng lặp, theo dõi tiến độ, lựa chọn tiến trình, chia CPU, chuyển sang nén và giám sát hạn cứng sang Rust. Python giữ kho hình học, ghép khối, xác minh nghiệm và ghi kết quả.
- Lịch mới ưu tiên thử lại khối nhỏ khi đầu vào phức tạp. Mỗi tiến trình được đánh giá theo khoảng cách đến số bộ kế tiếp, tốc độ cải thiện, chi phí mỗi vòng và khả năng chia hết số bộ mục tiêu. Các lượt đang tiến gần mục tiêu có thêm thời gian nén. Sau 90 giây không khởi chạy thêm worker.
- E dùng kết quả đã lưu. F chạy mới một lần trên 12 tệp tương ứng, seed gốc 2026, bốn nhóm chạy song song với ba CPU logic cố định mỗi tệp. Mỗi tệp tối đa 120 giây. Thời gian ngoài đo từ lúc gọi chương trình đến lúc thoát. Các mốc tăng số bộ dùng thời gian nội bộ. CPU·s cộng thời gian CPU của bộ điều phối, tiến trình hình học và worker.
- Đã đối chiếu SHA-256 của dữ liệu, nhật ký và nghiệm E. Hai bản dùng đúng cùng tệp thực thi Sparrow và cùng thư viện hình học.
- Đã kiểm tra 24 nghiệm cuối bằng `geometry.validate` và `giac_du_bo.geometry.check`. Đây là kiểm tra cục bộ. Các mốc được phát lại từ nghiệm hợp lệ đã lưu, không nội suy các thao tác di chuyển bên trong worker.
- Cả chính sách và ngôn ngữ điều phối cùng thay đổi. Một lượt mỗi cấu hình chưa đủ tách tác động từng yếu tố hoặc kết luận trên các seed và đầu vào khác.
