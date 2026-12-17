# Kiểm tra bản xuất bản FT ngày 17/12/2026

Build lại FT thành công từ checkout riêng trên Linux với Rust 1.100.1 và các gói Cargo đã có trên máy. Mã Rust của bộ điều phối FT, pool, search, boundary và optimizer khớp với nguồn của bản FT đã benchmark. 31 mô-đun Python khớp mã băm FT trong results/ft-63/manifest.json.

| Kiểm tra | Kết quả |
|---|---|
| Rust policy | 4 bài đạt |
| Python tích hợp FT | 2 bài đạt |
| Python scheduler chọn lọc | 4 bài đạt |

Kiểm thử tích hợp chạy bộ tối ưu thật trên mẫu 359 với ba luồng tìm kiếm, xác nhận cùng PID, TID khác nhau, thời gian chồng lấp và nghiệm hợp lệ. Kiểm thử lỗi xác nhận checkpoint hợp lệ được giữ lại khi dịch vụ hình học kết thúc bất thường. Kiểm tra scheduler gồm giới hạn không hợp lệ, bảo vệ thư mục đã có nghiệm, watchdog và một luồng thật.

Chưa chạy lại benchmark 63 mẫu trong lần xuất bản này. Số liệu đi kèm là kết quả đã đo trước đó.
