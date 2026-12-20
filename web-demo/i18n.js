"use strict";

(() => {
  const pairs = `
Sparrow — Fabric nesting for complete sets|Sparrow — Giác sơ đồ đủ bộ
Skip to content|Đến nội dung chính
Sparrow overview|Tổng quan Sparrow
Menu|Menu
Main navigation|Điều hướng chính
Overview|Tổng quan
Playground|Thử nghiệm
Algorithm|Thuật toán
Benchmark|Benchmark
Launch Playground|Mở khu thử nghiệm
Less waste.|Ít vải thừa hơn.
More possibilities.|Nhiều bộ hơn.
Sparrow fits more complete garment sets onto a single sheet of fabric.|Sparrow tối ưu sơ đồ cắt để xếp được nhiều bộ sản phẩm hoàn chỉnh hơn trên cùng một tấm vải.
Explore the algorithm|Khám phá thuật toán
← 6,000 MM →|← 6.000 MM →
1,500 MM HIGH|RỘNG 1.500 MM
Complete sets|Số bộ hoàn chỉnh
Fabric used|Tỷ lệ dùng vải
Waste area|Diện tích vải thừa
Optimization Playground|Khu thử nghiệm xếp vải
Run setup|Thiết lập
Hide settings|Ẩn thiết lập
Show settings|Hiện thiết lập
Strategy|Phương án
F · Rust scheduler|F · Điều phối bằng Rust
E · Adaptive baseline|E · Mốc đối chứng thích nghi
Placements JSON|JSON vị trí xếp
Start optimization|Bắt đầu tối ưu
FABRIC VIEW|KHUNG XEM VẢI
Fabric layout|Sơ đồ xếp vải
Loading sample|Đang nạp mẫu
Fabric view controls|Điều khiển khung xem
Color|Tô màu
Complete set|Bộ hoàn chỉnh
Zoom out|Thu nhỏ
Zoom in|Phóng to
Origin: bottom left|Gốc tọa độ ở góc trái dưới
Recorded time|Thời gian trong bản ghi
Piece inspector and exports|Chi tiết mảnh và xuất tệp
Select a piece|Chọn mảnh
Choose a placement|Chọn vị trí xếp
Selection|Lựa chọn
Algorithm pipeline|Quy trình thuật toán
From pieces to production.|Từ mảnh rập đến sơ đồ cắt.
Five stages explain how Sparrow assembles complete sets. The diagrams are illustrative.|Năm bước xếp đủ bộ của Sparrow, kèm sơ đồ minh họa.
carousel|Băng chuyền
Algorithm stages|Các bước thuật toán
Previous stage|Bước trước
Choose stage|Chọn bước
Next stage|Bước tiếp theo
Play|Phát
Pause|Tạm dừng
Close stage details|Đóng chi tiết bước
Benchmark results|Kết quả benchmark
What changed on fabric.|Hai phương án, cùng một tấm vải.
Matched E and F runs on 12 inputs. Seed 2026, three logical CPUs per input, 90 s soft policy and 120 s hard limit.|So sánh E và F trên cùng 12 đầu vào, seed 2026 và 3 CPU logic mỗi lượt. Mốc mềm là 90 giây, giới hạn cứng là 120 giây.
Test case|Mẫu thử
Both strategies|Cả hai phương án
Validation|Kiểm định
All recorded runs|Tất cả lượt đã lưu
Locally checked|Đã kiểm định cục bộ
Independent local checker|Đã qua bộ kiểm định độc lập
Source CSV ↓|Tải CSV gốc ↓
Recorded waste over time|Vải thừa theo thời gian
Step chart of recorded waste area over time|Biểu đồ bậc thang về diện tích vải thừa theo thời gian
WA-time PNG ↓|Tải biểu đồ PNG ↓
Utilization distribution|Phân bố tỷ lệ dùng vải
Each dot is one final layout. Axis spans the full 0–100% range.|Mỗi điểm là một sơ đồ cuối. Trục hiển thị toàn khoảng 0–100%.
Per-case utilization distribution|Phân bố tỷ lệ dùng vải theo mẫu
Sortable benchmark results|Kết quả đối chứng có thể sắp xếp
Matched benchmark results|Kết quả đối chứng trên cùng các mẫu
Case|Mẫu
Sets|Số bộ
Waste (m²)|Vải thừa (m²)
Utilization|Tỷ lệ dùng vải
Runtime (s)|Thời gian (giây)
Validation labels refer to project checkers. Official competition scores are unavailable. See the|Trạng thái dựa trên bộ kiểm định của dự án. Chưa có điểm thi chính thức. Xem
recorded methodology|phương pháp đo
Technical notes|Ghi chú kỹ thuật
IT Hackathon 2026 · 2D nesting|IT Hackathon 2026 · Tối ưu sơ đồ cắt 2D
Language|Ngôn ngữ
English|English
Tiếng Việt|Tiếng Việt
Fabric|Tấm vải
Cutting gap rule|Khe cắt yêu cầu
Required pieces / set|Số mảnh mỗi bộ
Mode|Chế độ
Seed / workers|Seed / số luồng
Unavailable|Không có dữ liệu
Soft / hard|Mốc mềm / giới hạn cứng
Piece ID|Mã mảnh
Set ID|Mã bộ
Original area|Diện tích gốc
Center|Tâm
Vertices|Số đỉnh
Fabric utilization|Tỷ lệ dùng vải
Theoretical area bound|Cận trên theo diện tích
Gap to area bound|Số bộ còn cách cận trên
Elapsed runtime|Thời gian chạy
Set {id} · {piece}|Bộ {id} · {piece}
Piece {piece}, set {id}|Mảnh {piece}, bộ {id}
{zoom}× zoom · {width} mm fabric width|Thu phóng {zoom}× · khổ vải {width} mm
Recorded time (s)|Thời gian ghi nhận (giây)
Waste area (m²)|Diện tích vải thừa (m²)
E · Baseline|E · Đối chứng
No recorded runs match the filters.|Không có lượt nào khớp bộ lọc.
No matching results.|Không có kết quả phù hợp.
Total waste|Tổng vải thừa
sets|bộ
Average runtime|Thời gian chạy trung bình
Average utilization|Tỷ lệ dùng vải trung bình
Best saved counts across {cases} {units}. Final counts carry forward after each run ends.|Số bộ tốt nhất đã lưu trên {cases} mẫu. Khi một lượt kết thúc, biểu đồ giữ số bộ cuối của lượt đó.
input|mẫu
inputs|mẫu
Local + independent|Cục bộ và độc lập
All 12 tests|Tất cả 12 mẫu
Input analysis|Phân tích đầu vào
Measure the original shapes and estimate how many complete sets the fabric could hold.|Đo diện tích mảnh gốc và ước tính số bộ tối đa theo diện tích vải.
Sparrow reads the fabric dimensions, polygon vertices, true circles and required quantities. It computes the area of one complete set and the theoretical area bound. Irregular edges and the cutting gap can make that bound unattainable.|Sparrow đọc kích thước vải, đỉnh đa giác, bán kính hình tròn và số lượng từng mảnh. Từ đó tính diện tích một bộ và cận trên lý thuyết. Biên không đều và khe cắt có thể khiến số bộ thực tế thấp hơn cận trên.
Fabric dimensions and piece quantities|Kích thước vải và số lượng từng mảnh
Set area and candidate block sizes|Diện tích mỗi bộ và các kích thước khối cần thử
Sparrow block search|Tìm khối bằng Sparrow
Search for compact, feasible arrangements of a few complete sets.|Tìm cách xếp gọn một số bộ hoàn chỉnh theo các ràng buộc.
Candidate blocks start from initial placements, then use Guided Local Search and compression to reduce width while resolving overlaps. The recorded scheduler can restart or change the size of a block within its time budget.|Từ sơ đồ ban đầu, Sparrow dùng tìm kiếm cục bộ có hướng dẫn (GLS) và nén để thu hẹp khối, đồng thời xử lý chồng lấn. Bộ điều phối trong bản ghi có thể chạy lại hoặc đổi kích thước khối trong thời gian cho phép.
Candidate sizes and shapes|Kích thước khối cần thử và hình dạng các mảnh
Feasible compressed blocks|Các khối đã nén, thỏa ràng buộc
Block combination|Ghép và lặp khối
Repeat and combine blocks using the pitch between neighboring layouts.|Tính khoảng dịch giữa các khối liền kề để lặp và ghép khối.
The geometry service compares useful blocks and calculates separation. Compatible blocks can repeat or alternate with 180° rotation to tuck irregular edges together. The best combination depends on the available candidates and leftover length.|Bộ xử lý hình học so sánh các khối và tính khoảng cách an toàn. Các khối phù hợp có thể lặp cùng hướng hoặc xoay xen kẽ 180° để tận dụng cạnh không đều. Cách ghép phụ thuộc vào các khối tìm được và chiều dài vải còn lại.
Validated blocks and compatible orientations|Khối đã kiểm định và hướng ghép phù hợp
Repeated or mixed layout|Sơ đồ lặp khối hoặc ghép nhiều loại khối
Tail packing|Xếp phần vải dư
Try to fit another complete set into the remaining fabric.|Thử xếp thêm một bộ hoàn chỉnh vào phần vải còn lại.
The tail phase searches the remaining space while preserving the boundary and cutting gap. It keeps the previous best layout whenever the additional set cannot be completed.|Bước này tìm chỗ trong phần vải dư, đồng thời giữ đúng biên và khe cắt. Nếu không thể xếp đủ mảnh của bộ tiếp theo, Sparrow giữ sơ đồ tốt nhất đã có.
Current arrangement and residual space|Sơ đồ hiện tại và phần vải dư
A valid improvement or the retained layout|Sơ đồ cải thiện hợp lệ hoặc sơ đồ tốt nhất đã có
Validation and output|Kiểm định và xuất kết quả
Check every complete set and export coordinates in the submission format.|Kiểm tra đủ bộ và xuất tọa độ theo định dạng nộp bài.
The project checker verifies quantities, rigid transformations, limits of the fabric and the minimum Euclidean gap. Validated coordinates are written as polygons or circle centers. Official competition judging is separate from local checks.|Bộ kiểm định của dự án kiểm tra số lượng mảnh, phép biến đổi cứng, biên vải và khe hở Euclid tối thiểu. Kết quả ghi tọa độ đỉnh đa giác hoặc tâm hình tròn. Ban tổ chức chấm bằng quy trình riêng.
All placed pieces and original input|Các mảnh đã xếp và dữ liệu đầu vào gốc
Placements JSON and validation provenance|JSON vị trí xếp và nguồn kiểm định
{index} of {total} · {title}|Bước {index}/{total} · {title}
Stage {index} of {total}: {title}|Bước {index}/{total}: {title}
Stage {index}|Bước {index}
VIEW|XEM
DRAG|KÉO
Input|Đầu vào
Output|Đầu ra
{label} is not valid JSON.|{label} không đúng định dạng JSON.
Input requires finite positive L and W in millimeters.|Chiều dài L và chiều rộng W phải là số hữu hạn lớn hơn 0, tính bằng mm.
Input requires a nonempty pieces array.|Đầu vào phải có mảng pieces chứa ít nhất một mảnh.
Input piece {index}|Mảnh đầu vào thứ {index}
{label} needs a unique piece ID.|{label} phải có mã mảnh duy nhất.
{label} needs a positive integer quantity.|{label} phải có số lượng là số nguyên dương.
{label} needs either radius or vertices.|{label} cần bán kính radius hoặc danh sách đỉnh vertices.
{label} has an invalid radius or polygon coordinate.|{label} có bán kính hoặc tọa độ đa giác không hợp lệ.
{label} has zero or non-finite area.|{label} có diện tích bằng 0 hoặc không hữu hạn.
The complete-set area is outside the supported numeric range.|Diện tích một bộ vượt phạm vi số được hỗ trợ.
Placements|Vị trí xếp
Placements JSON needs a placements array.|Tệp JSON vị trí xếp phải có mảng placements.
Placement {index}|Vị trí xếp thứ {index}
{label} needs an integer set_id.|{label} phải có mã bộ set_id là số nguyên.
{label} references an unknown piece_id.|{label} tham chiếu mã mảnh piece_id không có trong đầu vào.
{label} needs the original vertex count or a finite circle center.|{label} phải giữ nguyên số đỉnh hoặc có tọa độ tâm hình tròn hữu hạn.
Unverified|Chưa kiểm định
Invalid · reported|Không hợp lệ theo tệp kiểm định
Time-limit violation · reported|Vượt giới hạn theo tệp thời gian
PNG export is unavailable in this browser.|Trình duyệt này không hỗ trợ xuất PNG.
restart|Khởi chạy lại
compress|Nén
finish|Kết thúc
repeat|Lặp khối
mixed|Ghép nhiều loại khối
tail|Xếp phần vải dư
budget|Ngân sách thời gian
soft|Đạt mốc mềm
defer|Hoãn lượt
FT LIVE RUN|FT CHẠY TRỰC TIẾP
Ready for a live run|Sẵn sàng chạy
Fabric layout from the current live run|Sơ đồ xếp từ lượt chạy hiện tại
Run the optimizer.|Chạy tối ưu sơ đồ.
Choose an input file and run FT directly on this machine.|Chọn tệp đầu vào và chạy FT trực tiếp trên máy.
Choose a sample source|Chọn nguồn mẫu
Input samples|Mẫu đầu vào
Training samples|Mẫu Train
No sample selected|Chưa chọn mẫu
Ready|Sẵn sàng
Running|Đang chạy
Completed|Đã hoàn tất
Run failed|Lượt chạy thất bại
Select a sample to start a live run.|Chọn mẫu để bắt đầu chạy.
Optimizing with FT|Đang tối ưu bằng FT
Searching K1, K2 and K3 before assembling the final layout.|Đang tìm khối K1, K2 và K3 trước khi ghép sơ đồ cuối.
Fabric layout. Use plus or minus to zoom. Pan within the fabric only when zoomed in.|Sơ đồ vải. Dùng nút cộng hoặc trừ để thu phóng. Chỉ kéo trong phạm vi tấm vải khi đã phóng to.
Best blocks from this run|Các khối tốt nhất trong lượt này
Each color represents one complete set. The outlined label marks the block selected by FT.|Mỗi màu tương ứng với một bộ hoàn chỉnh. Nhãn viền cam đánh dấu khối được FT chọn.
Inspect a complete set|Xem từng bộ hoàn chỉnh
Choose a sample|Chọn mẫu
Close sample selector|Đóng hộp chọn mẫu
Search filenames|Tìm theo tên tệp
An FT run is already in progress.|Đang có một lượt FT chạy.
This sample is unavailable.|Không tìm thấy mẫu này.
The live request was rejected.|Máy chủ từ chối yêu cầu.
The FT run failed.|Lượt chạy FT thất bại.
The FT run exceeded its time budget.|Lượt FT vượt quá thời gian cho phép.
The FT result could not be verified.|Không thể xác nhận kết quả FT.
Launch Sparrow with python3 main_web.py to run FT.|Hãy mở Sparrow bằng python3 main_web.py để chạy FT.
Could not connect to the Sparrow server.|Không kết nối được với máy chủ Sparrow.
The live request failed.|Yêu cầu chạy thất bại.
Live FT result|Kết quả FT trực tiếp
FT · K1–K3|FT · K1–K3
{width} mm wide|Rộng {width} mm
Output file: {path}|Tệp kết quả: {path}
Selected by FT|FT đã chọn
No feasible block was returned.|Không có khối hợp lệ.
Block K{count} with {count} complete sets|Khối K{count} gồm {count} bộ hoàn chỉnh
Length × height|Dài × rộng sử dụng
Length / set|Chiều dài mỗi bộ
All complete sets|Tất cả các bộ
Set {id}|Bộ {id}
Pieces in set|Số mảnh trong bộ
Choose an input sample|Chọn mẫu đầu vào
Choose a training sample|Chọn mẫu từ Train
Loading sample list…|Đang tải danh sách mẫu…
{count} files|{count} tệp
No matching files.|Không có tệp phù hợp.
Sample loaded. Start FT when ready.|Đã nạp mẫu. Bấm bắt đầu để chạy FT.
FT finished. The output file contains this run’s checked layout.|FT đã hoàn tất. Tệp kết quả chứa sơ đồ qua kiểm định của lượt này.
FT is running. The timer tracks this live run.|FT đang chạy. Đồng hồ hiển thị thời gian thực.
`;
  const vietnamese = new Map(pairs.trim().split("\n").map(line => line.split("|")));
  const storageKey = "sparrow-language";
  let language = "en";
  try {
    if (localStorage.getItem(storageKey) === "vi") language = "vi";
  } catch { /* The selector also works when file storage is blocked. */ }

  const t = (key, values = {}) => (language === "vi" ? vietnamese.get(key) || key : key)
    .replace(/\{(\w+)\}/g, (token, name) => {
      if (!Object.hasOwn(values, name)) return token;
      const value = values[name];
      return typeof value === "function" ? value() : value;
    });
  const localizedText = [];
  const localizedAttributes = [];
  const walker = document.createTreeWalker(document.documentElement, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const key = node.data.trim();
    if (vietnamese.has(key)) localizedText.push([node, node.data, key]);
  }
  for (const node of document.querySelectorAll("[aria-label], [aria-roledescription]")) {
    for (const name of ["aria-label", "aria-roledescription"]) {
      const key = node.getAttribute(name);
      if (vietnamese.has(key)) localizedAttributes.push([node, name, key]);
    }
  }
  const selector = document.getElementById("language");
  function apply() {
    document.documentElement.lang = language;
    selector.value = language;
    for (const [node, original, key] of localizedText) node.data = original.replace(key, t(key));
    for (const [node, name, key] of localizedAttributes) node.setAttribute(name, t(key));
  }
  selector.addEventListener("change", () => {
    language = selector.value === "vi" ? "vi" : "en";
    try { localStorage.setItem(storageKey, language); } catch { /* Optional persistence. */ }
    apply();
    document.dispatchEvent(new Event("sparrow:language"));
  });
  function error(key, values) {
    return Object.assign(new Error(t(key, values)), { translation: [key, values] });
  }
  window.SparrowI18n = { t, error, locale: () => language === "vi" ? "vi-VN" : "en" };
  apply();
})();
