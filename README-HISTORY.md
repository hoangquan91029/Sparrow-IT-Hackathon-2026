# Sparrow cho bài toán Giác đủ bộ · IT Hackathon 2026

[Phân công nhóm 5 người](PHAN-CONG-SPARROW-5-NGUOI.md) · [Tài liệu đề thi](tai-lieu/) · [Benchmark A–D](results/anytime/benchmark.md) · [Tải output D](results/anytime/Output-D.zip)

## FT · Đa luồng với scheduler linh hoạt

[Hướng dẫn cài đặt và chạy FT](f_threads/README.md) · [Benchmark 63 mẫu](results/ft-63/README.md)

```bash
bash setup.sh
bash f_threads/build.sh
./run-f-threads.sh data/train/set_000359.json work/demo-ft-359 --workers 3 --seed 2026 --soft 90 --hard 120
```


## Bản F · Điều phối bằng Rust

[Tải bản F và các tệp benchmark trên GitHub Releases](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/releases/tag/rust-scheduler-f)

Trong lần đo 12 tệp với seed 2026, F đạt **244 bộ** so với 242 bộ của E. Hai tệp `set_000253` và `set_000853` tăng mỗi tệp một bộ. Để xem lịch tìm kiếm trên máy, tải gói `Sparrow-Rust-Scheduler.zip`, giải nén và mở `results/rust-scheduler/benchmark.html`.

[Phát lại lịch E và F](results/rust-scheduler/benchmark.html) · [Báo cáo](results/rust-scheduler/benchmark.md) · [Biểu đồ](results/rust-scheduler/comparison.png) · [Số liệu từng tệp](results/rust-scheduler/comparison.csv) · [12 nghiệm F](results/rust-scheduler/Output-F.zip)

Dùng `bash setup.sh` để cài mới trên Linux x86-64. Nếu đã dựng bản E, chỉ cần biên dịch bộ điều phối. Từ thư mục gốc dự án, chạy các lệnh sau với một thư mục kết quả trống.

```bash
source env.sh
cargo build --locked --release --manifest-path scheduler/Cargo.toml
./run-sparrow.sh data/train/set_000253.json work/demo-f --workers 3 --seed 2026 --soft 90 --hard 120
python3 geometry.py data/train/set_000253.json work/demo-f/result.json
```

Lệnh `run-sparrow.sh` chạy thẳng chương trình Rust. Có thể gọi `scheduler/target/release/sparrow-schedule` với các tham số tương tự sau khi nạp `env.sh`. Lệnh `python3 anytime.py ... --backend rust` vẫn chạy bản E để đối chiếu.

- [main.rs](scheduler/src/main.rs) giám sát thời hạn bằng đồng hồ đơn điệu. Tiến trình cha kết thúc nhóm tối ưu nếu cần để bảo toàn nghiệm hợp lệ gần nhất. Kết quả trống dự phòng được khởi tạo trước khi đọc đầu vào.
- [run.rs](scheduler/src/run.rs) khởi chạy và thu hồi worker Sparrow, đọc tiến độ, cấp hạn mức vòng lặp, tạm dừng worker khi cần CPU cho xử lý hình học, chuyển sang nén, chọn thời điểm ghép khối và xếp phần dư. Gần hạn cứng, bộ điều phối chừa thời gian để dừng và lưu số liệu.
- [policy.rs](scheduler/src/policy.rs) chọn khối theo số mảnh và số đỉnh. Với đầu vào nhiều đỉnh, lịch ưu tiên thử lại khối nhỏ bằng khởi tạo khác. Điểm ưu tiên phụ thuộc vào mức cần thu hẹp để vừa thêm một bộ, tốc độ cải thiện gần đây, chi phí vòng lặp và khả năng chia hết của số bộ đích cho kích thước khối. Sau mốc mềm không mở lượt mới. Lượt có cơ hội tăng số bộ được giữ lâu hơn để nén.
- [schedule_geometry.py](schedule_geometry.py) là tiến trình Python duy trì kho hình học và thực hiện yêu cầu qua luồng JSON. Phần này ghép khối bằng quy hoạch động, gọi thư viện Rust của E, kiểm tra độc lập, lưu `best-N.json` khi số bộ tăng và thay `result.json` bằng thao tác đổi tên nguyên tử. Chỉ `result.json` là nghiệm cuối. Các tệp trong `job-*` chỉ là dữ liệu trung gian.

### Đo lại E và F

Mốc E ở `results/rust-adaptive` đã được lưu trước khi thay đổi. Script kiểm tra SHA-256 và chạy F trên cùng 12 đầu vào, 4 nhóm CPU cố định [0,4,8], [1,5,9], [2,6,10], [3,7,11]. Máy cần truy cập đủ các CPU này để tái lập phép đo. Không có yêu cầu 12 CPU khi giải từng tệp. Dùng thư mục mới khi đổi mã hoặc môi trường.

```bash
source env.sh
cargo test --locked --release --manifest-path scheduler/Cargo.toml
python3 -m unittest -v test_project test_anytime test_native test_scheduler
python3 schedule_benchmark.py work/bench-f
python3 schedule_report.py work/bench-f
```

Mở `work/bench-f/benchmark.html` ngoại tuyến, chọn tệp và nhấn vào thanh thời gian từng tiến trình. Màu xanh lam đánh dấu tìm kiếm và màu cam biểu thị nén. Hai sơ đồ hiển thị nghiệm lần đầu đạt số bộ tại thời điểm đó và chuyển sang nghiệm cuối lúc kết thúc. CSV và ZIP tải từ cùng thư mục. Cờ `--second` của script báo cáo dùng thêm gói kiểm tra độc lập `giac_du_bo` khi có sẵn trong PYTHONPATH.

Gói `Sparrow-Rust-Scheduler.zip` chứa mã nguồn, dữ liệu train, mốc E, lần đo F và nhật ký phát lại. Kho đầy đủ giữ các báo cáo khác, tài liệu lịch sử và tệp minh họa bên thứ ba. Không đóng gói môi trường cài đặt, thư viện kiểm tra thứ hai hoặc tệp nhị phân đã biên dịch.

## Rust và Tail Packing · So sánh với Adaptive Anytime D

[Phát lại D và E](results/rust-adaptive/benchmark.html) · [Báo cáo 12 đầu vào](results/rust-adaptive/benchmark.md) · [CSV](results/rust-adaptive/comparison.csv) · [12 nghiệm E](results/rust-adaptive/Output-E.zip) · [Lần thử đầu](results/rust-tail/benchmark.md)

Bản E dùng Rust cho khoảng dịch giữa hai khối, kiểm tra va chạm khi ghép, biến đổi tọa độ khi nhân hoặc đảo khối và tìm vị trí xếp phần dư. Sparrow tiếp tục chạy tìm kiếm bằng Rust. Python quản lý thời gian, chọn và ghép các khối bằng quy hoạch động, đóng gói dữ liệu và xác minh nghiệm cuối. Cờ `--backend python` giữ đường xử lý của D, bao gồm worker Sparrow viết bằng Rust ở cả hai bản.

- `native/lib.rs` tìm khoảng dịch bằng 14 vòng chia đôi, lọc cặp theo hộp bao và đo khoảng cách qua GEOS. `native/tail.rs` dò khoảng trống theo hàng trên lưới, thử các hướng xoay, kiểm tra lại hình học liên tục với khoảng cách mục tiêu 1,025 mm. Thời hạn và việc thiếu bất kỳ chi tiết nào đều có thể làm một lượt thử bị hủy.
- `native_geometry.py` chuyển dữ liệu qua ctypes, thử ghép thêm khối, đưa chi tiết vượt mép vào vùng trống hoặc xếp một bộ mới. Một nhánh khác xếp các mảnh lớn trước rồi lấp các mảnh nhỏ trước khi nhân khối. Mỗi nghiệm được kiểm tra lại với toàn bộ nhu cầu trước khi lưu.
- `results/rust-tail` lưu lần thử đầu với hai lượt ưu tiên khối hoãn chi tiết nhỏ. `results/rust-adaptive` lưu lần đo cuối với lịch đã điều chỉnh. Khi bộ điều phối giới hạn kích thước khối dưới 4 bộ, E ưu tiên thử lại với đủ chi tiết và giới hạn nhánh hoãn ở khối 2 bộ. Hai lượt dùng cùng danh sách đầu vào. Không lựa chọn kết quả tốt nhất từng tệp giữa hai lượt.
- `results/anytime/*/D` là mốc đã lưu trước thay đổi. Bản sao mã cũ ở `rollback/pre-rust-tail.tar.gz`. Mã khác biệt của lần thử đầu ở `results/rust-tail/first-source/`. Có thể thay hai tệp tương ứng trong một bản sao dự án để tái lập lần thử đầu.
- Gói `Sparrow-Rust-Tail.zip` tập trung vào mã giải, 1.000 tệp dữ liệu, benchmark D và hai lượt E cùng nhật ký, nghiệm và mốc để phát lại. Các tài liệu, trang web lịch sử, ảnh GIF minh họa và thí nghiệm gốc của Sparrow nằm trong kho đầy đủ. Gói không chứa môi trường Python, thư mục biên dịch hay thư viện kiểm tra thứ hai.

### Chạy trên Linux x86-64

Máy mới chạy `bash setup.sh` một lần. Nếu đã dựng Sparrow, chỉ cần dựng lại thư viện hình học. Mỗi lệnh giải dùng một thư mục trống.

```bash
source env.sh
python3 build_native.py
python3 -m unittest -v test_project test_anytime test_native
python3 anytime.py data/train/set_000272.json work/demo-e --backend rust --soft 90 --hard 120
python3 geometry.py data/train/set_000272.json work/demo-e/result.json
```

### Đo lại 12 tệp

Script dùng đúng bốn nhóm CPU logic từ 0 đến 11 trong `results/anytime/manifest.json`, kiểm tra hash đầu vào và nghiệm D, dùng seed 2026 và giới hạn 90/120 giây. Mỗi lượt độc lập có thể khác nhau vì bộ điều phối dựa vào thời gian thực. Đo pitch riêng sau khi lượt giải kết thúc. Cờ tùy chọn `--second` của `rust_report.py` yêu cầu gói kiểm tra cục bộ `giac_du_bo` trong PYTHONPATH.

```bash
source env.sh
python3 rust_benchmark.py work/compare-e
taskset -c 0 python3 pitch_benchmark.py work/compare-e
python3 rust_report.py work/compare-e
python3 rust_dashboard.py work/compare-e
```

Mở `work/compare-e/benchmark.html` để xem. Trang đọc trực tiếp dữ liệu nhúng, cho phép phát lại các mốc tăng số bộ và nghiệm cuối. `Output-E.zip` chứa 12 tệp JSON lấy tên tương ứng với đầu vào.

## Bắt đầu sau khi clone

Kho này đã chứa mã nguồn Rust trong `sparrow/`, 1.000 đầu vào trong `data/train/`, kết quả và web ngoại tuyến. Không cần lấy thêm submodule. Để xem ngay, hãy mở `results/anytime/benchmark.html` hoặc `web-trace/anytime.html` từ thư mục đã tải về. Để chạy thuật toán trên Linux, chạy `bash setup.sh` một lần rồi dùng các lệnh dưới đây.

Số liệu chuẩn của Adaptive Anytime được đo trên 12 tệp. Thư mục `results/train1000/` là lượt chạy rút ngắn của phiên bản trước. Các ZIP ở thư mục gốc và thư mục `Sparrow-source/` lưu bản trước Adaptive Anytime. [Bản ZIP cũ đầy đủ](https://github.com/hoangquan91029/Sparrow-IT-Hackathon-2026/releases/tag/pre-anytime) được lưu riêng. Dùng mã ở thư mục gốc để phát triển tiếp.

Nguồn gốc của mã Rust là [Sparrow](https://github.com/JeroenGar/sparrow/tree/6186a79ecc33ba74a4b559b74eb68910c830e073), kèm [giấy phép](SPARROW-LICENSE) và [các thay đổi](sparrow.patch). [Dữ liệu đầu vào](https://github.com/miqua2308/ITHackathon/tree/74dc598ba24ae50e4b483cc6d452a932927db66c) được giữ nguyên.

Bản nghiên cứu trên Linux x86-64, ngày 15/12/2026. Mở [bảng so sánh](results/compare.html) bằng trình duyệt, không cần máy chủ. [Báo cáo](results/benchmark.md) giải thích cách đo và phạm vi kết luận. Tệp `result.json` trong từng thư mục chạy chứa duy nhất đối tượng `placements`.

## Adaptive Anytime · Kết quả 12 tệp

[Mở bảng kết quả](results/anytime/benchmark.html) · [Output D](results/anytime/Output-D.zip) · [Benchmark A/B/C/D](results/anytime/benchmark.md) · [Phát lại bộ điều phối](web-trace/anytime.html)

Trong phép đo mới, A và B tương ứng với cờ A và D của chương trình cũ. C và D dùng `anytime.py`. Các bảng phía dưới mục này giữ tên cấu hình ban đầu. Dùng thư mục trống cho mỗi lượt giải.

```bash
source env.sh
cargo build --manifest-path sparrow/Cargo.toml --release --locked -p sparrow --bin anytime
python3 anytime.py data/train/set_000272.json work/demo-d --backend python --soft 90 --hard 120
python3 geometry.py data/train/set_000272.json work/demo-d/result.json
python3 -m unittest -v test_project test_anytime
```

Để tái đo cùng mẫu với 4 nhóm CPU, chạy hai lệnh theo thứ tự. Số nhóm thực tế phụ thuộc CPU affinity và hạn mức cgroup. Lệnh thứ hai chỉ tiếp tục các lượt chưa được kiểm tra.

```bash
python3 bench.py work/repeat/baseline --count 12 --lanes 4 --modes AD --seed 2026
python3 any_bench.py work/repeat
python3 check_outputs.py work/repeat
```

Mỗi lượt có `result.json`, `metrics.json` và khi chạy benchmark có thêm `verified.json`. C/D ghi thêm `events.jsonl` và mốc đầu tiên đạt từng số bộ. Bản báo cáo ở đây còn dùng bộ kiểm tra độc lập `giac_du_bo` cục bộ qua `check_outputs.py --second`. Khi thư viện đó có trong PYTHONPATH, có thể tạo lại báo cáo bằng `python3 check_outputs.py work/repeat --second`, `python3 anytime_report.py work/repeat` rồi `python3 deliver_anytime.py work/repeat` sau khi lưu kết quả kiểm thử và nhật ký như trong thư mục benchmark.

Bản gốc đã lưu trong `rollback/pre-anytime.tar.gz`. Có thể giải nén sang thư mục khác để đối chiếu. Mã giải cũ, tệp thực thi block và bộ kiểm tra được kiểm tra bằng `sha256sum -c rollback/baseline.sha256`.

## Chạy trên máy đã dựng

Từ thư mục chứa tệp này, chạy trong Bash hoặc Zsh. Môi trường Python và Rust riêng nằm trong `.tools/`. Không cần Internet khi giải đề.

```bash
source env.sh
python3 solve.py data/train/set_000794.json work/old --mode A
python3 solve.py data/train/set_000794.json work/new --mode D
python3 geometry.py data/train/set_000794.json work/new/result.json
python3 -m unittest -v test_project
```

Trên máy mới, giải nén mã nguồn rồi chạy `bash setup.sh`. Cần Linux, trình liên kết C, git, curl và Python có venv. Đã thử với Python 3.14.4, Rust 1.100.1, Shapely 2.2.0. Bước này cần mạng để lấy mã và thư viện. Script dựng từ `sparrow.patch` và `Cargo.lock`, giữ mã gốc và giấy phép MIT. Không ghi đè checkout đang tồn tại. Nếu sửa Rust, dựng lại bằng lệnh sau.

```bash
source env.sh
cargo build --manifest-path sparrow/Cargo.toml --release --locked -p sparrow --bin block
```

## Các cấu hình

| Cờ | Đặc trưng hình học và đặt sát biên | Lịch chạy |
|---|---|---|
| `--mode A` | Tắt | Tuần tự, bản cũ dựng lại |
| `--mode B` | Bật | Tuần tự |
| `--mode C` | Tắt | Song song |
| `--mode D` | Bật | Song song |

Dùng A để quay về mốc đối chứng. Dùng B để tắt xử lý song song hoặc C để tắt khởi tạo theo hình học. Cả bốn dùng cùng file thực thi. Không có bản `nest2min.py` gốc để so sánh từng dòng hay bảo đảm tái lập kết quả lịch sử.

- `--workers 3` giới hạn số tiến trình block đồng thời, tối đa ba. Có một CPU thì chạy tuần tự. Đọc CPU affinity và giới hạn cgroup v2. Mỗi block có một worker tách mảnh, Rayon đặt một luồng cho nhóm mặc định. Điều phối Python và các luồng phụ có chi phí riêng.
- `--seed 2026` sinh seed 2027, 2028, 2029 theo kích thước block. Cùng seed vẫn có thể cho kết quả khác do thuật toán dựa trên thời gian.
- `--weights 0.23 0.25 0.06` lần lượt là thưởng tiếp xúc, phạt chiều dài tăng và phạt khe hẹp ở biên. Tắt hình học bằng A/C để tắt cả thay đổi thứ tự lẫn góc bổ sung.
- `--scale 1` dành 12/18/25 giây tìm kiếm, chia 80% khám phá và 20% nén sau khi khởi tạo. `--limit 120` giới hạn thời gian chung và dành thời gian cuối để ghép, kiểm tra và xuất. Tiến trình quá ngân sách block có thêm tối đa 3 giây cho khởi tạo và kết thúc, vẫn bị chặn bởi hạn chung.
- `--adaptive` bật dừng sớm theo chuỗi thất bại của Sparrow, ngưỡng 4 khi khám phá, hệ số 0,75 khi nén. Worker trống nhận ngay block còn chờ. Không bật trong phép đo chuẩn để giữ ngân sách so sánh. `--target N` ghi mốc đầu tiên lưu được ít nhất N bộ trong `hit_s`. Không truyền số bộ có sẵn vào thuật toán tìm vị trí.
- Thư mục đầu ra nên riêng cho mỗi lần chạy. `metrics.json` chứa cấu hình, thời gian, lựa chọn và tên thư mục từng block. Các thư mục con chứa đầu vào nội bộ, đặc trưng nếu bật, nhật ký độ dài, nghiệm đầu và nghiệm mới nhất. Tệp kết quả tốt nhất được thay thế nguyên tử sau kiểm tra.

## Tái lập benchmark

```bash
source env.sh
python3 bench.py work/standard --count 12 --lanes 4 --modes AD
python3 bench.py work/ablation --count 12 --lanes 4 --modes ABCD --scale .05
python3 bench.py work/train1000 --count 1000 --lanes 4 --modes AD --warm --scale .002
for name in standard ablation train1000; do python3 report.py work/$name; done
```

Dùng `--count 1000 --scale 1` để chạy đủ ngân sách trên toàn tập. Lượt đó tốn nhiều giờ. Có thể chạy lại đúng lệnh để tiếp tục sau gián đoạn. Chỉ các thư mục có `verified.json` mới được bỏ qua. Nếu thay mã nguồn hay máy đo, dùng thư mục kết quả mới. Bỏ `--lanes 4` khi muốn đo một file tại một thời điểm. `--warm` dùng lại tiến trình Python giữa các file và vẫn khởi chạy Rust riêng cho mỗi block.

`report.py` đọc lại JSON gốc và nghiệm cuối, đối chiếu số liệu rồi xuất CSV, JSON, PNG và SVG. `dashboard.py` xây trang HTML tự chứa từ các thư mục chuẩn dưới `results/`. Hình trên màn hình làm tròn tới 0,01 mm để giảm dung lượng. Bộ kiểm tra luôn đọc tọa độ đầy đủ. CSV ghi WA theo mm², thời gian theo giây, utilization từ 0 tới 1. JSON tổng hợp và báo cáo dùng m² và %.

## Mã thay đổi và cách hoạt động

| Tệp | Vai trò |
|---|---|
| `geometry.py` | Đọc đa giác, hình tròn, tính diện tích, chu vi, hộp bao, hộp xoay nhỏ nhất, bao lồi, tỷ lệ cạnh, độ lồi, chuỗi gần thẳng và hướng đặt. Kiểm tra độc lập trên hình gốc. |
| `sparrow/src/boundary.rs`, `lib.rs` | Đọc đặc trưng chia sẻ qua JSON và tính điểm ưu tiên mềm. |
| `sparrow/src/optimizer/lbf.rs` | Điều chỉnh thứ tự của LBF theo độ khó và cạnh thẳng, vẫn lấy diện tích bao lồi nhân đường kính làm gốc. |
| `sparrow/src/sample/search.rs` | Thử thêm các hướng và điểm sát bốn biên trong LBF. Vẫn giữ mẫu mặc định và xoay liên tục. |
| `sparrow/src/eval/lbf_evaluator.rs` | Chấm tiếp xúc, độ dài tăng thêm và khe khó dùng chỉ sau khi qua cả hai phép kiểm tra va chạm. |
| `sparrow/src/bin/block.rs` | Chạy một block, lưu mốc khả thi và xuất phép biến đổi về hệ tọa độ ban đầu. |
| `tiling.py` | Tính pitch, xét hai chiều tiếp giáp khi xen kẽ 180°, ghép thêm block đủ bộ ở đuôi và phân bổ lại set_id. |
| `solve.py` | Điều phối, giới hạn CPU, theo dõi thời gian, ghi nghiệm hợp lệ và xử lý lỗi từng worker. |
| `bench.py`, `report.py`, `dashboard.py`, `dashboard.html.in` | Chọn mẫu phân tầng, đo đối chứng, xác minh lại đầu ra, vẽ và xem từng cặp bố cục. |
| `test_project.py` | Kiểm thử hình học, bộ không đủ, lịch chạy, CPU đơn, timeout và lỗi worker. |

Khi tìm kiếm, jagua-rs nới mảnh và thu vùng chứa. Chương trình đặt khe nội bộ 1,08 mm, cộng bù vào chiều cao strip và đưa bố cục về góc trái dưới. Đa giác ngoại tiếp 48 cạnh chỉ dùng để tìm kiếm hình tròn. Kiểm tra cuối dùng tâm và bán kính thật. Đa giác xuất bằng phép quay và dời các đỉnh gốc, giữ thứ tự. Bộ kiểm tra khớp phép quay bằng số phức trên các đỉnh đã trừ trung bình, xét sai số 10⁻⁶ mm và tính khoảng cách trên bản khớp. Chỉ số không gian STRtree lọc cặp xa trước khi đo bằng GEOS.

Pitch dùng tìm kiếm nhị phân 14 bước, luôn giữ một khoảng dịch chuyển đã kiểm tra an toàn, với khe đệm 1,025 mm. Hình lõm có thể tạo nhiều khoảng dịch hợp lệ nên đây là heuristic. Ghép đuôi chọn tham lam trong các block hoàn chỉnh còn vừa, chưa tháo rời các mảnh để lấp mọi lỗ trống. Không có chứng minh tối ưu toàn cục.

## Nguồn và quy định

- [Sparrow 0.3.0](https://github.com/JeroenGar/sparrow/tree/6186a79ecc33ba74a4b559b74eb68910c830e073), Jeroen Gardeyn, KU Leuven, MIT. Xem `SPARROW-LICENSE`. jagua-rs được khóa ở 2.0.0.
- [Dữ liệu huấn luyện](https://github.com/miqua2308/ITHackathon/tree/74dc598ba24ae50e4b483cc6d452a932927db66c/train) lấy từ kho ghi trong đề. Không nhận dạng mã file để chọn nghiệm. Không truy cập mạng khi giải.
- Đây là thử nghiệm trước cuộc thi. Theo Điều 9–10 của bản thể lệ được cung cấp, đội cần phân biệt mã có sẵn với phần tự viết trong thời gian thi, tuân thủ điều kiện công khai trước khai mạc cho mã có sẵn của đội và khai báo việc dùng AI. Mã thử nghiệm do Codex hỗ trợ xây dựng, kiểm tra và lập báo cáo. Chưa công khai hay nộp bất cứ tệp nào.

## Bổ sung về kết quả

Chạy `python3 dashboard.py` và `python3 summary.py` từ thư mục gốc sau khi chạy `report.py` cho cả ba thư mục dưới `results`. Mở `results/compare.html` trực tiếp trên Chrome hoặc Firefox. Trang hoạt động ngoại tuyến, hiển thị từng cặp số liệu và vẽ sơ đồ cắt của 12 file chuẩn từ tọa độ JSON. Trong lượt 1.000 file có thanh trượt để di chuyển giữa các đoạn của đồ thị.

Để đối chiếu thêm bằng trình kiểm tra từ dự án Giác Đủ Bộ trước đây, có thể đặt PYTHONPATH tới thư mục có gói `giac_du_bo` và chạy `python3 crosscheck.py`. Bước tùy chọn này cần mã kiểm tra cũ của nhóm. `geometry.py` và các lệnh benchmark chạy độc lập với gói đó. `package.sh` đóng gói mã nguồn và bảng kết quả, gồm các nghiệm chuẩn. Thư mục tại máy lưu thêm toàn bộ JSON, dữ liệu trung gian và log. Bản ZIP không chứa môi trường cài đặt, mã của dự án cũ hay 1.000 file gốc.

## Kiểm tra sau phép đo

Bộ xác minh cuối đã loại một ứng viên xen kẽ bị chồng lấn ở A trong lượt rút ngắn. Mã giao hiện có thêm bước kiểm tra hai hướng tại cùng pitch. Dữ liệu kiểm thử hồi quy nằm trong `fixtures/block-231.json`. `python3 replay.py` lấy lại các block trong thư mục kết quả đầy đủ trên máy và kiểm tra số bộ sau khi ghép lại. Thời gian gốc giữ nguyên. Để tái hiện logic ghép lúc đo, dùng `patch -R -p1 < junction.patch` trong một bản sao và `patch -p1 < junction.patch` để bật lại bước kiểm tra. Thử nghiệm hồi quy mới yêu cầu bản đã sửa.
