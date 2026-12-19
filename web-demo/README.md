# Sparrow Web

Từ thư mục gốc dự án, chạy:

```bash
python3 main_web.py
```

Lệnh khởi động máy chủ cục bộ tại `http://127.0.0.1:8765/` và mở trình duyệt. Có thể dùng `--no-browser` để tự mở URL, hoặc `--port 8766` nếu cổng mặc định đang được dùng. Bấm Ctrl+C để dừng máy chủ. Nếu FT đang chạy, máy chủ đợi lượt đó hoàn tất để giữ kết quả hợp lệ.

## Chạy tối ưu

1. Chọn **Mẫu đầu vào** hoặc **Mẫu Train**. Hộp chọn liệt kê các tệp JSON trong `data/input/` hoặc `data/train/` và hỗ trợ tìm theo tên.
2. Chọn một tệp rồi bấm **Bắt đầu tối ưu**. Web chạy `run-f-threads.sh` của nhánh hiện tại với 3 worker, seed 2026, mốc mềm 115 giây và giới hạn cứng 120 giây. Cần môi trường solver như khi chạy CLI. Launcher ưu tiên Python trong `.tools/venv` nếu có.
3. Đồng hồ hiển thị số giây thực trong khi FT xử lý. Sau khi chạy, web hiện sơ đồ cuối, số bộ, tỷ lệ dùng vải, diện tích vải thừa và ba khối K1–K3 tìm được trong lượt đó. Mỗi bộ trong khối có một màu riêng. Khối FT dùng để ghép được đánh dấu.
4. Dùng nút cộng và trừ để thu phóng. Chỉ kéo được khi đã phóng to, trong phạm vi khung vải. Phần **Chi tiết mảnh và xuất tệp** cho phép chọn từng bộ hoặc từng mảnh, tải JSON gốc, SVG hoặc PNG.

Mỗi lượt thành công thay thế đúng một tệp `results/output/output_web.json`. Lượt lỗi hoặc quá hạn giữ nguyên tệp của lượt thành công gần nhất. Các đầu ra nội bộ được giữ tạm trong `work/` để đọc nghiệm và khối K1–K3, rồi tự dọn. Web khi mới khởi động không dùng tệp đầu ra có sẵn để điền kết quả.

Bộ chọn **Tiếng Việt / English** nằm trên thanh điều hướng. Trang lưu lựa chọn ngôn ngữ nếu trình duyệt cho phép.

## Benchmark và dữ liệu

Mục **Benchmark** vẫn dùng đối chứng lịch sử E/F trên 12 mẫu, với cấu hình đo được ghi trong chính mục đó. Bảng và biểu đồ dùng `results/rust-scheduler/comparison.csv`, `manifest.json`, `checks.json` và các mốc trong `metrics.json`. Tạo lại dữ liệu bảng bằng `python3 web-demo/build_data.py`.

Bộ kiểm định cục bộ của FT xác nhận sơ đồ. Kết quả trên web chưa phải điểm chấm của ban tổ chức. Máy chủ chỉ nghe trên loopback và chỉ lấy mẫu từ hai thư mục dữ liệu của repo.

## Kiểm thử

```bash
node web-demo/test_browser.mjs
python3 -m py_compile main_web.py web-demo/live_server.py web-demo/build_data.py
git diff --check
```

Kiểm thử trình duyệt mở một máy chủ cục bộ trên cổng ngẫu nhiên, chọn mẫu Train và chạy FT trong khoảng hai phút. Test dùng Chrome có sẵn hoặc đường dẫn trong biến `CHROME`, kiểm tra đồng hồ thật, ba khối và màu từng bộ, giới hạn kéo khi phóng to, đổi ngôn ngữ, Benchmark và tệp tải xuống. Lượt kiểm thử thành công cũng ghi đè `results/output/output_web.json`.
