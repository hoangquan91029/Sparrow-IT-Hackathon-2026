# FT · Đa luồng với scheduler linh hoạt

FT phân bổ các loại khối K1–K5 theo scheduler của F. Mỗi luồng Rust có thể nhận nhiều tác vụ kế tiếp. Dịch vụ Python giữ kho khối, ghép và kiểm tra nghiệm. Mốc mềm 90 giây và hạn cứng 120 giây áp dụng chung cho cả lượt.

Từ thư mục gốc repo trên Linux, thiết lập môi trường rồi build FT.

```bash
bash setup.sh
bash f_threads/build.sh
./run-f-threads.sh data/train/set_000359.json work/demo-ft-359 --workers 3 --seed 2026 --soft 90 --hard 120
source env.sh
python3 geometry.py data/train/set_000359.json work/demo-ft-359/result.json
```

Launcher tự build nếu chưa có bản chạy. Build sẵn trước khi tính giờ. Sau khi sửa mã, chạy lại bước build. Dùng FT_OFFLINE=1 khi đã có đủ gói Cargo và muốn build ngoại tuyến. Mỗi lượt dùng thư mục kết quả mới.

Build trích xuất F tại commit 8b1da6518f9b286300e8c53c6ea05bb3a9cece93 từ lịch sử Git, áp dụng [threads.patch](threads.patch) và [pool.rs](pool.rs), rồi biên dịch trong work/f-threads-build. Vì vậy cần checkout có lịch sử chứa commit này. Với bản clone nông, chạy git fetch --unshallow trước. Bản chạy hiện tại nằm tại work/f-threads-build/current. Các mô-đun Python được lấy từ cùng mốc F, bao gồm bộ ghép FT đã benchmark. Launcher run-f-threads.sh chọn đúng bản chạy này.

Mã policy.rs được kiểm tra khớp từng byte với F. Các gợi ý hình học, đường dẫn, tín hiệu tạm dừng và kết thúc được tách theo luồng và tác vụ. FT dùng một worker trong từng bộ tối ưu để tránh tạo nhóm Rayon phụ cho mỗi tác vụ. Lịch thực tế có thể thay đổi giữa hai lần chạy vì điểm ưu tiên phụ thuộc thời gian thực.

result.json chứa nghiệm cuối, metrics.json ghi số bộ và số vòng, events.jsonl ghi lịch điều phối, job-*/thread.json chứa PID, TID và thời gian CPU.

Kiểm thử sau khi build bằng các lệnh sau.

```bash
source env.sh
build="$PWD/work/f-threads-build/current"
cargo test --offline --locked --release --manifest-path "$build/sparrow/Cargo.toml" -p sparrow --bin ft
python3 -B f_threads/test_ft.py -v
(cd "$build" && python3 -B -m unittest -v test_scheduler.ScheduleTests.test_invalid_limits test_scheduler.ScheduleTests.test_existing_result test_scheduler.ScheduleTests.test_watchdog test_scheduler.ScheduleTests.test_real_worker_on_one_lane)
```

Hai bài kiểm thử tích hợp xác nhận ba luồng tìm kiếm cùng một PID có thời gian chồng lấp và bảo toàn nghiệm hợp lệ khi dịch vụ hình học gặp lỗi.

[Benchmark FT và FT+ trên 63 mẫu](../results/ft-63/README.md) được đo trước lần xuất bản này. Các công cụ benchmark ba bản khác trong thư mục này cần thêm môi trường K123 của lần đo gốc như mô tả trong mã.
