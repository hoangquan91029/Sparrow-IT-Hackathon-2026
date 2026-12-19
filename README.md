# FT cho bài toán Giác Đủ Bộ

**FT tìm cách xếp nhiều bộ rập hoàn chỉnh nhất trên tấm vải 6.000 × 1.500 mm trong 120 giây.** Chương trình dùng Sparrow để tìm các khối chứa một vài bộ, sau đó lặp, xoay và ghép các khối thành sơ đồ toàn tấm. Các luồng Rust nhận công việc linh hoạt, còn dịch vụ hình học ghép và kiểm tra trước khi lưu nghiệm.

![FT trên mẫu 662, từ 15 khối K2 chứa 30 bộ đến chuỗi hỗn hợp chứa 31 bộ](docs/ft/ft-mau-662.png)

*Hai sơ đồ thật của cùng một lượt FT trên mẫu 662. Mỗi bộ có 24 mảnh. Khối K2 có màu cam, khối K3 có màu xanh. Chiều ngang của mỗi tấm là 6.000 mm, chiều dọc là 1.500 mm.*

[Chạy FT](#chạy-ft) · [Quy trình](#quy-trình-từ-đầu-vào-đến-kết-quả) · [Ghép khối](#ghép-thành-sơ-đồ-toàn-tấm) · [Scheduler](#bộ-điều-phối-thời-gian) · [Kết quả](#kết-quả-đã-đo) · [FT và FT+](#ft-khác-ft-như-thế-nào) · [Mã nguồn](#đọc-mã-nguồn-theo-từng-bước)

## Web demo

Chạy `python3 main_web.py` từ thư mục gốc để mở web và chạy FT trực tiếp. Chọn mẫu từ `data/input/` hoặc `data/train/`. Web ghi nghiệm vào `results/output/output_web.json` và thay thế tệp sau mỗi lượt thành công. Xem [hướng dẫn sử dụng và kiểm thử](web-demo/README.md).

## Chạy FT

Khi đã nạp môi trường ảo, chạy `python main.py` và nhập tên file trong `data/input/`, ví dụ `mau-01.json`. Terminal cập nhật số giây đã chạy rồi in thời gian, số bộ và đường dẫn kết quả `results/output/mau-01.json`.

Môi trường của bản đã kiểm tra là Linux x86-64, Python có `venv`, công cụ biên dịch C/C++ và Rust. Bản xuất bản được build với Rust 1.100.1. Cần công cụ `git`, `patch` và đủ lịch sử Git để truy cập commit F `8b1da65`.

```bash
git clone https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026.git
cd Sparrow-IT-Hackathon-2026

python3 -m venv .tools/venv
source env.sh
python3 -m pip install -r requirements.txt

# Build trước khi đo thời gian giải
bash f_threads/build.sh

# Mỗi lượt dùng một thư mục đầu ra mới
./run-f-threads.sh data/train/set_000662.json work/demo-ft-662 \
    --workers 3 --seed 2026 --hard 120

# Kiểm tra kết quả sau khi giải
python3 geometry.py data/train/set_000662.json work/demo-ft-662/result.json
```

Để xuất riêng sơ đồ xếp với tên trùng file đầu vào, đặt file JSON vào `data/input/` rồi gọi launcher với đường dẫn file.

```bash
./run-f-threads.sh data/input/mau-01.json
# Kết quả: results/output/mau-01.json
```

Khi chạy lại cùng tên, launcher thay file kết quả sau khi solver hoàn tất. Truyền thư mục đầu ra làm đối số thứ hai nếu cần giữ `metrics.json` và các tệp theo dõi.

Nếu dùng clone nông, chạy `git fetch --unshallow` để lấy lịch sử trước khi build. Sau khi sửa mã FT, chạy lại bước build. Chi tiết và kiểm thử nằm trong [hướng dẫn FT](f_threads/README.md).

| Tệp đầu ra | Nội dung |
|---|---|
| `result.json` | Sơ đồ tốt nhất đã kiểm tra, dùng làm đầu ra |
| `metrics.json` | Số bộ, diện tích thừa, thời gian và thống kê |
| `events.jsonl` | Các quyết định giao việc, chuyển nén và mốc tăng số bộ |
| `best-N.json` | Sơ đồ ở lần đầu đạt N bộ |
| `job-*/thread.json` | Luồng thực hiện tác vụ và thời gian CPU |

**Launcher FT là `run-f-threads.sh`.** Nó gọi bản chạy riêng trong `work/f-threads-build/current`. Script build trích mã F tại `8b1da65`, áp dụng thay đổi đa luồng rồi biên dịch. Các tệp ở thư mục gốc và launcher lịch sử `run-sparrow.sh` phục vụ các phiên bản khác. Xem [quá trình dựng FT](f_threads/build.sh).

## Bài toán và các từ cần biết

Một bộ sản phẩm có nhiều loại mảnh, mỗi loại có số lượng cố định. Mọi bộ được xuất phải đủ mảnh. Các mảnh có thể xoay tự do và tịnh tiến, phải nằm trong tấm và cách nhau ít nhất 1 mm. Phép lật và biến dạng bị loại.

| Ký hiệu | Ý nghĩa |
|---|---|
| N | Số bộ hoàn chỉnh của nghiệm đã kiểm tra |
| K2 | Một khối chứa đúng hai bộ, có thể xếp xen kẽ các mảnh của chúng |
| K3 | Một khối chứa đúng ba bộ |
| Pitch | Khoảng dịch cần thiết để ghép khối kế tiếp |
| Archive | Kho lưu một số khối tốt để thử ghép |
| Mixed DP | Quy hoạch động tìm chuỗi gồm nhiều loại khối |
| Core | Bố cục tạm hoãn mảnh nhỏ để đặt mảnh lớn trước |
| Tail | Thử xếp thêm vào khoảng trống và sửa phần đuôi |

Nếu một bộ có diện tích A, tính bằng mm², thì diện tích vải thừa được tính như sau.

```text
WA = 9.000.000 − N × A
```

Cùng một đầu vào, WA giảm khi N tăng. Thu ngắn sơ đồ mà giữ nguyên N có thể tạo cơ hội thêm bộ ở bước sau. FT tính cận trên theo diện tích bằng phần nguyên của `9.000.000 / A`. Cận này chưa đảm bảo xếp vừa vì còn hình dạng và khe cắt.

## Quy trình từ đầu vào đến kết quả

```mermaid
flowchart TD
    A[Đọc JSON và phân tích hình dạng] --> B[Tính cận số bộ và danh sách tác vụ]
    B --> C[Bộ điều phối Rust]
    C --> D1[Sparrow tìm khối K1]
    C --> D2[Sparrow tìm khối K2]
    C --> D3[Sparrow tìm K3 hoặc tác vụ khác]
    D1 --> E[Kho khối hợp lệ]
    D2 --> E
    D3 --> E
    E --> F1[Lặp một loại khối]
    E --> F2[Ghép hỗn hợp bằng DP]
    E --> F3[Lấp khoảng trống]
    F1 --> G[Kiểm tra đủ bộ và hình học]
    F2 --> G
    F3 --> G
    G --> H[Lưu nghiệm tốt nhất]
    E -. Tiến độ của từng khối .-> C
    H -. Số bộ hiện tại .-> C
    C --> I{Còn ngân sách tìm kiếm?}
    I -->|Có| C
    I -->|Hết| J[Xuất result.json]
```

Các khối được gửi về và thử ghép trong lúc những lượt tìm kiếm khác vẫn tiếp tục. FT có thể tạo nghiệm hợp lệ sớm rồi cải thiện dần. Nghiệm thử thất bại được bỏ đi, nghiệm đã xác nhận vẫn được giữ.

## Sparrow tìm cách xếp một khối

FT phân tích diện tích, độ lõm, tỉ lệ cạnh và các cạnh thẳng dài để hỗ trợ thứ tự đặt và cách xoay. Một lượt Sparrow chỉ tập trung xếp K bộ trong khối đang được giao.

```mermaid
flowchart LR
    A[Khởi tạo vị trí các mảnh] --> B[Khám phá bố cục]
    B --> C[Thử vùng chứa ngắn hơn]
    C --> D[Dịch và xoay để giải quyết va chạm]
    D --> B
    B --> E[Nén khối]
    E --> F[Gửi bố cục hợp lệ tốt hơn]
```

1. **Khởi tạo.** Left-Bottom-Fill ưu tiên góc dưới bên trái. FT bổ sung thứ tự theo hình dạng, góc xoay và vị trí sát biên. Hệ thống còn thử cách khởi tạo mặc định hoặc khởi động từ nghiệm cũ.
2. **Khám phá.** Sparrow thử thu vùng chứa rồi dịch, xoay các mảnh để xử lý va chạm. Guided Local Search thay đổi trọng số các va chạm khó giải để hướng tìm kiếm sang bố cục khác.
3. **Nén.** Từ bố cục tốt, chương trình thử những thay đổi nhỏ để thu ngắn thêm. Scheduler có thể yêu cầu chuyển sang bước này khi tác vụ chững lại hoặc gần hết thời gian.

Trạng thái đang tìm có thể tạm va chạm. Chỉ bố cục hợp lệ mới được nhận vào các bước ghép nghiệm. Khám phá, nén và xử lý va chạm là phần lõi Sparrow mà FT kế thừa.

**Core Packing** tạo thêm một hướng khởi tạo. FT tạm hoãn một số mảnh nhỏ, cho Sparrow xếp phần lõi, sau đó tìm chỗ chèn lại đủ số mảnh còn thiếu. Nếu chèn thiếu, khối chưa được tính đủ K bộ. Một K2 hoàn chỉnh luôn có đúng hai lần số lượng của từng loại mảnh trong một bộ.

## Pitch và kho khối

Hai khối bất quy tắc có thể lồng phần lồi của khối này vào phần lõm của khối kia. Vì vậy khoảng dịch để ghép khối tiếp theo có thể ngắn hơn chiều dài hộp bao của một khối.

Ví dụ minh họa dưới đây giả sử mỗi khối dài 400 mm, pitch an toàn là 385 mm.

```text
Đặt theo hộp bao       15 × 400          = 6.000 mm
Đặt theo pitch        400 + 14 × 385    = 5.790 mm
Khoảng dài tiết kiệm                      210 mm
```

Khối đầu cần chiều dài riêng. Mỗi khối sau tăng chiều dài theo khoảng dịch đã kiểm tra. FT xét cả lặp cùng hướng và xoay xen kẽ 180°. Hai hướng tiếp giáp có thể có pitch khác nhau, nên đều phải kiểm tra. Xoay 180° giữ nguyên hình dạng của mảnh.

```text
Cùng hướng       [K ↑][K ↑][K ↑][K ↑]
Xen kẽ           [K ↑][K ↓][K ↑][K ↓]
```

FT dùng tìm kiếm nhị phân và đo khoảng cách hình học để tìm khoảng ghép an toàn trong một miền giới hạn. Đây là heuristic, có thể bỏ lỡ những cách lồng sâu hơn trên hình lõm.

Với mỗi K, kho giữ tối đa hai ứng viên theo hai tiêu chí.

| Tiêu chí | Vì sao cần |
|---|---|
| Chiều dài riêng nhỏ nhất | Có thể tốt ở đầu, cuối hoặc trên chuỗi ngắn |
| Pitch bình quân mỗi bộ nhỏ nhất | Có thể tốt khi lặp nhiều lần |

Nếu cùng một khối thắng cả hai tiêu chí, kho chỉ cần giữ khối đó. Một khối khớp riêng với hàng xóm cụ thể vẫn có thể bị loại vì không đứng đầu hai tiêu chí này.

## Ghép thành sơ đồ toàn tấm

### Lặp khối

Mỗi khi có khối mới, FT thử lặp nó theo chiều dài tấm, cả cùng hướng và xoay xen kẽ.

```text
[K2][K2][K2] ... [K2]       15 khối K2 = 30 bộ
```

### Ghép hỗn hợp bằng quy hoạch động

Mixed DP xét chuỗi gồm các kích thước và hướng khối khác nhau trong kho. Chương trình lưu trạng thái theo **số bộ và khối có hướng nằm cuối chuỗi**. Khi hai chuỗi có cùng trạng thái, giữ chuỗi có mép phải gần gốc hơn để chừa chỗ ghép tiếp.

| Ví dụ minh họa | Số bộ | Khối cuối | Mép phải |
|---|---:|---|---:|
| A | 20 | K2 hướng lên | 4.100 mm |
| B | 20 | K2 hướng lên | 4.050 mm |

FT giữ B. Từ B, chương trình tiếp tục thử các khối có thể nối thêm. Cách này giảm số phương án phải giữ trong bộ nhớ.

Trên mẫu 662 ở hình đầu README, FT thực hiện hai bước sau trong cùng lượt chạy.

| Mốc | Cách ghép | Số bộ | Số mảnh |
|---|---|---:|---:|
| Khoảng giây 4,26 | 15 khối K2 | 30 | 720 |
| Khoảng giây 77,83 | 9 khối K3 và 2 khối K2 | 31 | 744 |

Hai khối K2 nằm giữa chuỗi 31 bộ. Phép ghép hỗn hợp có thể thay tổ hợp trên cả sơ đồ. Bộ đếm kiểm tra `9 × 3 + 2 × 2 = 31`.

**Trong bản FT này, DP loại các chuỗi dài hơn 6.000 mm.** Giữ lại chuỗi N+1 đang vượt mép để thử nén là một hướng mở rộng riêng.

### Lấp khoảng trống và sửa phần đuôi

FT còn thử đặt thêm đủ mảnh của một bộ vào các hốc trống. Một nhánh nối thêm khối rồi tìm vị trí mới cho những mảnh vượt biên. Theo chu kỳ, chương trình cũng có thể bỏ khối cuối trong phương án thử để xếp lại phần đuôi.

Nếu cần thêm 24 mảnh mà chỉ đặt được 23, phương án thử bị bỏ. Mảnh của cùng một bộ được phép nằm rải trên tấm, miễn đủ số lượng và hợp lệ.

## Bộ điều phối thời gian

FT duy trì các luồng Rust có thể nhận nhiều tác vụ kế tiếp. Bản benchmark dùng ba CPU logic cho mỗi đầu vào. Mỗi lượt tìm khối dùng một worker xử lý va chạm, hạn chế tạo thêm nhóm luồng bên trong. Bộ giám sát và dịch vụ hình học có chi phí riêng.

![Lịch FT thực tế trên mẫu 662, ba luồng lần lượt nhận tám tác vụ, vùng xanh là khám phá và vùng cam là nén](docs/ft/ft-lich-662.png)

*Các khoảng bắt đầu, chuyển nén và kết thúc được trích từ nhật ký. Thời gian đã làm tròn khi hiển thị. [Dữ liệu mẫu 662](docs/ft/mau-662.json) chứa thời gian, thống kê và mã băm các tệp nguồn của hình.*

Danh sách việc ban đầu phụ thuộc độ phức tạp đầu vào. Đầu vào nhiều mảnh hoặc nhiều đỉnh thường được ưu tiên khối nhỏ. Nếu có mảnh nhỏ phù hợp, chương trình thử Core. Hàng đợi có thể chứa cách khởi tạo khác nhau cho cùng K.

Sau khi hàng đợi hết, scheduler mới cân nhắc một lượt khởi động lại từ nghiệm đã lưu theo mức ưu tiên gần mục tiêu. Cơ chế này có giới hạn số lần thử và thời gian còn lại.

### Scheduler biết tác vụ nào gần giúp thêm bộ

Với N bộ đang có, chương trình ước lượng pitch mục tiêu cho khối K.

```text
Pitch mục tiêu của K = 6.000 × K / (N + 1)
```

Ví dụ đang có 30 bộ và muốn thêm bộ thứ 31.

| Khối | Pitch mục tiêu |
|---|---:|
| K1 | 193,55 mm |
| K2 | 387,10 mm |
| K3 | 580,65 mm |

Nếu K3 có pitch 582 mm, nó cách mục tiêu khoảng 1,35 mm. Scheduler dùng khoảng thiếu, tốc độ cải thiện gần đây, chi phí vòng lặp, thời gian chững lại, công việc chờ và thời gian còn lại để cân nhắc tiếp tục hay dừng. Khả năng chia hết số bộ mục tiêu cho K cũng ảnh hưởng điểm ưu tiên.

Mục tiêu trên là tín hiệu ước lượng. Phải ghép và kiểm tra thật mới biết có vừa thêm bộ. Chiều dài khối đầu, số lần lặp và hình dạng các mối ghép có thể làm kết quả khác ước lượng.

| Quyết định | Hành vi |
|---|---|
| Tiếp tục hoặc gia hạn | Cấp thêm số vòng tìm kiếm |
| Chuyển nén | Thu ngắn tiếp từ bố cục hiện có |
| Dừng | Thu hồi lượt tìm kiếm để xử lý việc tiếp theo hoặc kết thúc |
| Khởi động lại | Thử cách khởi tạo khác hoặc bắt đầu từ nghiệm đã lưu |
| Tạm nghỉ | Nhường CPU cho ghép và kiểm tra hình học rồi tiếp tục |

### Hai mốc thời gian

```text
0 giây                            90 giây              120 giây
|-----------------------------------|---------------------|
Tìm kiếm, mở việc, nén, ghép          Hoàn thiện và ghi nghiệm
```

- Trước mốc mềm 90 giây, có thể mở lượt tìm khối mới nếu đủ ngân sách.
- Sau mốc mềm, các lượt đang chạy vẫn có thể tiếp tục nếu còn triển vọng.
- Gần hạn cứng 120 giây, hệ thống chừa thời gian để kết thúc, xử lý và ghi kết quả.

`--soft` và `--hard` điều chỉnh hai mốc này. Giới hạn được áp dụng cho cả lượt, thay vì cấp 120 giây riêng cho từng luồng. Các luồng chạy đồng thời nên tổng thời gian CPU có thể lớn hơn thời gian thực trôi qua.

## Kiểm tra và bảo toàn nghiệm

FT chỉ thay `result.json` sau khi kiểm tra số lượng từng loại mảnh, phép xoay và tịnh tiến, thứ tự đỉnh, biên tấm và khe cắt. Nghiệm nhiều bộ hơn được ưu tiên. Với cùng số bộ, sơ đồ ngắn hơn có thể được giữ để tạo cơ hội cải thiện tiếp.

```mermaid
flowchart LR
    A[Đã có N bộ hợp lệ] --> B[Thử phương án mới]
    B --> C{Đủ mảnh và hợp lệ?}
    C -->|Không| A
    C -->|Có và tốt hơn| D[Ghi tệp tạm rồi thay nghiệm]
    D --> E[Tiếp tục từ nghiệm tốt hơn]
```

Nếu đang có 30 bộ và lần thử 31 bộ thất bại, FT giữ 30 bộ. `best-N.json` ghi lần đầu đạt N, còn `result.json` có thể tiếp tục đổi khi tìm được sơ đồ cùng N nhưng ngắn hơn.

## Kết quả đã đo

Đợt đo ngày 17/12/2026 dùng 63 mẫu huấn luyện chọn trước, mỗi bản một lượt trên mỗi mẫu, seed 2026, ba CPU logic và mốc 90/120 giây. Kết quả một seed có thể thay đổi khi chạy lại do thời gian thực và lịch giao việc.

| Chỉ số | FT | FT+ |
|---|---:|---:|
| Tổng số bộ | 1.140 | 1.137 |
| Tổng vải thừa | 108,923 m² | 110,245 m² |
| Tận dụng vải trung bình | 80,79% | 80,56% |
| Thời gian trung bình | 113,94 giây | 115,02 giây |
| Thời gian lớn nhất | 118,56 giây | 118,58 giây |

FT+ thắng 1, hòa 58 và thua 4 mẫu theo số bộ từng mẫu. Toàn bộ 126 nghiệm cuối đã qua hai bộ kiểm tra cục bộ. Đây là kết quả nội bộ, chưa được hệ thống chấm chính thức xác nhận.

[Báo cáo 63 mẫu](results/ft-63/README.md) · [Từng mẫu](results/ft-63/comparison.csv) · [Số liệu tổng](results/ft-63/summary.json) · [Mã băm và cách chọn mẫu](results/ft-63/manifest.json) · [Kiểm tra bản xuất bản FT](f_threads/VALIDATION.md)

## FT khác FT+ như thế nào

FT đã có Mixed DP, có thể ghép nhiều loại khối ở nhiều vị trí. FT+ giữ cơ chế đó rồi thêm phép thử trực tiếp thay K3 cuối bằng hai bản sao cùng một K2.

```text
Trước         [Phần đầu 27 bộ][ K3 ]       = 30 bộ
Sau thử thay  [Giữ nguyên 27 bộ][ K2 ][ K2 ] = 31 bộ
```

Phép thay có thể được thử khi nhận khối phù hợp, trước DP và khi tìm kiếm kết thúc nếu còn thời gian. Nó có thể nhận ra một cơ hội sớm với ít phương án phải xét. DP cũng có thể tìm ra chuỗi tương tự nếu có các khối cần thiết trong kho và đủ thời gian.

Do khả năng trùng nhau, cần đối chứng riêng chi phí phép thay và thời điểm tìm được nghiệm. Kết quả tổng FT+ thấp hơn trong một đợt chưa đủ để quy toàn bộ chênh lệch cho phép thay. Launcher FT ở phần đầu dựng bộ ghép từ mốc F, chưa có phép thay này.

## Các hướng cải tiến tiếp theo

| Thành phần | FT đang làm | Hướng mở rộng |
|---|---|---|
| Nén | Sparrow nén bên trong từng khối | Nén chuỗi N+1 có xét các khối kề và cho bản sao dịch, xoay riêng |
| Ghép | DP chỉ giữ chuỗi vừa chiều dài tấm | Giữ một số chuỗi N+1 tạm vượt mép để thử nén |
| Kho | Giữ tốt nhất theo chiều dài riêng và pitch | Giữ thêm ứng viên khớp tốt với hàng xóm cụ thể |
| Điều phối | Ước lượng từ tiến độ và pitch từng tác vụ | Đo tác động của ứng viên lên chiều dài chuỗi N+1 rồi đổi ưu tiên |

Ví dụ một chuỗi 23 bộ có bảy K3 và một K2. Cải thiện K3 có thể tác động ở bảy chỗ. Cần ghép lại để đo số milimét thực sự giảm được, vì thay khối có thể đổi mối ghép và thứ tự.

Quy trình điều phối đề xuất là ghi chiều dài chuỗi mục tiêu, thử ứng viên trên bản sao của kho, ghép lại cùng mục tiêu, đo mức giảm theo thời gian tính toán rồi cân nhắc tác vụ tiếp theo. Phần tìm kiếm mới và bộ nén cần chia sẻ tín hiệu này.

Các hướng trên cần tích hợp và đo đối chứng. Một số đã có thí nghiệm cục bộ trước đây. Hiệu quả phụ thuộc cả chất lượng khối, cách giữ ứng viên, phép ghép, phép nén và scheduler. Đổi riêng thời gian chờ chưa đảm bảo thêm được bộ.

## Đọc mã nguồn theo từng bước

| Muốn tìm hiểu | Tệp |
|---|---|
| Dựng đúng phiên bản FT | [f_threads/build.sh](f_threads/build.sh) |
| Khởi chạy FT | [run-f-threads.sh](run-f-threads.sh) |
| Nhóm luồng nhận công việc | [f_threads/pool.rs](f_threads/pool.rs) |
| Chuyển F đa tiến trình sang FT | [f_threads/threads.patch](f_threads/threads.patch) |
| Đặc trưng mảnh và xác minh hình học | [geometry.py](geometry.py) |
| Biểu diễn khối và phép xoay 180° | [tiling.py](tiling.py) |
| Kho ứng viên và Mixed DP | [adaptive_plans.py tại mốc F](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/blob/8b1da6518f9b286300e8c53c6ea05bb3a9cece93/adaptive_plans.py) |
| Dịch vụ ghép và kiểm tra của FT | [schedule_geometry.py tại mốc F](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/blob/8b1da6518f9b286300e8c53c6ea05bb3a9cece93/schedule_geometry.py) |
| Tính pitch và lấp mảnh bằng Rust | [native_geometry.py](native_geometry.py), [native/lib.rs](native/lib.rs), [native/tail.rs](native/tail.rs) |
| Chính sách thời gian mà FT kế thừa | [scheduler/src/policy.rs tại mốc F](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/blob/8b1da6518f9b286300e8c53c6ea05bb3a9cece93/scheduler/src/policy.rs) |
| Dữ liệu và cách vẽ lịch mẫu 662 | [mau-662.json](docs/ft/mau-662.json), [draw_schedule.py](docs/ft/draw_schedule.py) |

Sau khi build, mã chạy FT nằm trong `work/f-threads-build/current/sparrow/src/bin/ft/`, gồm `run.rs`, `policy.rs`, `search.rs` và `pool.rs`. Các mô-đun Python cùng bản dựng nằm trong `work/f-threads-build/current/`. Thư mục này được tạo tại máy và không nằm trong Git.

Bản gốc Sparrow 0.3.0 của Jeroen Gardeyn và cộng sự dùng giấy phép MIT. Xem [giấy phép Sparrow](SPARROW-LICENSE) và [mã nguồn gốc đã khóa](https://github.com/JeroenGar/sparrow/tree/6186a79ecc33ba74a4b559b74eb68910c830e073). Phần lõi gồm LBF, GLS, khám phá, nén và jagua-rs. Phần dự án thêm gồm chiến lược khối đủ bộ, ghép, xử lý phần dư và tổ chức tìm kiếm theo thời gian.

[Lịch sử các bản A–G, hướng dẫn benchmark và website](README-HISTORY.md) được giữ để đối chiếu. README này ưu tiên cơ chế và cách chạy FT. Hình và số liệu sử dụng lần đo đã lưu, không phải một benchmark mới.
