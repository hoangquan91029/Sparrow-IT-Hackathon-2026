# Phân công nhóm 5 người · Sparrow IT Hackathon 2026

Đây là kế hoạch đề xuất cho vòng cải tiến và chuẩn bị demo. Điền tên thành viên vào bảng khi chốt vai trò. Mỗi người phụ trách một phần kỹ thuật, kiểm thử phần đó và trình bày kết quả của mình.

| Người | Họ tên | Phụ trách | Bàn giao chính |
|---|---|---|---|
| 1 | … | Trưởng nhóm · Điều phối Python | Bản tích hợp, chính sách dừng và nhật ký quyết định |
| 2 | … | Hình học và Sparrow Rust | Worker, thử nghiệm khởi tạo và số liệu tiến độ |
| 3 | … | Ghép block và xếp phần dư | Thuật toán ghép, phương án xếp và ca kiểm thử |
| 4 | … | Kiểm định và benchmark | Bảng so sánh, kiểm tra độc lập và ZIP output |
| 5 | … | Web tracing và trình bày | Bản demo ngoại tuyến, slide và kịch bản dự phòng |

## Mốc đối chiếu

Trên 12 tệp đã đo, B đạt 237 bộ trong 26,42 giây/tệp, D đạt 242 bộ trong 112,11 giây/tệp. D tăng trên 5 tệp, bằng trên 7 tệp. Chỉ 2 bộ được thêm sau giây 90. Mục tiêu thử nghiệm tiếp theo là giữ hoặc tăng số bộ đồng thời giảm thời gian chờ khi tìm kiếm không còn tiến triển.

## Công việc và tiêu chí hoàn thành

### 1 · Trưởng nhóm và điều phối Python

**Tệp chính** — `anytime.py`, `test_anytime.py`

- [ ] Thống nhất định dạng dữ liệu giữa bộ điều phối, worker và web. Phụ trách tích hợp các thay đổi.
- [ ] Thử điều kiện đổi seed, cấp thêm vòng GLS và dừng sớm theo khả năng tăng số bộ. Đặc biệt kiểm tra hai tệp tăng sau giây 90 là `set_000229` và `set_000272`.
- [ ] Kiểm thử worker treo, thoát lỗi và trả dữ liệu sai. Bàn giao nhật ký chứng minh chương trình giữ được kết quả hợp lệ và dừng trong ngân sách chung.

### 2 · Hình học và worker Rust

**Tệp chính** — `geometry.py` phần tính đặc trưng và tạo đầu vào, `sparrow/src/boundary.rs`, `sparrow/src/bin/anytime.rs`, `sparrow/src/optimizer/separator.rs`

- [ ] So sánh khởi tạo gốc và đặt sát biên trên cùng tệp, seed và ngân sách. Ghi chiều dài, mật độ và thời điểm có block khả thi đầu tiên.
- [ ] Kiểm tra đếm vòng GLS, chuyển từ khám phá sang nén và khởi tạo từ lời giải đã lưu.
- [ ] Bàn giao cho người 1 và 3 một cặp `status.json` và `feasible.json` có thể đọc lại, kèm bảng so sánh hai cách khởi tạo.

### 3 · Ghép block và xếp phần dư

**Tệp chính** — `adaptive_plans.py`. Dùng `tiling.py` làm đối chứng.

- [ ] Thử lặp thẳng, xoay 180°, ghép block khác kích thước và giảm số bản sao để xếp phần dư.
- [ ] Phân tích ít nhất một tệp D chưa vượt B, chẳng hạn `set_000222`. Ghi bước lặp giữa các block, chiều dài đã dùng, phần dư và số bộ hoàn chỉnh.
- [ ] Bàn giao phương án trước và sau, kèm kiểm thử khe hở tại chỗ nối. Nếu không tăng bộ, ghi rõ kết quả và nguyên nhân quan sát được.

### 4 · Kiểm định độc lập và benchmark

**Tệp chính** — `geometry.py` phần `validate`, `check_outputs.py`, `any_bench.py`, `anytime_report.py`, `deliver_anytime.py`

- [ ] Giữ nguyên ràng buộc hình học. Kiểm tra đủ mảnh từng bộ, biến đổi cứng, biên vải và khoảng cách tối thiểu 1 mm.
- [ ] Chạy lại các cấu hình bị thay đổi trên đúng 12 tệp, cùng seed và nhóm CPU, lưu riêng từng lượt. Báo cáo số bộ, tỉ lệ dùng vải, thời gian trung bình, P95, tối đa, CPU và lợi ích sau 30/60/90 giây.
- [ ] Đối chiếu từng tệp với bản đã lưu. Bàn giao CSV, báo cáo lỗi, ZIP kết quả và xác nhận mã băm. Phân biệt số đo trên mẫu 12 tệp với kết quả toàn bộ 1.000 tệp.

### 5 · Web tracing và trình bày

**Tệp chính** — `web-trace/anytime.*`, `tracing/anytime_data.py`, `tracing/check_anytime.py`, `anytime_dashboard.html.in`

- [ ] Dùng dữ liệu đã có để dựng demo ngay, sau đó cập nhật bằng output người 4 đã kiểm tra.
- [ ] Phát lại `set_000272` để chỉ ra thời điểm tăng từ 14 lên 15 bộ ở giây 93,31 trong lần đo hiện tại. Đối chiếu với `set_000222`, nơi B và D cùng đạt 9 bộ.
- [ ] Bàn giao web chạy ngoại tuyến, ảnh dự phòng và slide. Xác nhận số bộ trên web khớp JSON, kiểm tra tua thời gian và đổi cấu hình.

## Thứ tự phối hợp

1. **Khởi động** — Người 1 chốt định dạng dữ liệu. Người 4 lưu mốc đối chiếu. Người 2, 3 và 5 dùng bản ghi có sẵn để làm song song.
2. **Tích hợp** — Người 2 giao block cho người 3. Người 1 ghép worker với thuật toán xếp, chuyển kết quả sang người 4 kiểm tra. Người 5 đối chiếu nhật ký với sơ đồ.
3. **Chốt bản demo** — Người 4 xác nhận output và số liệu. Người 5 cập nhật web và slide. Người 1 kiểm tra gói cuối và giữ bản có thể quay lại.

## Thứ tự thuyết trình đề xuất

Người 1 giới thiệu mục tiêu và giới hạn 120 giây → người 2 giải thích cách tạo block → người 3 minh họa cách ghép đủ bộ → người 4 trình bày số liệu và chi phí thời gian → người 5 chạy demo và tổng kết.

[Bảng benchmark](results/anytime/benchmark.html) · [Dữ liệu từng tệp](results/anytime/pairs.csv) · [Web tracing](web-trace/anytime.html)
