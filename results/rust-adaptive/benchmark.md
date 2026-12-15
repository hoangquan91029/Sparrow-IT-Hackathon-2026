# Sparrow · Adaptive Anytime D và Rust Tail Packing E

**242 → 242 bộ**. E tăng trên 1 tệp, bằng trên 10 tệp và giảm trên 1 tệp.

![Số bộ theo tệp và thời gian](comparison.png)

| Chỉ số | D đã lưu | E chạy mới |
|---|---:|---:|
| Số bộ cuối | 242 | 242 |
| Sử dụng vải trung bình | 79.819% | 79.744% |
| Diện tích thừa tổng (m²) | 21.795 | 21.877 |
| Thời gian trung bình (s) | 112.11 | 112.27 |
| Thời gian lớn nhất (s) | 118.47 | 118.36 |
| CPU trung bình (CPU·s) | 285.31 | 281.38 |
| Đạt cùng số bộ (s) | 34.98 | 31.33 |
| Đạt số bộ cuối của từng bản (s) | 40.28 | 34.12 |
| Khe hở nhỏ nhất (mm) | 1.025003 | 1.025000 |
| Số bộ ở giây 30 | 237 | 237 |
| Số bộ ở giây 60 | 238 | 239 |
| Số bộ ở giây 90 | 240 | 241 |
| Số bộ ở giây 120 | 242 | 242 |

Để đo thời gian đạt cùng số bộ, mỗi tệp dùng mức thấp hơn trong hai kết quả cuối. Lấy thời điểm đầu tiên đạt hoặc vượt mức đó, rồi tính trung bình 12 tệp. Các mốc sau khi dừng giữ nguyên nghiệm cuối.

| Đầu vào | D | E | Δ | D (s) | E (s) | D dùng vải | E dùng vải | E lần đầu đạt mức cuối (s) | Phương pháp lúc đó |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| set_000870 | 32 | 33 | +1 | 103.59 | 99.85 | 81.88% | 84.43% | 54.75 | tail-core-repeat |
| set_000272 | 15 | 15 | +0 | 118.30 | 118.01 | 80.61% | 80.61% | 87.58 | tail-core-mixed |
| set_000831 | 20 | 20 | +0 | 118.33 | 117.23 | 78.56% | 78.56% | 15.19 | mixed |
| set_000853 | 33 | 33 | +0 | 104.52 | 118.14 | 79.44% | 79.44% | 39.80 | tail |
| set_000229 | 28 | 28 | +0 | 118.45 | 118.31 | 84.14% | 84.14% | 78.07 | tail-core-repeat |
| set_000263 | 23 | 23 | +0 | 99.62 | 113.18 | 83.35% | 83.35% | 92.22 | mixed |
| set_000253 | 23 | 22 | -1 | 118.12 | 95.85 | 79.71% | 76.24% | 12.00 | repeat |
| set_000359 | 17 | 17 | +0 | 112.73 | 97.99 | 75.73% | 75.73% | 4.07 | repeat |
| set_000794 | 14 | 14 | +0 | 113.52 | 118.36 | 82.05% | 82.05% | 12.20 | repeat |
| set_000242 | 10 | 10 | +0 | 118.47 | 118.16 | 79.91% | 79.91% | 5.10 | repeat |
| set_000618 | 18 | 18 | +0 | 101.48 | 118.33 | 79.12% | 79.12% | 5.24 | repeat |
| set_000222 | 9 | 9 | +0 | 118.14 | 113.82 | 73.34% | 73.34% | 3.26 | repeat |

## Tail Packing

- E đã lấp đủ các chi tiết hoãn lại trong 251 lượt xếp khối. Có 3 lần tăng số bộ dùng các khối này, tính cả lần đầu tìm được nghiệm. Trên 3/12 tệp, lần đầu đạt mức cuối có dùng khối này. Nghiệm cuối sau tối ưu chiều dài có dùng khối này ở 4/12 tệp.
- Xếp trực tiếp phần dư tạo 1 lần tăng số bộ trong 271 lượt của E. D có 0 lần tăng trong 271 lượt. E đã thử ghép khối rồi xếp lại chi tiết vượt mép 172 lần.
- `repeat` nhân khối, `mixed` ghép nhiều khối, tiền tố `tail-core-` đánh dấu khối có lấp chỗ trống. `tail` là xếp trực tiếp phần dư. Số lần tăng trong một lượt không đo được đóng góp riêng của từng thay đổi vào chênh lệch D và E.

## Điều kiện đo và kiểm tra

- Một lượt mỗi cấu hình trên cùng 12 tệp, seed gốc 2026, 4 nhóm chạy song song, mỗi nhóm 3 CPU logic cố định. Mốc mềm 90 s và giới hạn 120 s mỗi tệp. D dùng nghiệm và nhật ký đã lưu của Adaptive Anytime. Tệp đầu vào và nghiệm D đã đối chiếu SHA-256. Chưa đo độ dao động qua nhiều seed.
- Cả hai cột thời gian dùng đồng hồ nội bộ của bộ điều phối. D thiếu đồng hồ ngoài ở 2 tệp. Thời gian ngoài lớn nhất của E là 118.430 s. CPU·s cộng thời gian xử lý của bộ điều phối và các tiến trình con.
- Đã kiểm tra lại đủ 24 nghiệm bằng `geometry.validate` và `giac_du_bo.geometry.check`. Đây là kiểm tra cục bộ. Mỗi bộ phải đủ đúng số lượng, các mảnh giữ hình dạng, nằm trong tấm và cách nhau ít nhất 1 mm với dung sai 10⁻⁶ mm.
- GEOS kiểm tra khoảng cách liên tục sau bước dò lưới. Lưới có thể bỏ sót vị trí hẹp. Kết quả là nghiệm tìm được trong giới hạn thời gian.

## Ảnh hưởng của lịch tìm kiếm

Lần thử đầu đạt 241 bộ với 117.50 s/tệp. Lượt cuối đạt 242 bộ với 112.27 s/tệp. Lượt cuối giới hạn nhánh hoãn chi tiết nhỏ ở khối 2 bộ trên các đầu vào phức tạp và ưu tiên thử lại khối đủ thành phần. Mỗi lượt được đo độc lập từ đầu. Chênh lệch bao gồm cả dao động do thời điểm ngắt từng tiến trình.

- `set_000870` đạt 32 bộ ở D, 33 bộ ở lần thử và 33 bộ ở E cuối. E lần đầu đạt mức này ở giây 54.75 qua `tail-core-repeat`.
- `set_000263` đạt 23 bộ ở D, 22 bộ ở lần thử và 23 bộ ở E cuối. E lần đầu đạt mức này ở giây 92.22 qua `mixed`.
- `set_000253` đạt 23 bộ ở D, 22 bộ ở lần thử và 22 bộ ở E cuối. E lần đầu đạt mức này ở giây 12.00 qua `repeat`.
  - Lượt thử lại với đủ chi tiết theo khởi tạo gốc của D gồm k=1 với 6164 vòng, k=3 với 11515 vòng, k=2 với 7384 vòng.
  - Lượt thử lại với đủ chi tiết theo khởi tạo gốc của E gồm k=1 với 5705 vòng, k=3 với 6529 vòng.

## Đo riêng khoảng dịch giữa hai khối

Trên 510 cặp khối lấy từ D, đo 4 vòng luân phiên thứ tự trên một CPU. Trung bình 1.402 ms/cặp với Python và 0.441 ms/cặp với Rust, nhanh gấp 3.18 lần. Sai lệch tối đa 0 mm. Đã tính chi phí chuyển dữ liệu qua giao diện Python và Rust. Tỉ lệ này chỉ áp dụng cho bước tính khoảng dịch.
