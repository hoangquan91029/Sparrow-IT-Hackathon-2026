# Bàn giao dự án Sparrow · IT Hackathon 2026

**Ngày 15/12/2026 · Windows x64 · Trạng thái dừng ở bước dựng môi trường**

Đã đọc đề, xác định dữ liệu, kiểm tra các điểm tích hợp trong Sparrow và thử biên dịch. **Chưa xây dựng xong bản đối chứng, chưa viết phần cải tiến, chưa chạy solver, chưa đo benchmark và chưa có biểu đồ.** Người dùng yêu cầu dừng triển khai, lưu lịch sử vào một file Markdown rồi dọn các bản tải về và thư mục tạm. Khi tiếp tục, hãy bắt đầu từ mã nguồn và dữ liệu được ghim ở mục 2. Không có tệp thực thi hoặc bản vá thuật toán cần khôi phục.

## 1. Diễn biến và quyết định của người dùng

1. Ban đầu người dùng gửi mô tả tối ưu Sparrow, yêu cầu giải thích luồng mới trước khi viết code. Đã phân tích hai hướng gồm khởi tạo theo hình học và chạy song song ba block.
2. Người dùng gửi hai PDF, yêu cầu triển khai luồng đó và xuất **biểu đồ đường** trên dữ liệu trong đề. Đường **đỏ** biểu diễn bản cũ, đường **xanh** biểu diễn bản cải tiến. Có thể chọn xanh dương và ghi rõ trong chú giải.
3. Đã đọc cả hai PDF. Hồ sơ là biểu mẫu đăng ký. Đề thi cung cấp quy cách JSON và liên kết dữ liệu. Hai PDF không đính kèm sẵn bộ JSON. Không có yêu cầu điền hồ sơ, nộp bài hoặc đăng kết quả.
4. Không tìm thấy `nest2min.py` gốc trong các vị trí đã tìm. Khi được hỏi, người dùng xác nhận **“Dùng bản dựng lại theo mô tả”**. Vì vậy cần dùng Sparrow gốc chạy tuần tự để tái dựng mốc đối chứng. Ghi rõ “bản cũ dựng lại” trên biểu đồ và báo cáo. Không gán số đo lịch sử cho bản dựng này.
5. Đã tải đủ 1.000 input, đọc mã nguồn, kiểm tra API và thử build Rust. Khi người dùng đổi yêu cầu sang bàn giao và dọn máy, việc triển khai dừng lại. Phần dưới phân biệt những gì đã xác minh với các bước dự kiến. Phụ lục lưu nguyên văn đề xuất ban đầu để người tiếp theo không phải tìm lại nội dung dán.

## 2. Nguồn có thể khôi phục

| Tài nguyên | Phiên bản hoặc vị trí |
|---|---|
| Đề thi gốc | `C:\Users\Admin\Downloads\02 - Đề thi IT Hackathon 2026.docx.pdf` · trang 1–2 về cách chấm, trang 3–4 về JSON, trang 5 về dữ liệu |
| Hồ sơ | `C:\Users\Admin\Downloads\01 - Hồ sơ đăng ký IT Hackathon.doc.pdf` |
| [Dữ liệu từ đề](https://github.com/miqua2308/ITHackathon/tree/74dc598ba24ae50e4b483cc6d452a932927db66c) | `74dc598ba24ae50e4b483cc6d452a932927db66c` · thư mục `train` |
| [Sparrow](https://github.com/JeroenGar/sparrow/tree/6186a79ecc33ba74a4b559b74eb68910c830e073) | `6186a79ecc33ba74a4b559b74eb68910c830e073` · phiên bản 0.3.0 · MIT · Rust ≥ 1.90, edition 2024 |
| [jagua-rs](https://github.com/JeroenGar/jagua-rs) | Cargo ghim `=2.0.0`, feature `spp` |
| [Spyrrow](https://github.com/PaulDL-RS/spyrrow) | Python binding 0.10.0 · đã kiểm tra tệp khai báo API, chưa chạy thử solver |
| [Trang demo trong đề](https://it-hackathon-2026.vercel.app/) | Chưa xác minh checker chính thức hoặc gửi bài |

Đã đếm 1.000 file từ `set_000000.json` đến `set_000999.json`, tổng 8.106.166 byte trong bản checkout trên Windows. README của kho ghi 6–16 loại, 9–40 mảnh, 4–96 đỉnh. PDF ghi 8–40 mảnh và 52–75 đỉnh cho dữ liệu huấn luyện. File đầu có cả đa giác 5 đỉnh. Đọc số lượng thực tế từ JSON và tuân thủ giới hạn tổng quát của đề. Không lọc mất các mẫu khác với mô tả tóm tắt.

Các lệnh sau dành cho **lần tiếp tục**, chạy ở một thư mục trống có Git. Chỉ cần mạng khi chuẩn bị dữ liệu và thư viện. Solver phải chạy ngoại tuyến.

```powershell
git clone https://github.com/miqua2308/ITHackathon.git data
git -C data checkout --detach 74dc598ba24ae50e4b483cc6d452a932927db66c
git clone https://github.com/JeroenGar/sparrow.git sparrow
git -C sparrow checkout --detach 6186a79ecc33ba74a4b559b74eb68910c830e073
git -C sparrow switch -c hackathon-geometry
(Get-ChildItem -LiteralPath data/train -File -Filter 'set_*.json').Count
Get-FileHash data/train/set_000000.json,data/train/set_000999.json -Algorithm SHA256
```

SHA-256 đã ghi nhận trên máy này, có thể khác nếu Git tự đổi kiểu xuống dòng.

- Đầu tập · `BA9576E2E845518A9D6FE8F4F4245541BD3B1C5757BA687AD91B52A568DEAF42`
- Cuối tập · `7134AEA0904F1B54DE9F2807055669F702AEB6CD01B0E266C8696CAD21A6F0DA`

## 3. Hợp đồng dữ liệu và cách kiểm tra

- Tấm vải dài 6.000 mm theo trục x, rộng 1.500 mm theo trục y. Gốc ở góc trái dưới. Mỗi input có tối đa 30 loại, tổng tối đa 40 mảnh mỗi bộ. Đa giác đơn không lỗ, 3–256 đỉnh theo chiều ngược kim đồng hồ, có thể lõm hoặc có đỉnh thẳng hàng. Hình tròn dùng bán kính.
- Được quay liên tục và tịnh tiến. Cấm phản chiếu, đổi kích thước, đổi thứ tự hoặc bỏ đỉnh. Cho phép chạm biên. Khoảng cách Euclid giữa mọi cặp mảnh phải đạt ít nhất 1 mm, kể cả hai mảnh cùng bộ.
- Mỗi `set_id` nguyên phải có đúng `quantity` của từng `piece_id`. Lời giải rỗng hợp lệ. Vi phạm hoặc chạy quá 120 giây cho cả input khiến điểm tính theo 0 bộ.
- Diện tích một bộ bằng tổng diện tích từng loại nhân số lượng. `WA = L × W − n × A_bộ` và `utilization = n × A_bộ / (L × W)`. Tối đa hóa số bộ tương đương giảm WA **trên từng input**. Khi so sánh cả tập phải tính tổng WA riêng vì diện tích mỗi bộ khác nhau. Hai tổng WA chênh dưới 0,01 mm² thì xét thời gian.
- Tính lại phép quay và tịnh tiến bằng double, khớp các đỉnh với sai số tối đa 1e-6 mm. In ít nhất 9 chữ số thập phân. Kiểm tra hình đã khớp. Với hình tròn dùng khoảng cách tâm trừ bán kính tương ứng. Chỉ dùng hình xấp xỉ trong bước tìm kiếm.
- Đọc `L`, `W`, `pieces`. Mỗi loại có `id`, `quantity` và `vertices` hoặc `radius`. Đầu ra dùng `placements` theo ví dụ trong đề, mỗi mảnh chứa `set_id`, `piece_id` và `vertices` sau khi biến đổi hoặc `center` với hình tròn. Không xuất góc xoay thay cho đỉnh.

Ví dụ đầu vào nhỏ ở trang 3 để kiểm thử cả hai loại hình. Benchmark phải dùng các file thật trong kho.

```json
{"L":6000,"W":1500,"pieces":[
  {"id":"R1","quantity":2,"vertices":[[0,0],[60,0],[60,80],[0,80]]},
  {"id":"C1","quantity":1,"radius":50}
]}
```

## 4. Những điểm đã xác minh trong mã nguồn

| Đường dẫn trong Sparrow | Hành vi gốc và điểm tích hợp |
|---|---|
| `src/optimizer/lbf.rs` | `LBFBuilder::construct` dòng 55 sắp giảm dần theo diện tích bao lồi nhân đường kính, rồi lặp theo số lượng. `find_placement` dòng 104 gọi hàm tìm vị trí. Có thể bổ sung điểm ưu tiên có cờ bật tắt tại đây. |
| `src/eval/lbf_evaluator.rs` | Kiểm tra va chạm sơ bộ rồi kiểm tra polygon. Vị trí trống được chấm theo tọa độ điểm trong hình và góc hộp bao, trọng số x bằng 10, y bằng 1. Chỉ cộng điểm sát biên sau khi cả hai kiểm tra thành công. |
| `src/sample/search.rs`, `uniform_sampler.rs`, `best_samples.rs` | Lấy mẫu, giữ một số ứng viên tốt và tinh chỉnh hai lượt. Với xoay liên tục, sampler gốc thử 16 hướng đều nhau, bước tinh chỉnh vẫn có thể xoay. Chỉ thêm góc sát biên cho khởi tạo vì hàm tìm vị trí còn được dùng khi tối ưu. |
| `src/optimizer/mod.rs` | `optimize` nhận `initial_solution` hoặc dựng bằng LBF rồi chạy exploration và compression. Thời gian khởi tạo không nằm trọn trong hai bộ đếm đó. Cần deadline bên ngoài. |
| `src/config.rs`, `src/optimizer/separator.rs` | Mặc định 3 worker nội bộ cho mỗi pha. Có Rayon thread pool riêng. Nếu chạy 3 tiến trình, phải giới hạn cả số luồng nội bộ. |
| `cli/src/args.rs`, `cli/src/cli.rs` | CLI có `-i`, `-t`, `-e`, `-c`, `-s`, `--workers`, `-x`. Chia mặc định 80% khám phá, 20% nén. CLI ghi vào `output` tương đối, nên tách thư mục làm việc. |
| `src/util/listener.rs`, `src/util/terminator.rs` | Có thể lưu các mốc `ExplFeas`, `CmprFeas`, `Final` và kiểm soát thời gian. Phải xác minh lại trước khi chấp nhận. |

Trong jagua-rs đã xem `src/io/ext_repr.rs`, `src/io/import.rs` và `src/probs/spp/io/`. Trường phân cách là `min_item_separation`, góc xuất theo độ. Hình được dời về trọng tâm nội bộ. Khi dùng phép biến đổi đã xuất ra hệ gốc, tránh trừ trọng tâm hai lần. Kiểm tra phần bù biên vì thư viện có thể co cả vùng chứa. Dùng bán kính thực và các đỉnh gốc để xác nhận kết quả. Cấu hình mặc định của Sparrow có đơn giản hóa hình trong quá trình tìm kiếm.

## 5. Môi trường đã thử và lỗi còn lại

Máy báo 12 bộ xử lý logic. Chưa đo quota, số nhân vật lý hoặc giới hạn trên máy chấm. Python 3.12 của Codex có sẵn ở `C:\Users\Admin\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`. Lệnh `python` trên PATH ban đầu trỏ tới WindowsApps. Đã dùng pypdf và pypdfium2 có sẵn để đọc đề. Đã tải riêng Shapely 2.2.0, psutil 7.2.2 và Spyrrow 0.10.0 bằng `pip --target work/deps --no-deps`. Chưa cài matplotlib.

Đã thử Rust 1.100.1, Cargo 1.100.1, target `x86_64-pc-windows-gnu`, rustup profile minimal với `--no-modify-path`, và w64devkit 2.12.1 x64. Biến môi trường chỉ đặt trong tiến trình chạy. Bản clone Sparrow nguyên gốc sạch. Bản thử riêng `work/project/engine` sao chép `src`, README, LICENSE và sửa Cargo.toml chỉ để build thư viện, bỏ CLI khỏi workspace, đổi LTO thành false, codegen-units thành 12. Không có sửa đổi thuật toán nào trong bản thử.

Các lần chạy `cargo build --lib --release -j 6` lần lượt gặp các lỗi sau.

1. Rustup chưa chọn toolchain mặc định khi quá trình cài chưa xong. Đã giải quyết sau khi cài xong.
2. Không tìm thấy `dlltool.exe`. Bổ sung đường dẫn Rust self-contained thì gặp `dlltool: CreateProcess`. Đã thử thêm w64devkit có assembler.
3. **Lỗi cuối cùng** ở bước liên kết các build script của `anyhow`, `slotmap`, `zmij` là `ld.exe: cannot find -lgcc_eh: No such file or directory`. Đã tìm thấy `libgcc_eh.a` trong `<rust-sysroot>\lib\rustlib\x86_64-pc-windows-gnu\lib\self-contained`. Chưa thử sửa tiếp. Đây là lỗi dựng môi trường, chưa thể đánh giá chất lượng thuật toán.

### Cách tiếp tục đề xuất

1. Tạo môi trường cô lập ở ổ đủ trống. Có thể dùng Python 3.12 với `python -m pip install --no-cache-dir numpy shapely==2.2.0 psutil==7.2.2 spyrrow==0.10.0 matplotlib` trong venv. Thử chạy một input qua Spyrrow để dựng adapter và validator trước. API có `initial_solution` nhưng lớp `StripPackingSolution` không cho tạo trực tiếp. Cần kiểm chứng khả năng truyền warm start tự dựng. Chưa có bằng chứng API này cho phép tùy biến điểm LBF.
2. Để can thiệp trực tiếp LBF, dùng Rust và linker đồng bộ, chẳng hạn Rust MSVC với C++ Build Tools hoặc Linux có sẵn. Nếu tiếp tục GNU, kiểm tra `rustc --print sysroot`, `Get-Command dlltool,as,x86_64-w64-mingw32-gcc` và `x86_64-w64-mingw32-gcc -print-file-name=libgcc_eh.a`. Kiểm tra đường tìm thư viện trước khi build lại. Không trộn các bộ công cụ nếu chưa kiểm tra tương thích.
3. Dựng nguyên workspace Sparrow bằng `cargo build --release -p sparrow-cli --bin sparrow`. Thử với input mẫu Sparrow, sau đó mới chuyển đổi JSON đề thi. Dữ liệu đề thi và CLI Sparrow có schema khác nhau.
4. So sánh hai cấu hình trên **cùng một engine, cùng phiên bản và cùng mức luồng mỗi block**. Đừng so bản cũ từ binding với bản mới từ một engine khác rồi quy toàn bộ chênh lệch cho cải tiến.

## 6. Kế hoạch triển khai còn lại

```text
JSON → deadline chung → đặc trưng dùng chung nếu bật
     → Sparrow 1, 2, 3 bộ → kiểm tra từng block
     → tính pitch → nhân cùng chiều / xen kẽ 180°
     → xếp phần vải dư → kiểm tra độc lập → lưu JSON tốt nhất
```

- [ ] Tạo bộ đọc, xuất JSON và bộ kiểm tra độc lập. Test các cặp cách 1 mm, dưới 1 mm, chạm biên, hình lõm, hình tròn, lật gương, thiếu mảnh, mất đỉnh và đầu ra rỗng.
- [ ] Dựng A chạy tuần tự với 1, 2, 3 bộ tương ứng 12, 18, 25 giây. Giữ chung thuật toán pitch, xử lý đuôi và kiểm tra cho A và D. Với mỗi loại nhân `quantity` theo số bộ, rồi phân bổ lại đúng `set_id` khi xuất.
- [ ] Tính đặc trưng mỗi loại một lần. Gộp chuỗi gần thẳng hàng, kiểm tra đường đỡ để loại cạnh lõm, sinh góc cho bốn biên. Ưu tiên mềm các mảnh khó và lớn. Cân bằng độ tiếp xúc, chiều dài tăng và khoảng trống khó dùng. Giữ nguyên cơ chế gốc khi cờ tắt.
- [ ] Điều phối tối đa ba tiến trình, seed và thư mục riêng. Giới hạn `--workers` và Rayon theo CPU được cấp. Nếu có một core thì chạy tuần tự. Lưu mốc hợp lệ, xử lý lỗi từng worker, dự phòng thời gian kiểm tra và ghi tệp nguyên tử trước deadline.
- [ ] Thử sáu phương án cơ bản. Pitch là độ dời giữa hai bản sao. Với pitch cố định dương p, block dài b ≤ L, số bản sao dự kiến bằng `1 + floor((L-b)/p)`. Với xoay xen kẽ, kiểm tra cả hai chiều tiếp giáp và tất cả cặp có thể giao nhau. Xếp thêm bộ ở vùng dư, chỉ giữ các bộ đủ mảnh. Chọn theo số bộ hợp lệ cuối cùng.
- [ ] Ghi kết quả theo từng input, đo cả thời gian thực và CPU. Chạy thí điểm có phân tầng độ phức tạp, sau đó mở rộng khi đủ thời gian. Không suy rộng số liệu mẫu thành kết quả 1.000 input.
- [ ] Xuất CSV, JSON, biểu đồ đường PNG hoặc SVG, mã nguồn, hướng dẫn chạy và cách bật tắt từng cải tiến. Kiểm tra lại tệp xuất bằng validator.

## 7. Quy tắc so sánh và trình bày

| Cấu hình | Hình học | Lập lịch |
|---|---|---|
| A · cũ dựng lại | Tắt | Tuần tự |
| B · kiểm tra riêng hình học | Bật | Tuần tự |
| C · kiểm tra riêng song song | Tắt | Song song |
| D · cải tiến | Bật | Song song |

Biểu đồ người dùng yêu cầu chỉ cần hai đường **A đỏ** và **D xanh**. Nên dùng hai ô chung trục x theo mã input đã sắp xếp, ô trên cho số bộ hợp lệ, ô dưới cho số giây xử lý toàn trình. Phân biệt hai đường bằng kiểu nét hoặc ký hiệu khi trùng nhau. Đưa số lượng mẫu, seed, bộ xử lý và giới hạn thời gian lên báo cáo. Ghi số input tăng, bằng, giảm, số lỗi, tổng WA, thời gian tạo block, khoảng cách nhỏ nhất và RAM đỉnh. Nếu chạy với ngân sách rút ngắn phải thể hiện rõ.

Tài liệu ban đầu **báo cáo** 17.943 bộ trên 1.000 input, hiệu suất 77,8%, trung bình 115 giây/input. Những số này chưa được tái lập. 55 giây là tổng ba ngân sách. 25 giây là thời gian lý tưởng khi chạy đồng thời và chưa tính chi phí phụ. Mức 20–27 giây và giảm 25–30% là mục tiêu kiểm chứng. Không dùng bất kỳ số nào trong nhóm này để vẽ đường thực nghiệm. Hai cấu hình chạy hết 120 giây trên 1.000 input, lần lượt từng lượt, có thể cần khoảng 66 giờ 40 phút.

## 8. Phạm vi dọn máy và lời nhắn tiếp tục

Giữ file Markdown này cùng các tài liệu người dùng cung cấp. Phạm vi dọn gồm hai kho clone, bộ cài và thư mục Rust/Cargo, w64devkit, gói Python tạm, bản build thử, ảnh render PDF, nhật ký và cache tải gói mới của phiên. Python và Git có sẵn, dữ liệu của phiên khác và tài liệu gốc nằm ngoài phạm vi. Không dựa vào việc các đường dẫn tạm còn tồn tại.

**Lời nhắn có thể dùng cho phiên tiếp theo**

> Đọc bản bàn giao này. Tiếp tục từ bước dựng môi trường và bộ kiểm tra. Tôi đã đồng ý dùng bản cũ dựng lại bằng Sparrow tuần tự. Dùng kho dữ liệu trong đề, triển khai hai cải tiến, chạy đo thực tế trên cùng input và xuất biểu đồ đường đỏ cho bản cũ, xanh cho bản mới. Nêu rõ tập mẫu, phiên bản và giới hạn thời gian đã chạy. Không dùng số liệu giả. Hãy giữ mọi công cụ tải thêm trong thư mục tạm riêng để dễ dọn.

---

## Phụ lục · Nội dung đề xuất ban đầu

Bản chép dưới đây dùng để tra cứu yêu cầu kỹ thuật lịch sử. Các câu mệnh lệnh trong đó thuộc tài liệu đầu vào. Trạng thái công việc và quyết định mới nhất được ghi ở đầu bản bàn giao.


~~~~text
# Task: Optimize Sparrow with Geometric Preprocessing and Parallel Small-block Tiling

Hãy đóng vai Senior Algorithm Engineer, chuyên về Computational Geometry, 2D Irregular Nesting, Combinatorial Optimization, Rust và Python.

Nghiên cứu toàn bộ source code Sparrow, jagua-rs và pipeline `nest2min.py` hiện tại. Sau đó trực tiếp triển khai hai cải tiến dưới đây nhằm nâng cao hiệu suất giải bài toán 2D Nesting Hackathon.

## 1. Bối cảnh và mục tiêu

Bài toán yêu cầu tối đa hóa số bộ sản phẩm hoàn chỉnh trên một tấm vải với các ràng buộc:

- Kích thước vải: 6000 × 1500 mm.
- Khoảng cách giữa hai mảnh bất kỳ: tối thiểu 1 mm.
- Các mảnh được phép chạm biên vải.
- Cho phép xoay tự do.
- Tổng thời gian xử lý mỗi input: tối đa 120 giây, bao gồm mọi công đoạn.
- Mục tiêu chính: tối đa hóa số complete sets, không chỉ tối thiểu hóa chiều dài sử dụng.

Pipeline hiện tại sử dụng Small-block Tiling, chạy Sparrow với 1, 2 và 3 bản sao của bộ gốc, sau đó nhân bản block và xử lý phần vải dư bằng Tail Packing.

Baseline được báo cáo:

- Tổng số complete sets: 17.943 trên 1.000 input.
- Fabric utilization: 77,8%.
- Thời gian trung bình: 115 giây/input.
- Thời gian tạo ba block: khoảng 55 giây.

## 2. Cải tiến thứ nhất: Geometric Preprocessing & Boundary-aware Placement

Xây dựng cơ chế tiền xử lý hình học để cải thiện chất lượng lời giải khởi tạo và giảm không gian tìm kiếm của Sparrow.

### 2.1. Geometric Feature Extraction

Phân tích mỗi polygon để trích xuất:

- Diện tích.
- Chu vi.
- Bounding box.
- Minimum-area oriented bounding box.
- Convex hull.
- Convexity.
- Aspect ratio.
- Longest straight edge.
- Các chuỗi cạnh liên tiếp gần thẳng hàng.
- Góc định hướng của những cạnh thẳng quan trọng.
- Mức độ phù hợp khi đặt sát biên vải.

Chỉ tính toán đặc trưng một lần cho mỗi loại polygon và tái sử dụng cho các bản sao, tránh tính toán lặp lại.

Không được làm thay đổi hình học thực tế của polygon đầu vào.

### 2.2. Straight-edge Detection

Nhận diện các cạnh thẳng dài có tiềm năng đặt sát biên vải.

Không chỉ xét từng cạnh riêng lẻ mà còn nhận diện chuỗi các đoạn thẳng gần đồng phương, sử dụng tolerance hợp lý.

Xây dựng một Straightness Score được chuẩn hóa dựa trên chiều dài cạnh, chu vi và đặc điểm hình học của polygon.

Phân biệt cạnh nằm trên đường đỡ của polygon với cạnh lõm bên trong. Không giả định mọi cạnh thẳng dài đều có thể đặt sát biên mà không vi phạm ràng buộc.

### 2.3. Boundary-aware Orientation

Đối với những polygon có cạnh thẳng dài, sinh các góc xoay ứng viên để căn chỉnh cạnh với:

- Biên trên.
- Biên dưới.
- Biên trái.
- Biên phải.

Sử dụng các góc này như ứng viên ưu tiên trong giai đoạn initial placement.

Không giới hạn vĩnh viễn các polygon vào một số góc xoay cố định. Phải giữ nguyên khả năng continuous rotation trong quá trình exploration và compression.

### 2.4. Boundary Contact Scoring

Bổ sung heuristic đánh giá vị trí dựa trên:

- Chiều dài cạnh nằm gần biên vải.
- Mức độ căn chỉnh cạnh với biên.
- Mức độ tăng chiều dài strip.
- Khoảng trống khó sử dụng được tạo ra.
- Khả năng tận dụng phần không gian còn lại.
- Tính hợp lệ của vị trí và khoảng cách tối thiểu.

Thiết kế scoring function với các trọng số có thể cấu hình và chuẩn hóa.

Ưu tiên các vị trí tạo mật độ cao và giảm lãng phí tại biên, nhưng không được sử dụng hard constraint ép các polygon phải nằm sát biên.

Collision detection và các ràng buộc hình học phải luôn có mức ưu tiên cao hơn heuristic score.

### 2.5. Improve Initial Placement

Kiểm tra cơ chế sắp xếp và greedy placement hiện tại của Sparrow trước khi sửa đổi.

Kết hợp các yếu tố:

- Ưu tiên polygon lớn.
- Ưu tiên polygon khó sắp xếp.
- Ưu tiên polygon có cạnh thẳng dài phù hợp với biên.
- Giảm khoảng trống khó tận dụng.
- Tạo lời giải khởi tạo có mật độ cao.

Triển khai heuristic dưới dạng soft preference, không khóa cứng vị trí hay thứ tự polygon.

Giữ lại cơ chế initial placement gốc để fallback và so sánh benchmark.

Nếu việc chỉnh sửa trực tiếp Sparrow không phù hợp với kiến trúc hiện tại, hãy nghiên cứu phương án tạo geometric-aware warm start hợp lệ rồi đưa vào Sparrow.

## 3. Cải tiến thứ hai: Parallel Small-block Tiling

Pipeline hiện tại giải tuần tự ba bài toán độc lập:

- Block 1: 1 complete set, ngân sách 12 giây.
- Block 2: 2 complete sets, ngân sách 18 giây.
- Block 3: 3 complete sets, ngân sách 25 giây.

Ví dụ, nếu một set có 25 polygon, ba bài toán sẽ xử lý lần lượt 25, 50 và 75 polygon.

Hãy chuyển ba bài toán độc lập này sang thực thi song song bằng multiprocessing hoặc subprocess orchestration phù hợp.

### 3.1. Parallel Execution

Khi có ít nhất ba CPU core khả dụng:

- Worker 1: tối ưu block 1 set.
- Worker 2: tối ưu block 2 sets.
- Worker 3: tối ưu block 3 sets.

Thời gian tạo block lý tưởng giảm từ:

12 + 18 + 25 = 55 giây

xuống:

max(12, 18, 25) = 25 giây.

Tái sử dụng kết quả geometric preprocessing giữa các worker nếu khả thi.

Mỗi worker phải có seed, thư mục làm việc, input, output và log riêng biệt để tránh race condition.

### 3.2. Resource Management

Triển khai cơ chế quản lý tài nguyên CPU:

- Tự động phát hiện số CPU core thực sự được cấp.
- Cho phép cấu hình tổng số worker.
- Xét cả CPU affinity và container CPU quota nếu có.
- Tránh CPU oversubscription.
- Tránh lồng quá nhiều Sparrow worker bên trong các tiến trình song song.
- Fallback về sequential execution nếu chỉ có một CPU core.
- Không vượt quá giới hạn phần cứng của Hackathon.
- Quản lý timeout và hủy các subprocess an toàn.
- Bảo đảm một worker gặp lỗi không làm mất kết quả hợp lệ của các worker khác.

### 3.3. Adaptive Time Allocation & Early Stopping

Không chỉ thực hiện parallel execution một cách máy móc.

Hãy xây dựng cơ chế cho phép:

- Theo dõi chất lượng block theo thời gian.
- Dừng sớm nếu đạt tiêu chí chất lượng phù hợp.
- Lưu lại lời giải hợp lệ tốt nhất trong quá trình chạy.
- Tái phân bổ CPU và thời gian từ worker đã hoàn thành.
- Không sử dụng hết ngân sách cho một block đang bị mắc kẹt.
- Bảo đảm đủ thời gian cho Tiling, Tail Packing, Validation và ghi output.

Tiêu chí dừng sớm phải được thiết kế và benchmark cẩn thận vì Sparrow là heuristic, không thể coi việc không cải thiện trong một khoảng thời gian là bằng chứng đã đạt tối ưu toàn cục.

Sử dụng một global monotonic deadline cho toàn bộ pipeline, thay vì chỉ quản lý timeout riêng lẻ của từng subprocess.

## 4. Combined Optimization Pipeline

Triển khai pipeline theo kiến trúc:

Input JSON
→ Shared Geometric Preprocessing
→ Parallel Sparrow Block Optimization
→ Block 1 / Block 2 / Block 3
→ Block Quality Evaluation
→ Pitch Calculation
→ Normal & Alternate 180-degree Tiling
→ Tail Packing
→ Independent Validation
→ Best Valid Solution

Khi đánh giá block, không chỉ sử dụng density mà còn xét:

- Số complete sets chứa trong block.
- Chiều dài thực tế.
- Pitch khi nhân bản.
- Khả năng đan xen giữa các block.
- Số lần có thể nhân bản.
- Khả năng tận dụng phần vải dư.
- Tổng complete sets cuối cùng.

Giữ nguyên tính tương thích với định dạng input và output hiện tại.

Không triển khai thêm các cải tiến lớn ngoài phạm vi như Dynamic Programming hoặc thay thế toàn bộ Sparrow trong giai đoạn này.

## 5. Correctness & Reliability

Bảo đảm tất cả lời giải cuối cùng được kiểm tra độc lập bằng Shapely hoặc geometric validator tương đương.

Kiểm tra:

- Không có polygon chồng lấn.
- Khoảng cách giữa hai mảnh tối thiểu 1 mm.
- Mọi polygon nằm trong biên vải.
- Đủ số lượng từng loại mảnh cho mỗi complete set.
- Phép xoay và tịnh tiến bảo toàn hình học ban đầu.
- Không vượt quá giới hạn 120 giây.

Lưu lời giải hợp lệ tốt nhất theo cơ chế atomic write hoặc phương pháp tương đương.

Nếu thuật toán bị timeout hoặc crash, trả về lời giải hợp lệ tốt nhất đã tìm được, thay vì mất toàn bộ tiến trình.

## 6. Benchmark & Ablation Study

Thực hiện benchmark riêng biệt cho bốn cấu hình:

A. Baseline: Small-block Tiling hiện tại.

B. Geometric Preprocessing only.

C. Parallel Small-block Tiling only.

D. Combined: Geometric Preprocessing + Parallel Small-block Tiling.

Sử dụng cùng dataset, quy tắc hình học, seed, giới hạn thời gian và điều kiện phần cứng.

Đo lường:

- Total complete sets.
- Average complete sets per input.
- Fabric utilization.
- Block density.
- Block generation time.
- End-to-end runtime.
- CPU-time và wall-clock time.
- Số input được cải thiện, bằng nhau hoặc bị giảm điểm.
- Số timeout, crash và invalid layouts.
- Minimum geometric gap.
- Peak memory usage.

Thực hiện hai chế độ benchmark:

1. Fixed-quality benchmark: đo thời gian để đạt chất lượng tương đương baseline.
2. Fixed-time benchmark: sử dụng tối đa 120 giây để đo mức tăng complete sets.

Phân biệt rõ speedup do sử dụng thêm CPU core và speedup do cải tiến thuật toán.

Bắt đầu bằng một tập input đại diện cho các mức độ phức tạp khác nhau, sau đó mở rộng lên toàn bộ 1.000 input nếu điều kiện thực thi cho phép.

## 7. Performance Targets

Đặt các mục tiêu nghiên cứu:

- Giảm thời gian tạo block từ 55 giây xuống khoảng 20–27 giây khi có đủ CPU core.
- Giảm end-to-end runtime khoảng 25–30% ở chất lượng lời giải tương đương.
- Tăng complete sets khi sử dụng toàn bộ ngân sách 120 giây.
- Không tạo ra invalid layout.
- Không làm suy giảm đáng kể chất lượng trên các input mà baseline đã xử lý tốt.

Đây là mục tiêu cần kiểm chứng, không phải kết quả đã được xác nhận.

## 8. Expected Deliverables

Hãy thực hiện công việc trực tiếp trên source code, không chỉ đưa ra lý thuyết hoặc pseudocode.

Cung cấp:

1. Phân tích kiến trúc Sparrow hiện tại và các vị trí cần sửa.
2. Implementation hoàn chỉnh của geometric preprocessing.
3. Implementation của boundary-aware initial placement.
4. Implementation của parallel block execution.
5. Cơ chế quản lý CPU, timeout và global deadline.
6. Unit tests và integration tests.
7. Benchmark scripts và kết quả ablation study.
8. Báo cáo so sánh trước và sau cải tiến.
9. Danh sách file đã sửa và lý do sửa.
10. Hướng dẫn cấu hình, chạy và rollback từng cải tiến độc lập.

Không tự giả định Sparrow đã hỗ trợ một tính năng nếu chưa kiểm tra source code thực tế. Không tạo kết quả benchmark giả định rồi trình bày như kết quả thực nghiệm.

Ưu tiên correctness, reproducibility, performance và khả năng bảo trì.

Hãy bắt đầu bằng việc audit repository, xác định bottleneck và các điểm tích hợp phù hợp, sau đó lập kế hoạch và trực tiếp triển khai từng cải tiến, chạy test, benchmark và sửa lỗi phát sinh.
~~~~
