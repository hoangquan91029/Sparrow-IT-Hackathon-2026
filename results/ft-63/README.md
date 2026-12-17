# Benchmark FT và FT+ trên 63 mẫu

Đo ngày 17/12/2026, trước lần xuất bản mã FT. Mỗi bản chạy một lần mỗi mẫu, seed 2026, ba CPU logic, mốc mềm 90 giây và hạn cứng 120 giây. Bốn nhóm CPU chạy song song, mỗi nhóm chạy hai bản lần lượt. FT chạy trước trên 31 mẫu, FT+ trước trên 32 mẫu.

| Chỉ số | FT | FT+ |
|---|---:|---:|
| Tổng số bộ | 1.140 | 1.137 |
| FT+ thắng / hòa / thua so với FT | — | 1 / 58 / 4 |
| Thời gian trung bình (giây) | 113,94 | 115,02 |
| Số vòng trung bình | 52.197 | 55.352 |

Toàn bộ 126 nghiệm cuối đã qua hai bộ kiểm tra hình học cục bộ. Kết quả một seed trên máy đo có thể dao động khi chạy lại vì scheduler theo thời gian thực. Chưa gửi lên hệ thống chấm của ban tổ chức.

[Bảng từng mẫu](comparison.csv), [số liệu tổng](summary.json) và [mã băm bản chạy, đầu vào](manifest.json) lưu bằng chứng lần đo. Các đường dẫn tuyệt đối trong số liệu là vị trí trên máy đo. Tệp nhị phân có thể có mã băm khác khi build ở đường dẫn hoặc môi trường mới.
