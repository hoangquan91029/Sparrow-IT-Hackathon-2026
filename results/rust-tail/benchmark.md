# Sparrow · Adaptive Anytime D và Rust Tail Packing E

**242 → 241 bộ** (-1). E tăng trên 1 tệp, bằng trên 9 tệp và giảm trên 2 tệp.

![Số bộ theo tệp và thời gian](comparison.png)

| Chỉ số | D đã lưu | E chạy mới |
|---|---:|---:|
| Số bộ cuối | 242 | 241 |
| Sử dụng vải trung bình | 79.819% | 79.442% |
| Diện tích thừa tổng (m²) | 21.795 | 22.203 |
| Thời gian trung bình (s) | 112.11 | 117.50 |
| Thời gian lớn nhất (s) | 118.47 | 118.50 |
| CPU trung bình (CPU·s) | 285.31 | 281.23 |
| Đạt cùng số bộ (s) | 28.18 | 20.92 |
| Đạt số bộ cuối của từng bản (s) | 40.28 | 21.89 |
| Khe hở nhỏ nhất (mm) | 1.025003 | 1.025000 |
| Số bộ ở giây 30 | 237 | 236 |
| Số bộ ở giây 60 | 238 | 240 |
| Số bộ ở giây 90 | 240 | 241 |
| Số bộ ở giây 120 | 242 | 241 |

Để đo thời gian đạt cùng số bộ, mỗi tệp dùng mức thấp hơn trong hai kết quả cuối. Lấy thời điểm đầu tiên đạt hoặc vượt mức đó, rồi tính trung bình 12 tệp. Các mốc sau khi dừng giữ nguyên nghiệm cuối.

| Đầu vào | D | E | Δ | D (s) | E (s) | D dùng vải | E dùng vải | E lần đầu đạt mức cuối (s) | Phương pháp lúc đó |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| set_000870 | 32 | 33 | +1 | 103.59 | 116.98 | 81.88% | 84.43% | 49.11 | tail-core-repeat |
| set_000272 | 15 | 15 | +0 | 118.30 | 112.15 | 80.61% | 80.61% | 30.78 | repeat |
| set_000831 | 20 | 20 | +0 | 118.33 | 118.45 | 78.56% | 78.56% | 18.95 | mixed |
| set_000853 | 33 | 33 | +0 | 104.52 | 117.74 | 79.44% | 79.44% | 42.49 | tail-core-mixed |
| set_000229 | 28 | 28 | +0 | 118.45 | 118.48 | 84.14% | 84.14% | 69.34 | tail-core-repeat |
| set_000263 | 23 | 22 | -1 | 99.62 | 118.17 | 83.35% | 79.72% | 4.81 | repeat |
| set_000253 | 23 | 22 | -1 | 118.12 | 115.76 | 79.71% | 76.24% | 12.42 | repeat |
| set_000359 | 17 | 17 | +0 | 112.73 | 118.50 | 75.73% | 75.73% | 3.65 | repeat |
| set_000794 | 14 | 14 | +0 | 113.52 | 118.41 | 82.05% | 82.05% | 16.65 | repeat |
| set_000242 | 10 | 10 | +0 | 118.47 | 118.41 | 79.91% | 79.91% | 4.28 | repeat |
| set_000618 | 18 | 18 | +0 | 101.48 | 118.46 | 79.12% | 79.12% | 6.45 | repeat |
| set_000222 | 9 | 9 | +0 | 118.14 | 118.45 | 73.34% | 73.34% | 3.70 | repeat |

## Tail Packing

- E đã lấp đủ các chi tiết hoãn lại trong 457 lượt xếp khối. Có 4 lần tăng số bộ dùng các khối này, gồm cả lần đầu có nghiệm nếu có. Trên 3/12 tệp, lần đầu đạt mức cuối có dùng khối này. Nghiệm cuối sau tối ưu chiều dài có dùng khối này ở 6/12 tệp.
- Xếp trực tiếp phần dư tạo 0 lần tăng số bộ trong 284 lượt của E. D có 0 lần tăng trong 271 lượt. E đã thử ghép khối rồi xếp lại chi tiết vượt mép 172 lần.
- `repeat` nhân khối, `mixed` ghép nhiều khối, tiền tố `tail-core-` đánh dấu khối có lấp chỗ trống. `tail` là xếp trực tiếp phần dư. Số lần tăng trong một lượt không đo được đóng góp riêng của từng thay đổi vào chênh lệch D và E.

## Điều kiện đo và kiểm tra

- Một lượt mỗi cấu hình trên cùng 12 tệp, seed gốc 2026, 4 nhóm chạy song song, mỗi nhóm 3 CPU logic cố định. Mốc mềm 90 s và giới hạn 120 s mỗi tệp. D dùng nghiệm và nhật ký đã lưu của Adaptive Anytime. Tệp đầu vào và nghiệm D đã đối chiếu SHA-256. Chưa đo độ dao động qua nhiều seed.
- Cả hai cột thời gian dùng đồng hồ nội bộ của bộ điều phối. D thiếu đồng hồ ngoài ở 2 tệp. Thời gian ngoài lớn nhất của E là 118.570 s. CPU·s cộng thời gian xử lý của bộ điều phối và các tiến trình con.
- Đã kiểm tra lại đủ 24 nghiệm bằng `geometry.validate` và `giac_du_bo.geometry.check`. Đây là kiểm tra cục bộ. Mỗi bộ phải đủ đúng số lượng, các mảnh giữ hình dạng, nằm trong tấm và cách nhau ít nhất 1 mm với dung sai 10⁻⁶ mm.
- GEOS kiểm tra khoảng cách liên tục sau bước dò lưới. Lưới có thể bỏ sót vị trí hẹp. Kết quả là nghiệm tìm được trong giới hạn thời gian.
