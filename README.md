# Housing Affordability for Fresh Graduates in Hanoi

Module **Data Quality & Integration — Member 3**: chuẩn hóa housing/salary, ghép detail, kiểm tra chất lượng và xuất dataset bàn giao theo mục 7.3 của file phân công. Python >=3.11, chỉ dùng standard library, chạy offline.

## Chạy

Từ thư mục repository:

```powershell
python -X utf8 -B -m unittest tests.test_parsers tests.test_cleaning tests.test_pipeline tests.test_duplicate_groups -v
python -X utf8 -B -m src.preprocessing.run_pipeline
python -X utf8 -B -m src.preprocessing.validate_data
```

Pipeline kiểm tra SHA256 snapshot và dừng nếu raw bị thay đổi. Không chỉnh raw bằng Excel hoặc thay line ending. `.gitattributes` giữ nguyên byte CSV khi checkout Windows. Module Member 3 không cần cài thư viện ngoài Python. Lệnh kiểm thử toàn repo `python -X utf8 -B -m unittest discover -s tests -t . -v` còn cần dependency của các nhánh collection/legacy jobs; hai browser tests là opt-in và cần Chrome.

## Các file bàn giao

```text
config/quality_policy.json       # Quy tắc xử lý có phiên bản
config/qa_findings.json          # Bằng chứng QA theo ID, ràng buộc snapshot hash
data/raw/                       # 3 snapshot CSV và input_manifest.json
data/processed/
  housing_clean.csv
  salary_clean.csv
  dataset_manifest.json         # Phiên bản, hash, schema và nguồn của bộ bàn giao
src/preprocessing/
  clean_housing.py               # Chuẩn hóa và ghép detail housing
  clean_salary.py                # Chuẩn hóa và chọn salary
  validate_data.py               # Validation độc lập trên CSV đã ghi
  run_pipeline.py                # Chạy toàn bộ module
  common.py, parsers.py          # I/O, provenance, duplicate, domain parsing
  source_job_parsers.py          # Parser jobs tái sử dụng có khai báo nguồn
  reporting.py, schema.py        # Sinh báo cáo QA và dictionary
  qa_findings.py                # Áp dụng QA hold/annotate, không sửa raw
  release.py                    # Khóa phiên bản và kiểm tra manifest bàn giao
tests/                          # Domain và pipeline regression tests
data_dictionary.md              # Định nghĩa đầy đủ các cột
requirements.txt                # Dependency collection; Member 3 dùng standard library
```

`reports/` chứa báo cáo QA tự sinh được bỏ qua khi push Git; báo cáo EDA và tài liệu collection được giữ lại. Trong đó có `data_quality.md`, `quality_report.json`, `handoff.md`, `quality_by_reason.csv`, `quality_by_region.csv`, `qa_application_log.csv`, `manual_qa_queue.csv`, dictionary tự sinh và `audit/`. Bảng `*_annotated.csv` giữ mọi dòng input, bảng `*_withheld.csv` giữ dòng không được chọn; chúng ở `reports/audit/` và có thể tái tạo bằng pipeline. Không có dòng bị loại mà thiếu lý do.

## D3 — phiên bản bàn giao

Bản hiện tại: **`dq-release-2026-12-03-v1`**, schema `dq-integration-v2`, rules `dq-d2-v1`, grouping `housing-connected-v1`. Hai clean CSV đi cùng `data/processed/dataset_manifest.json` và dictionary gốc. Manifest lưu hash từng CSV, số dòng/cột, hash raw, code/policy/QA và trạng thái bằng chứng; không chứa đường dẫn cá nhân hoặc thời gian chạy làm thay đổi kết quả.

Chạy pipeline bình thường sẽ tái tạo reports và tự đồng bộ dictionary gốc. Validation độc lập kiểm tra dữ liệu, mã nhóm, manifest, hash báo cáo hỗ trợ, code/policy/QA hiện tại và raw. Một output bị hỏng có thể được tái tạo từ cùng input. Khi đã có manifest với cùng `dataset_version`, thay raw, code, policy hoặc QA sẽ bị dừng **trước khi ghi đầu ra**; tăng `dataset_version` có kiểm soát trước khi dựng bản mới. Không sửa hash để che việc thay dữ liệu. Chốt hash/version trước khi M4/M5/M6 nhận; các thành viên cần ghi cùng phiên bản khi chạy lại module của họ.

Trong quality report, missing là ô trống/None, còn literal `unknown` được thống kê riêng. Tỷ lệ theo trạng thái dùng mẫu số raw; excluded là kết quả policy, không đồng nghĩa mọi tin đều sai. Housing có bảng theo district và lý do; salary có bảng theo source và phạm vi địa điểm (confirmed Hanoi/outside/unknown). Nhật ký QA chỉ ghi finding thật sự áp dụng, không coi queue pending là đã kiểm chứng. Bản này đạt bàn giao kỹ thuật với các giới hạn QA đã công bố; xác nhận M4/M5/M6 đã dùng đúng bản vẫn cần người nhận thực hiện.

## Chính sách dữ liệu

**Housing:** parse lại VND/m²/phòng, chuẩn hóa cách viết địa danh; ghép 46 detail bằng listing_id, kiểm tra ID/cardinality; không ghi đè giá thẻ khi detail mâu thuẫn. Thiếu giá chuyển excluded. Giá “từ”, giá mơ hồ, nghi nhiều căn, nghi trùng và mâu thuẫn title/card/detail chuyển review. Missing đặc trưng giữ thiếu. Ngưỡng QA: giá/m² ngoài [10,500] triệu, diện tích >500 m², chênh giá >1%, diện tích hoặc đơn giá tiêu đề >2%; đây là cảnh báo cần kiểm tra, không phải kết luận tin sai.

**Quy tắc giá D1 (tiếp tục áp dụng trong D2):** nhận diện `từ 58tr/m2`, `7xtr/m2`, `6,x tỷ`; không đoán chữ số ẩn. Phân biệt một tổng giá cộng (`7 tỷ 650 tr`, `2ty681tr`) với nhiều giá của nhiều căn; tách tổng giá khỏi đơn giá/m², trả trước, giảm giá và tiền thuê. Giá dấu phẩy (`5,650 tỷ`) dùng quy ước số housing. Dấu chấm ba số lẻ có nhiều cách hiểu chỉ hết cảnh báo khi đối chiếu được card; không mặc định lấy giá thấp hơn. Số phòng `2PN+1` vẫn review; `1PN + 2,5 tỷ` không bị coi là số phòng linh hoạt.

Cờ multi-unit/starting do crawler gắn chỉ được hạ khi tiêu đề có một tổng giá rõ, phù hợp card và không còn dấu hiệu multi-unit tương ứng. Các mâu thuẫn khác vẫn xét độc lập. Cờ raw được giữ trong `quality_flags_raw`, lần hạ cờ có `upstream_*_reclassified`. `title_unit_price_mentioned`, `title_down_payment_mentioned`, `title_discount_mentioned`, `title_rent_mentioned` chỉ mô tả ngữ cảnh; không chứng nhận nhãn giá. `sale_price_unconfirmed`, `ambiguous_title_price` và `title_card_unit_price_mismatch` là lý do review.

**D2 — rules `dq-d2-v1`, grouping `housing-connected-v1`, schema vẫn `dq-integration-v2`:** dùng cột `duplicate_group_id` hiện có làm mã nhóm chia tập cho M5, không thêm cột `ml_split_group_id` trùng nghĩa. Housing bắt buộc có tiêu đề chuẩn hóa, district, ward và diện tích dạng số; bedrooms là bằng chứng bổ trợ. Diện tích 62 và 62.0 được coi bằng nhau. Thiếu bedrooms không làm bỏ qua signature. Không nhóm theo giá/diện tích/số phòng đơn thuần, không suy ra địa chỉ hoặc đổi địa giới.

Các liên kết cùng source+ID, cùng URL chuẩn và signature tương thích được hợp thành nhóm liên thông, không ghi đè nhóm trước bằng nhóm sau. Khi một signature có nhiều số phòng đã biết mâu thuẫn, gắn `duplicate_signature_ambiguous`, giữ review và chỉ nối trong từng nhóm số phòng tương thích; tin thiếu phòng không được làm cầu nối giữa 2PN và 3PN. ID/URL vẫn là liên kết danh tính mạnh; mâu thuẫn thuộc tính trong nhóm này thêm `duplicate_group_attribute_conflict` và review. Chỉ bản ghi lặp hoàn toàn mới có thể bị loại tự động; nghi cùng căn không bị tự gộp/xóa hoặc chọn giá thấp hơn.

Mã nhóm được dựng từ các source+ID thành viên đã sắp thứ tự, độc lập thứ tự dòng và tái lập trên cùng snapshot. Khi membership thay đổi ở phiên bản dữ liệu mới, mã nhóm có thể đổi. Xây nhóm trên toàn raw (kể cả review/excluded), sau đó mới chọn clean; M5 dùng nguyên mã đã bàn giao, không tính lại từ subset. Mã nhóm là bằng chứng nghi trùng, không phải ID căn hộ vật lý.

**Hợp đồng bàn giao M5:** đọc `duplicate_group_id` từ `housing_clean.csv`, chỉ dùng làm group khi chia train/validation/test hoặc CV, không làm feature. Các tập/fold không được giao ID hoặc mã nhóm. Lưu hash dataset, grouping/rules version, seed và danh sách ID/group của từng tập. Validation CSV kiểm tra không tách cùng ID/URL/signature tương thích, không gộp các dòng không có đường liên kết bằng chứng và không cho nhóm nghi trùng hoặc signature mâu thuẫn lọt vào accepted theo policy hiện tại.

**Bằng chứng H1:** `config/qa_findings.json` là input phiên bản hóa, không phải report tự sinh. File lưu SHA256 tài liệu H1, trang dẫn chứng, ID, ngày quan sát, trạng thái provisional, action và lý do; được ràng buộc với hash cả ba raw CSV. Hiện áp dụng 1 hold cho `46502081` và 2 ghi chú thời gian/mâu thuẫn cho `46504576`, `46475433`. Không coi là đã áp dụng toàn bộ 66 mẫu H1; không xác minh lại trực tuyến. Giá/diện tích tháng 12 không ghi đè snapshot tháng 11.

Khi nhận thêm QA của M1/M2, bổ sung finding có bằng chứng vào đúng snapshot và tăng version. Các action hỗ trợ là `hold`/`annotate`, không cho tự chuyển accepted hoặc cung cấp numeric override. Housing hold chuyển review; salary hold chỉ thêm `needs_review`/`review_flags`, tuân thủ hai tiêu chí giữ/loại v2. Pipeline từ chối ID không có trong raw, sai snapshot, thiếu bằng chứng hoặc lặp finding ID. Với snapshot mới, cập nhật manifest và QA input có kiểm soát; không tái sử dụng quyết định cũ theo ID đơn thuần.

**Salary v2:** chỉ loại tin xác định ngoài Hà Nội (`is_hanoi=false`) hoặc không có nhãn lương số (`has_salary_label=false`). Giữ mọi kinh nghiệm; `is_entry_level`/`is_initial_year_reference` chỉ là nhãn tham chiếu 0–12 tháng. Địa điểm chưa rõ được giữ kèm cờ và không tự coi là Hà Nội. “Thỏa thuận”, “Không lương” hoặc trống không có số tiền bị loại; nhãn bằng 0, ngoại tệ, giờ/ngày, chuỗi có tiền chưa parse được, duplicate và cảnh báo chức danh đều được giữ với `needs_review`/`review_flags`.

`salary_min/max` theo tiền tệ và kỳ nguồn. Các cột `*_vnd_month` chỉ có số khi đủ cơ sở chuẩn hóa; không tự đặt tỷ giá hoặc số giờ làm việc. Kỳ tháng thiếu trên nguồn được giả định theo config và đánh dấu. Midpoint chỉ có khi đủ hai cận, không phải lương thực nhận. Không cộng/trung bình tiền khác đơn vị trực tiếp. Industry/base/total/net/gross chưa có bằng chứng được giữ unknown. Địa danh theo nhãn nguồn, không chuyển địa giới.

`status=accepted` nghĩa là đạt policy của từng nhánh, không chứng nhận sự thật hoặc đại diện thị trường. Raw có 15.723 housing, 46 detail và 17.131 jobs. Sau D2: 11.051 housing accepted, 2.689 review, 1.983 excluded; salary giữ nguyên 5.873 tin. Có 292 nhóm nghi cùng căn với 686 dòng; 1 signature mâu thuẫn số phòng gồm 2 dòng được giữ review. Trong salary giữ lại, 5.561 tin có Hà Nội rõ và 312 tin chưa rõ địa điểm. Manifest ghi tình trạng thiếu nguồn tại thời điểm snapshot đầu vào; báo cáo nguồn vay M2 đã được bàn giao riêng nhưng chưa có bảng vay/thuê nhà/giả định tài chính được tích hợp vào hai CSV của module này.

Queue 50 dòng mỗi nhánh vẫn cần người thu thập xác minh tại nguồn. Sao chép queue sang bản review riêng trước khi ghi kết quả vì pipeline tạo lại queue mỗi lượt. Test kiểm tra logic và tái lập không thay thế xác minh nguồn.

## Phương pháp và nguồn

Áp dụng L3: ETL/schema integration (trang 7–14), taxonomy chất lượng (42–46), missing/noisy/inconsistent (37–50), quy trình cleaning và kiểm tra mẫu (51), ngày/encoding (59). Hash, nullable logic, Decimal, cardinality và regression tests hiện thực hóa các nguyên tắc này. Không nối tùy ý từng tin nhà với từng tin việc làm.

Ba CSV được cung cấp trong hai ZIP nhánh feature-crawl-housing-data và feature-crawl-job-data; tên archive, entry và SHA256 nằm trong `data/raw/input_manifest.json`. Parser `source_job_parsers.py` tái sử dụng từ `src/preprocessing/job_parsers.py` của ZIP jobs, bản gốc SHA256 `95c61b6861722bc08a66dba5062b605d001d3455f8a709280e251a82ac8163e9`. Thay đổi: annotation 12 tháng/cận mở, xử lý khoảng rỗng và tùy chọn giữ nhãn lương 0. Policy salary v2 theo yêu cầu người dùng thay bộ lọc kinh nghiệm trước đó. Code khác của module không phụ thuộc crawler.

Raw ZIP dùng LF trong khi hash jobs ở báo cáo crawl gốc dùng CRLF; manifest lưu hash trực tiếp của file thực nhận. Không sửa raw để khớp hash cũ. Dictionary đầy đủ được giữ ở gốc; khi thay schema, cập nhật từ `reports/data_dictionary.md` sau khi chạy pipeline.

## EDA & Visualization — Member 4

Phân tích giá rao bán căn hộ và mức lương quảng cáo Entry-level/Fresher theo mục 7.4 của tài liệu phân công. Sử dụng release `dq-release-2026-12-03-v1`, schema `dq-integration-v2`; không sửa dữ liệu hay policy preprocessing.

### Chạy EDA

Từ thư mục repository, với Python >=3.11 (đã kiểm thử trên Python 3.13.5):

```bash
python -m pip install -r requirements.txt
python -X utf8 -B -m src.preprocessing.run_pipeline
python -X utf8 -B -m src.preprocessing.validate_data
python -X utf8 -c "from nbclient.cli import main; main()" --inplace --timeout=180 notebooks/housing_eda.ipynb notebooks/salary_eda.ipynb
```

Hoặc mở từng notebook trong Jupyter/VS Code và chọn Restart Kernel & Run All. Không cần crawl lại. Chạy pipeline để tái tạo audit/QA report theo manifest trước khi chạy EDA; các file audit không commit. Lệnh Python `-X utf8` tránh lỗi đọc notebook trên Windows. Notebook tự xác định thư mục gốc, tạo thư mục biểu đồ và lưu PNG 220 dpi. Các notebook bàn giao đã có output thực thi.

### Sản phẩm EDA

```text
notebooks/
  housing_eda.ipynb
  salary_eda.ipynb
results/figures/
  housing_price_distribution.png
  housing_district_prices.png
  housing_area_rooms.png
  housing_price_segments.png
  housing_feature_analysis.png
  housing_selection_bias.png
  salary_sample_coverage.png
  salary_distribution.png
  salary_occupation_groups.png
reports/eda_findings.md          # 8 insights, selection bias, feature candidates, sample coverage
```

Housing dùng toàn bộ 11.051 tin accepted. Salary giới hạn tin xác định Hà Nội và khoảng yêu cầu kinh nghiệm giao với 0–12 tháng; tỷ lệ có nhãn lương được tính từ raw bằng parser của Member 3. Phân phối lương chính sử dụng 3.204 tin có hai cận VND/tháng dương. Chỉ một nguồn tuyển dụng (TopCV); `occupation_group` là nhóm nghề suy từ chức danh, không phải ngành doanh nghiệp. Không suy diễn lương thực nhận hoặc giá giao dịch.

Khi cập nhật dữ liệu, chạy lại notebook và cập nhật `reports/eda_findings.md` theo kết quả mới. Báo cáo hiện tại ghi hash dữ liệu sử dụng và liên kết tới từng biểu đồ. Giữ các file audit QA của Member 3 ngoài Git.

## Machine Learning & Evaluation — Member 5

See [README_ML.md](README_ML.md) for training, evaluation and inference instructions.

## Final Machine Learning Model

- Deployment model: LightGBM (M5-v2).
- Target: log-transformed apartment unit price.
- Original benchmark: Random Forest (M5-v1).
- Integration API: src.modeling_v2.predict.
- Model artifact: models/v2/lightgbm_model.txt.

See [README_ML_FINAL.md](README_ML_FINAL.md)
for reproduction, evaluation limitations and Member 6 integration.

## Simulation & App — Member 6

Ước tính sau bao lâu một người mới đi làm có khả năng mua một căn hộ ở Hà Nội bằng khoản vay
(đạt điều kiện trả nợ mô phỏng, không phải ngân hàng duyệt) hoặc mua thẳng, theo 3 kịch bản: thận trọng, cơ sở, lạc quan. Giá căn hộ lấy từ mô hình M5-v2
(`src.modeling_v2.predict`) hoặc do người dùng tự nhập. Người dùng tự chỉnh được giả định của
kịch bản cơ sở và so sánh các quận. Báo cáo phần M6 (trả lời RQ4, RQ5):
[reports/simulation_app.md](reports/simulation_app.md).

### Cài đặt và chạy app (Python 3.12)

Mô hình M5-v2 được tạo bằng Python 3.12.4 (`python_version` trong `models/v2/model_metadata.json`)
và cần đúng LightGBM 4.6.0. App và test đã chạy được với Python 3.12.9 trên Windows.

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-ml.txt -r requirements-ml-v2.txt -r requirements-app.txt
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe -m streamlit run app.py
```

WSL / Linux (bash):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-ml.txt \
  -r requirements-ml-v2.txt -r requirements-app.txt
python -m pip check
python -m streamlit run app.py
```

App mở ở http://localhost:8501, có 3 tab: lập kế hoạch mua nhà, khám phá dữ liệu (hình EDA của M4)
và mô hình & đánh giá (số liệu M5 đọc từ file). Ảnh chụp giao diện cũ để đối chiếu:
[trang mặc định](results/m6/m6_app_overview.png),
[giá nhập tay](results/m6/m6_app_manual_price.png),
[so sánh khu vực](results/m6/m6_app_districts.png),
[tab dữ liệu](results/m6/m6_app_data_tab.png), [tab mô hình](results/m6/m6_app_model_tab.png).

### Kiểm thử

```powershell
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_simulation*.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_mortgage.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_scenarios.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_dashboard.py" -v
```

Trên WSL/Linux (đã `source .venv/bin/activate`), chạy cùng lúc 4 file M6 và test của M5:

```bash
python -m unittest tests.test_simulation tests.test_mortgage tests.test_scenarios tests.test_dashboard tests.test_ml_v2 -v
```

Kết quả mong đợi: 127 test OK. Lệnh `unittest discover -s tests` không có `-p` sẽ chạy cả test thu
thập dữ liệu của các thành viên khác (cần thêm Playwright/trình duyệt); test nào bị skip thì
unittest ghi rõ lý do, không tính là đã chạy.

`test_dashboard.py` chạy thử app không cần trình duyệt: mô hình → 3 kịch bản → trang kết quả,
nhập giá tay, tự chỉnh giả định kịch bản cơ sở, so sánh khu vực, đổi cách trả trước, mua thẳng
khi tiết kiệm đủ (không cần vay), cảnh báo thâm hụt và các ô nhập mới (chi tiêu tăng, lãi tiết
kiệm, lệ phí), tab dữ liệu và tab mô hình, và khi mô hình lỗi thì app báo lỗi rồi chuyển sang ô
nhập giá tay.

### File chính

```text
src/simulation/financial_simulator.py  # Tiết kiệm đến khi đủ tiền mua thẳng
src/simulation/mortgage.py             # Trả trước, vay ngân hàng, DTI, lãi ưu đãi rồi thả nổi
src/simulation/scenarios.py            # 3 kịch bản, đọc config/simulation_scenarios.csv
src/simulation/dashboard.py            # Định dạng số, bảng và biểu đồ cho app
src/simulation/project_tabs.py         # Đọc hình EDA và kết quả ML cho 2 tab dữ liệu/mô hình
src/simulation/README.md               # Công thức, giả định và nguồn số liệu
app.py, .streamlit/config.toml         # App Streamlit và giao diện
requirements-app.txt                   # streamlit, altair
```

### Giới hạn

- Kết quả là kịch bản theo giả định, không phải ngày mua chắc chắn hay cam kết cho vay của ngân hàng.
  "Đạt điều kiện trả nợ mô phỏng" chỉ là phép thử DTI của nhóm, không phải ngân hàng duyệt vay.
- Mặc định trả trước bằng toàn bộ tiền đang có (trừ lệ phí và quỹ dự phòng) để vay ít nhất; tỷ
  lệ trả trước chỉ là mức tối thiểu. Quỹ dự phòng mặc định 0, người dùng tự nhập trong app.
- Giá từ mô hình là giá rao bán, không phải giá giao dịch; app hiện sai số của mô hình. Mức giá
  thấp/cao chỉ để chạy kịch bản, không phải khoảng tin cậy.
- Tăng lương, tăng giá nhà, trả trước tối thiểu, lãi sau ưu đãi và ngưỡng DTI là giả định của nhóm
  (người dùng chỉnh được trong app cho kịch bản cơ sở); lãi ưu đãi và lệ phí trước bạ là số
  quan sát. Mỗi số ghi rõ loại và nguồn trong `config/simulation_scenarios.csv`. Chưa có
  `financial_assumptions.csv` của M2.
- Thu nhập, chi tiêu và mức tăng chi tiêu (mặc định 0) là số người dùng nhập, giống nhau ở 3 kịch
  bản. Chỉ tính lệ phí trước bạ 0,5% trên giá nhà ở tháng mua; chưa tính thuế, bảo hiểm, phí
  khác, hạn mức và định giá của ngân hàng. Chưa mô phỏng dòng tiền sau khi mua; khi tiền tiết
  kiệm âm, app cảnh báo và chưa tính lãi vay tiêu dùng.
- Trên Windows cần `$env:PYTHONUTF8=1` trước khi chạy, vì mô hình đọc file JSON theo bảng mã mặc định.
