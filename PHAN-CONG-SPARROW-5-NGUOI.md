# Sparrow F · Phân công 5 người thi IT Hackathon 2026

[Kho mã nguồn](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026) · [Sparrow trên main](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/tree/main/sparrow/src) · [Mốc Rust F](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/commit/8b1da6518f9b286300e8c53c6ea05bb3a9cece93) · [Bản phát hành F](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/releases/tag/rust-scheduler-f)

Cả 5 nhánh đều tách từ `main` tại `8b1da65`, cùng commit với tag `rust-scheduler-f`. Đây là Sparrow đã điều chỉnh cho bài Giác đủ bộ. Rust chạy tìm kiếm, điều phối thời gian và xếp phần dư. Python chuẩn bị dữ liệu, quản lý kho hình học, ghép phương án và kiểm tra kết quả. Mục tiêu chung là xếp nhiều bộ hoàn chỉnh hợp lệ nhất trên tấm 6.000 × 1.500 mm trong 120 giây.

## Phân công và phạm vi sửa mã

| Thành viên | Nhánh trên GitHub | Phụ trách | Bàn giao |
|---|---|---|---|
| 1 · Trưởng nhóm | [`codex/01-rust-scheduler`](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/tree/codex/01-rust-scheduler) | Điều phối Rust và tích hợp | Lịch chạy, giới hạn thời gian, bản chạy thử chung |
| 2 | [`codex/02-sparrow-gls`](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/tree/codex/02-sparrow-gls) | Thuật toán Sparrow | Khởi tạo, tìm kiếm cục bộ có hướng dẫn (GLS), nén khối |
| 3 | [`codex/03-tail-packing`](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/tree/codex/03-tail-packing) | Ghép khối và Tail Packing | Phương án ghép, lấp khe, thử thêm một bộ |
| 4 | [`codex/04-validation-benchmark`](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/tree/codex/04-validation-benchmark) | Kiểm định và benchmark | Kiểm tra từng nghiệm, bảng so sánh và ZIP |
| 5 | [`codex/05-web-demo`](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/tree/codex/05-web-demo) | Web, truy vết và thuyết trình | Demo, biểu đồ WA, tài liệu trình bày |

### 1 · Điều phối và tích hợp

- Sửa `scheduler/src/{main,policy,run}.rs`, `run-sparrow.sh`, `test_scheduler.py`. Thống nhất cấu trúc nhật ký với người 2, 3 và 5 trước khi sửa.
- So sánh chi phí cấp thêm vòng tìm kiếm với khả năng đạt bộ kế tiếp. Giữ mốc mềm 90 giây, trần 120 giây và khoảng dự phòng ghi kết quả. Kiểm tra trường hợp còn cải thiện sau giây 90 trên mẫu 263.
- Bàn giao lệnh chạy từ bản sao sạch và kiểm thử khi tiến trình tìm kiếm lỗi, treo hoặc hết giờ. Nghiệm hợp lệ tốt nhất đã lưu phải còn đọc được.

### 2 · Tìm và nén khối Sparrow

- Sửa `sparrow/src/bin/anytime.rs`, `sparrow/src/boundary.rs`, `sparrow/src/optimizer/`, `sparrow/src/sample/` và `sparrow/src/eval/`.
- Đối chiếu khởi tạo sát biên với khởi tạo gốc trên cùng seed và số vòng GLS. Ghi chiều dài, mật độ, lần đầu có nghiệm và thay đổi sau nén. Ưu tiên mẫu 229 và 263.
- Giao `status.json` cho người 1 và `feasible.json` cho người 3. Đưa ví dụ vào thư mục kiểm thử riêng. Xác minh nghiệm không vi phạm biên hoặc khoảng cách cắt.

### 3 · Ghép khối và lấp khe

- Sửa `native/lib.rs`, `native/tail.rs`, `native_geometry.py`, `schedule_geometry.py`, `adaptive_plans.py`, `tiling.py` và `test_native.py`.
- So sánh lặp khối, đảo 180°, ghép nhiều loại khối và lấp mảnh nhỏ còn thiếu. Thử thêm một bộ trên mẫu 253 và 853. Dùng cùng các khối đầu vào để tách ảnh hưởng của bước ghép.
- Bàn giao sơ đồ trước và sau, chiều dài đã dùng, khe nhỏ nhất và số bộ. Chỉ nhận thêm bộ khi đủ mảnh và qua kiểm định. Giữ phương án tốt nhất nếu lần thử thất bại.

### 4 · Kiểm định và đo hiệu suất

- Phụ trách `geometry.py` phần kiểm định, `check_outputs.py`, `test_project.py`, `schedule_benchmark.py` và `schedule_report.py`. Thống nhất dữ liệu báo cáo với người 5.
- Đối chiếu mã tại `8b1da65` với bản tích hợp bằng hai lượt chạy mới trên cùng 12 input, cùng CPU, seed 2026, 3 worker, 90/120 giây. Ghi mã commit, máy đo, cấu hình và thư mục kết quả riêng cho mỗi lượt. Lặp nhiều seed khi cần kết luận về chênh lệch nhỏ.
- Script `schedule_benchmark.py` hiện so E đã lưu với F. Viết thêm lệnh đo hai bản F riêng, giữ nguyên kiểm tra mã băm của phép đo E/F cũ.
- Kiểm tra đủ số lượng từng loại, biến đổi cứng, biên vải, khe tối thiểu 1 mm. Giao 12 JSON của từng bản, CSV theo mốc 10/30/60/90/120 giây, WA, thời gian thực và danh sách lỗi nếu có. Phân biệt kiểm tra cục bộ với chấm chính thức.

### 5 · Web, truy vết và thuyết trình

- Phụ trách `schedule_dashboard.html.in`, `tracing/check_schedule.py` và `web-trace/`. Nếu bổ sung màn hình chạy trực tiếp, đặt mã mới trong thư mục riêng và gọi `run-sparrow.sh` theo giao diện của người 1.
- Hiển thị tấm vải đúng tỷ lệ, gốc trái dưới, số bộ, cận diện tích, độ chênh và đồ thị WA theo giây. Ghi rõ lượt chạy trực tiếp và chế độ phát lại. Cận diện tích chưa bảo đảm khả thi về hình học.
- Đối chiếu 12 mẫu với JSON người 4 xác nhận. Demo mẫu 853, chuẩn bị bản phát lại ngoại tuyến và slide giải thích cách xếp. Khi chạy trực tiếp, xuất `result.json` và `WA-time.png`.

## Bắt đầu làm việc

Ví dụ dưới đây dành cho người 2. Các thành viên khác dùng đúng tên nhánh trong bảng. Nếu đã có bản sao sạch, bắt đầu từ lệnh `git fetch`.

```bash
git clone https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026.git
cd Sparrow-IT-Hackathon-2026
git fetch origin
git switch codex/02-sparrow-gls
bash setup.sh
source env.sh
out=$(mktemp -d)
bash run-sparrow.sh data/train/set_000853.json "$out/run" --workers 3 --seed 2026 --soft 90 --hard 120
python3 geometry.py data/train/set_000853.json "$out/run/result.json"
```

Sau khi kiểm tra, mỗi người chỉ thêm những tệp mình sửa vào commit rồi dùng `git push -u origin HEAD`. Ghi rõ thay đổi, lệnh kiểm tra, số liệu trước và sau, hạn chế còn lại trong pull request (PR).

## Quy trình tích hợp đề xuất

1. Người 1 chốt giao diện dữ liệu. Người 4 đo bản gốc từ tag `rust-scheduler-f`. Người 5 có thể bắt đầu với [dữ liệu phát lại](results/rust-scheduler/).
2. Người 2–5 tạo PR vào `codex/01-rust-scheduler`. Người 1 kiểm tra và tích hợp lần lượt, tránh đưa kết quả đo cũ vào thư mục chạy mới.
3. Người 4 kiểm tra lại bản tích hợp. Người 5 đối chiếu web với JSON. Người 1 mở một PR từ `codex/01-rust-scheduler` vào `main` kèm báo cáo và hướng dẫn chạy. Chỉ hợp nhất sau khi nhóm duyệt.

Khi trình bày, người 1 nói về mục tiêu và thời gian, người 2 mô tả Sparrow, người 3 minh họa ghép khối, người 4 giải thích số liệu và người 5 chạy demo.
