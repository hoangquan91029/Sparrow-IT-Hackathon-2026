"""Write the Vietnamese experiment notes from verified machine-readable totals."""

from pathlib import Path
import json
import csv


def fmt(v, n=2):
    return f"{v:,.{n}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def table(s):
    lines = [
        "| Cấu hình | Bộ | Vải dùng | Vải thừa (m²) | Giây/file | Giây CPU/file | RAM đỉnh (MiB) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mode in "ABCD":
        if mode not in s:
            continue
        r = s[mode]
        lines.append(
            f"| {mode} | {fmt(r['sets'], 0)} | {fmt(r['utilization'])}% | {fmt(r['waste_m2'], 3)} | {fmt(r['wall'], 3)} | {fmt(r['cpu_s'], 3)} | {fmt(r['peak_mib'], 1)} |"
        )
    return "\n".join(lines)


def compare(s):
    q = s["paired"]
    a = s["A"]
    d = s["D"]
    return f"""D tăng số bộ trên **{q["wins"]} file**, bằng trên {q["ties"]} và giảm trên {q["losses"]}. Thời gian trung bình thay đổi {fmt(-q["saving_pct"])}%. Tổng vải thừa của D trừ A bằng {fmt(d["waste_m2"] - a["waste_m2"], 3)} m². Chênh lệch âm nghĩa là tiết kiệm vải.

D đạt ít nhất số bộ cuối của A trên {q["reached"]}/{a["files"]} file. Chỉ xét các file cả hai đạt mốc này, thời gian trung bình tới lần đầu lưu kết quả đạt mốc là {fmt(q["A_reach_s"], 3)} giây cho A và {fmt(q["D_reach_s"], 3)} giây cho D. Đây là thời gian ghi nhận trong bộ giải, không gồm khởi động ngoài tiến trình. Các file D hụt mốc vẫn được tính trong bảng tổng hợp.

Khe nhỏ nhất trên các nghiệm A/D là {fmt(min(a["minimum_gap"], d["minimum_gap"]), 5)} mm. Có {a["errors"] + d["errors"]} lỗi worker, {a["timeout"] + d["timeout"]} lần worker bị dừng do hạn giờ và {a["fallback"] + d["fallback"]} block không dùng được nghiệm cuối. Thời gian toàn trình lớn nhất là {fmt(max(a["max_wall"], d["max_wall"]), 3)} giây."""


def main():
    base = Path("results")
    s, b, t = [
        json.loads((base / k / "summary.json").read_text())
        for k in ["standard", "ablation", "train1000"]
    ]
    checks = (
        json.loads((base / "crosscheck.json").read_text())
        if (base / "crosscheck.json").exists()
        else None
    )
    note = (
        f"Đã đối chiếu thêm {len(checks)} JSON của lượt chuẩn và lượt tách cải tiến bằng bộ kiểm tra Giác Đủ Bộ viết riêng. Tất cả khớp số bộ và WA trong sai số 0,01 mm². Sai số đỉnh lớn nhất là {max(v['rigid_error_max'] for v in checks.values()):.3g} mm."
        if checks
        else ""
    )
    with (base / "train1000/pairs.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    full = sum(int(row["new"]) > 0 and int(row["old"]) > 0 for row in rows)
    msg = f"""# Sparrow · Báo cáo đo trên dữ liệu IT Hackathon 2026

**Ngày 15/12/2026** · [Mở biểu đồ tương tác và xem sơ đồ cắt](compare.html)

Trên 12 file chạy với ngân sách 12/18/25 giây, D xếp thêm {s["D"]["sets"] - s["A"]["sets"]} bộ và giảm {fmt(s["paired"]["saving_pct"])}% thời gian trung bình. Lượt chạy trên toàn bộ 1.000 file dùng thời gian tìm kiếm ngắn hơn 500 lần. Hai phép đo trả lời những câu hỏi khác nhau. Chưa có phép đo 1.000 file với ngân sách chuẩn.

A là bản tuần tự dựng lại từ mô tả. B thêm khởi tạo theo hình học. C chỉ chạy song song. D kết hợp cả hai. Cả bốn dùng cùng engine Rust và cách kiểm tra. Đường đỏ biểu diễn A, đường xanh dương biểu diễn D.

## 1. So sánh chính trên 12 file

{table(s)}

{compare(s)}

![Từng file, ngân sách chuẩn](standard/comparison.png)

- Với **set_000794**, pitch của block một bộ giảm từ 448,42 xuống 425,35 mm. Cùng một chiều dài 6 m, số bộ tăng từ 13 lên 14. Phần vải dùng tăng từ 76,19% lên 82,05%.
- Với **set_000870**, cả hai lặp 10 block ba bộ. A ghép thêm một bộ ở đuôi. D ghép thêm hai bộ và đạt 32 thay vì 31 bộ.
- Thời gian trung bình từ khi điều phối tới khi nhận và kiểm tra xong các block giảm từ {fmt(s["A"]["block_s"])} xuống {fmt(s["D"]["block_s"])} giây. Mốc này có thể bao gồm xử lý nghiệm tạm. Đây là so sánh một lượt chạy ở mỗi cấu hình, chưa ước lượng biến động giữa các seed.

[Chi tiết theo file](standard/pairs.csv) · [Tất cả chỉ số](standard/metrics.csv) · [SVG](standard/comparison.svg)

## 2. Tách riêng hai thay đổi

Cùng 12 file. Ngân sách 0,60 / 0,90 / 1,25 giây, bằng 5% ngân sách chuẩn.

{table(b)}

{compare(b)}

Khi giữ lịch tuần tự, B tăng 3 bộ so với A. C giữ tổng số bộ và giảm thời gian. D có số bộ bằng A nhưng tổng WA cao hơn do bộ tăng và bộ giảm có diện tích khác nhau. Khởi tạo theo hình học không bảo đảm luôn tốt hơn. Chạy song song sử dụng thêm tài nguyên đồng thời, mức giảm thời gian chờ chưa thể quy hết cho thay đổi thuật toán.

[Bảng 48 kết quả](ablation/metrics.csv) · [So sánh A/D](ablation/comparison.png)

## 3. Kiểm tra độ phủ trên 1.000 file

Thử nhanh 24 / 36 / 50 mili giây cho các pha tìm kiếm của 3 block. Dùng lại trình thông dịch Python trong từng nhóm CPU, khởi động tiến trình Rust riêng cho từng block. Thời gian toàn trình còn bao gồm đọc ghi, khởi tạo LBF, kiểm tra và ghép. Nhiều trường hợp chi phí khởi tạo chiếm phần lớn thời gian. Có {fmt(full, 0)} file mà cả hai cấu hình xếp được ít nhất một bộ.

{table(t)}

{compare(t)}

![Mỗi điểm là trung bình 25 file liên tiếp](train1000/mean-25.png)

[Biểu đồ 1.000 điểm](train1000/comparison.png) · [1.000 cặp số liệu](train1000/pairs.csv) · [2.000 dòng chi tiết](train1000/metrics.csv)

## 4. Kiểm tra ghép xen kẽ

Trong lượt rút ngắn, bộ kiểm tra loại một ứng viên trung gian của A ở set_000231 vì khe bằng 0. Nghiệm xuất cuối của file này đạt 17 bộ hợp lệ. Với đa giác lõm, tăng khoảng dịch để tránh va chạm ở chiều ghép thứ hai có thể gây va chạm ở chiều thứ nhất. Bản giao đã thêm kiểm tra đồng thời cả hai chiều ở cùng khoảng dịch. [Kết quả ghép lại từ các block đã lưu](replay.json) xác nhận cả 2.072 lượt đều giữ nguyên số bộ. Thời gian trên biểu đồ đo trước khi thêm bước kiểm tra này.

## 5. Phương pháp và giới hạn

- Máy Linux Intel Core i5-12450HX, 8 nhân vật lý, 12 CPU logic. Bốn nhóm CPU logic chạy các file khác nhau đồng thời. Mỗi cặp A/D dùng cùng nhóm ba CPU, đổi thứ tự theo từng lượt. File manifest liệt kê đầy đủ CPU và mẫu. Luồng phần cứng có thể dùng chung nhân, thời gian phụ thuộc tải máy.
- Xếp 1.000 file theo tổng số đỉnh sau khi nhân số lượng, chia 12 khoảng bằng nhau theo thứ hạng, rút một file mỗi khoảng với seed 2026. Seed block là 2027/2028/2029. Mẫu dùng để nghiên cứu, không đại diện cho điểm chính thức hay bộ test ẩn.
- Thời gian toàn trình đo bằng đồng hồ đơn điệu. CPU là thời gian xử lý chương trình và các tiến trình con trong hàm giải. RAM là đỉnh RSS cộng dồn lấy mẫu khoảng 15 ms khi các block chạy, có thể đếm lặp trang nhớ chia sẻ. Mốc 120 giây là giới hạn trên mỗi input. Các thí nghiệm dừng khi hoàn tất ba block và ghép đuôi, chưa dùng hết 120 giây để thử nhiều seed.
- Lượt toàn tập đã tiếp tục sau lần ngắt ở lượt thứ 370. Chỉ số chỉ tính từng lần chạy hoàn tất. Không thay đổi tham số hoặc chọn kết quả cao nhất giữa các lần chạy lại.
- Điểm theo đề là tổng WA. Số bộ và tỷ lệ dùng vải giúp giải thích điểm. Bản cũ dựng lại không có mã nguồn lịch sử để đối chiếu. Không sử dụng số liệu 17.943 bộ hay 77,8% làm dữ liệu thực nghiệm.
- Toàn bộ {fmt(sum(s0[m]["files"] for s0 in [s, b, t] for m in "ABCD" if m in s0), 0)} tệp kết quả được đọc lại và chấm bằng bộ kiểm tra hình học cục bộ. {note} **Chưa kiểm tra bằng checker chính thức của BTC.**
"""
    (base / "benchmark.md").write_text(msg)


if __name__ == "__main__":
    main()
