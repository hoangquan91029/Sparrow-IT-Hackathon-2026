# Đối chiếu số liệu benchmark · 12 tệp, bản D, E, F

Ngày 16/12/2026 · Thẻ Trello "Đối chiếu và chuẩn bị slide" · Có dùng AI (Claude) để viết bộ chấm lại và soạn báo cáo.

## Kết luận:

- **Số liệu khớp hoàn toàn.** 204 phép so sánh giữa số của team và số chấm lại độc lập: **0 chỗ lệch**.
- **Cả 36 nghiệm đều hợp lệ** (3 bản D, E, F, mỗi bản 12 tệp) khi chấm lại bằng một bộ kiểm tra **viết độc lập từ luật trong Đề thi**, không dùng lại code kiểm tra có sẵn trong dự án.
- **Tổng số bộ:** D 242, E 242, **F 244**, đúng như báo cáo.
- **Độ chính xác tọa độ:** đỉnh lệch tối đa **2,8 × 10⁻¹² mm**, nhỏ hơn rất nhiều so với sai số cho phép 10⁻⁶ mm. Output in đủ chữ số.
- **Khe nhỏ nhất: 1,025 mm** (luật yêu cầu ≥ 1 mm).

## Bảng tổng hợp:

| Bản | Số bộ (team) | Số bộ (chấm lại) | Vải thừa, m² (team / chấm lại) | Dùng vải TB | Khe nhỏ nhất | Thời gian tối đa* | Kết quả |
|---|---:|---:|---|---:|---:|---:|---|
| D | 242 | 242 | 21,795 / 21,795 | 79,82% | 1,025 mm | 118,52 s | ✅ Khớp |
| E | 242 | 242 | 21,877 / 21,877 | 79,74% | 1,025 mm | 118,43 s | ✅ Khớp |
| F | 244 | 244 | 21,348 / 21,348 | 80,23% | 1,025 mm | 118,51 s | ✅ Khớp |

\* Thời gian lấy từ số liệu của team, không đo lại.

Theo từng tệp, F hơn E ở `set_000853` (33 → 34 bộ) và `set_000253` (22 → 23 bộ), bằng ở 10 tệp còn lại. Chi tiết 204 phép so sánh nằm trong `doi-chieu-chi-tiet.csv`.

## Đã đối chiếu:

1. **Số trên dashboard với số trong file dữ liệu.** Trang `results/rust-scheduler/benchmark.html` mở ngoại tuyến, không lỗi; các thẻ số (242 → 244 bộ, 79,74% → 80,23%, 2 / 10 / 0) khớp `summary.json`. Bảng tổng của `results/anytime/benchmark.html` khớp `summary.csv`.
2. **Số trong file dữ liệu với nghiệm thật.** Với từng tệp trong `comparison.csv` (E, F và D, E) và `anytime/pairs.csv` (D): số bộ, vải thừa (sai số ≤ 0,01 mm²), tỉ lệ dùng vải và khe nhỏ nhất đều khớp với kết quả chấm lại từ `Output-D.zip`, `Output-E.zip`, `Output-F.zip`.
3. **Bộ chấm lại có bắt lỗi đúng không.** Thử cố ý làm hỏng một nghiệm: làm tròn 4 chữ số, bỏ 1 mảnh, đẩy mảnh chạm nhau, đẩy mảnh ra ngoài vải, lật mảnh. Cả 5 trường hợp đều bị đánh hỏng. Làm tròn 9 chữ số vẫn hợp lệ.

## Những điểm cần lưu ý (không phải lỗi số liệu):

1. **Biên thời gian rất sát.** Thời gian tối đa khoảng 118,5 s, chỉ dư **khoảng 1,5 s** so với giới hạn 120 s, và nhiều tệp chạy tới 118,4–118,5 s. Nếu máy chấm chậm hơn hoặc BTC tính thời gian khác (khởi động, đọc ghi), có thể có tệp bị quá giờ và tính 0 bộ. Cần câu trả lời của BTC về cách tính 2 phút và cấu hình máy chấm.
2. **Phạm vi mẫu nhỏ.** 12 tệp, mỗi cấu hình chạy 1 lần với seed 2026, chưa đo dao động giữa các seed. Kết quả chưa đại diện cho bộ test ẩn.
3. **Chưa chạy checker chính thức của BTC.** Ba bộ kiểm tra cục bộ (hai của team và bộ chấm lại này) đều cho kết quả hợp lệ, nhưng vẫn nên nộp thử vài nghiệm lên trang của BTC.
4. **Con số 17.943 bộ trên 1.000 tệp không có nghiệm trong repo**, nên báo cáo này không đối chiếu được. Nếu mục B3 dùng con số này thì cần file kết quả gốc (CSV hoặc nghiệm từ Kaggle) để kiểm tra.
5. **Tên cấu hình không thống nhất giữa các báo cáo.** Ví dụ trong `results/benchmark.md`, C là "chỉ chạy song song", còn trong `results/anytime/`, C là "Anytime hạn cứng 90 s". Nên ghi rõ tên đầy đủ khi đưa số vào proposal hoặc slide.

## Ảnh kèm theo:

Số bộ theo từng tệp, E so với F:

![Số bộ theo từng tệp, E so với F](B3-hinh1-tong-quan-E-F.png)

Sơ đồ xếp của F trên `set_000870` (33 bộ, 84,43% vải):

![Sơ đồ xếp của F trên set_000870](B3-hinh2-so-do-F-set_000870.png)

## Cách chạy lại:

Từ thư mục gốc của repo, giải nén một gói nghiệm (ví dụ `results/rust-scheduler/Output-F.zip`) vào `work/output-F`, rồi chạy:

```bash
python3 results/doi-chieu/check_layout.py data/train work/output-F work/ket-qua-F.json
```

Cần Python 3 và numpy, mỗi bản chạy khoảng 3 giây trên 12 tệp. Kết quả mong đợi với F: 12 dòng `True`, tổng 244 bộ.
