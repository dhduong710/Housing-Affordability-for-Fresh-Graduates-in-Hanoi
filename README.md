# Housing Affordability for Fresh Graduates in Hanoi

Module **Data Quality & Integration — Member 3**: chuẩn hóa housing/salary, ghép detail, kiểm tra chất lượng và xuất dataset bàn giao theo mục 7.3 của file phân công. Python >=3.11, chỉ dùng standard library, chạy offline.

## Chạy

Từ thư mục repository:

```powershell
python -X utf8 -B -m unittest discover -s tests -t . -v
python -X utf8 -B -m src.preprocessing.run_pipeline
python -X utf8 -B -m src.preprocessing.validate_data
```

Pipeline kiểm tra SHA256 snapshot và dừng nếu raw bị thay đổi. Không chỉnh raw bằng Excel hoặc thay line ending. `.gitattributes` giữ nguyên byte CSV khi checkout Windows. Khi có đợt dữ liệu mới, cập nhật snapshot/manifest có kiểm soát và chạy lại các kiểm tra.

## Các file bàn giao

```text
config/quality_policy.json       # Quy tắc xử lý có phiên bản
data/raw/                       # 3 snapshot CSV và input_manifest.json
data/processed/
  housing_clean.csv
  salary_clean.csv
src/preprocessing/
  clean_housing.py               # Chuẩn hóa và ghép detail housing
  clean_salary.py                # Chuẩn hóa và chọn salary
  validate_data.py               # Validation độc lập trên CSV đã ghi
  run_pipeline.py                # Chạy toàn bộ module
  common.py, parsers.py          # I/O, provenance, duplicate, domain parsing
  source_job_parsers.py          # Parser jobs tái sử dụng có khai báo nguồn
  reporting.py, schema.py        # Sinh báo cáo QA và dictionary
tests/                          # Domain và pipeline regression tests
data_dictionary.md              # Định nghĩa đầy đủ các cột
requirements.txt                # Dependencies EDA; preprocessing chỉ dùng standard library
```

Các báo cáo QA được tạo tại máy và **bỏ qua khi push Git**, ngoại trừ `reports/eda_findings.md` của Member 4. Trong đó có `data_quality.md`, `quality_report.json`, `manual_qa_queue.csv`, dictionary tự sinh và `audit/`. Bảng `*_annotated.csv` giữ mọi dòng input, bảng `*_withheld.csv` giữ dòng không được chọn; chúng ở `reports/audit/` và có thể tái tạo bằng pipeline. Không có dòng bị loại mà thiếu lý do.

## Chính sách dữ liệu

**Housing:** parse lại VND/m²/phòng, chuẩn hóa cách viết địa danh; ghép 46 detail bằng listing_id, kiểm tra ID/cardinality; không ghi đè giá thẻ khi detail mâu thuẫn. Thiếu giá chuyển excluded. Giá “từ”, nghi nhiều căn, nghi trùng và mâu thuẫn title/card/detail chuyển review. Missing đặc trưng giữ thiếu. Ngưỡng QA: giá/m² ngoài [10,500] triệu, diện tích >500 m², chênh giá >1% hoặc diện tích >2%; đây là cảnh báo cần kiểm tra, không phải kết luận tin sai.

**Salary v2:** chỉ loại tin xác định ngoài Hà Nội (`is_hanoi=false`) hoặc không có nhãn lương số (`has_salary_label=false`). Giữ mọi kinh nghiệm; `is_entry_level`/`is_initial_year_reference` chỉ là nhãn tham chiếu 0–12 tháng. Địa điểm chưa rõ được giữ kèm cờ và không tự coi là Hà Nội. “Thỏa thuận”, “Không lương” hoặc trống không có số tiền bị loại; nhãn bằng 0, ngoại tệ, giờ/ngày, chuỗi có tiền chưa parse được, duplicate và cảnh báo chức danh đều được giữ với `needs_review`/`review_flags`.

`salary_min/max` theo tiền tệ và kỳ nguồn. Các cột `*_vnd_month` chỉ có số khi đủ cơ sở chuẩn hóa; không tự đặt tỷ giá hoặc số giờ làm việc. Kỳ tháng thiếu trên nguồn được giả định theo config và đánh dấu. Midpoint chỉ có khi đủ hai cận, không phải lương thực nhận. Không cộng/trung bình tiền khác đơn vị trực tiếp. Industry/base/total/net/gross chưa có bằng chứng được giữ unknown. Địa danh theo nhãn nguồn, không chuyển địa giới.

`status=accepted` nghĩa là đạt policy của từng nhánh, không chứng nhận sự thật hoặc đại diện thị trường. Raw có 15.723 housing, 46 detail và 17.131 jobs; đầu ra hiện có 11.424 housing và 5.873 salary. Trong salary giữ lại, 5.561 tin có Hà Nội rõ và 312 tin chưa rõ địa điểm. Ngân hàng/thuê nhà/giả định tài chính chưa được cung cấp.

Queue 50 dòng mỗi nhánh vẫn cần người thu thập xác minh tại nguồn. Sao chép queue sang bản review riêng trước khi ghi kết quả vì pipeline tạo lại queue mỗi lượt. Test kiểm tra logic và tái lập không thay thế xác minh nguồn.

## Phương pháp và nguồn

Áp dụng L3: ETL/schema integration (trang 7–14), taxonomy chất lượng (42–46), missing/noisy/inconsistent (37–50), quy trình cleaning và kiểm tra mẫu (51), ngày/encoding (59). Hash, nullable logic, Decimal, cardinality và regression tests hiện thực hóa các nguyên tắc này. Không nối tùy ý từng tin nhà với từng tin việc làm.

Ba CSV được cung cấp trong hai ZIP nhánh feature-crawl-housing-data và feature-crawl-job-data; tên archive, entry và SHA256 nằm trong `data/raw/input_manifest.json`. Parser `source_job_parsers.py` tái sử dụng từ `src/preprocessing/job_parsers.py` của ZIP jobs, bản gốc SHA256 `95c61b6861722bc08a66dba5062b605d001d3455f8a709280e251a82ac8163e9`. Thay đổi: annotation 12 tháng/cận mở, xử lý khoảng rỗng và tùy chọn giữ nhãn lương 0. Policy salary v2 theo yêu cầu người dùng thay bộ lọc kinh nghiệm trước đó. Code khác của module không phụ thuộc crawler.

Raw ZIP dùng LF trong khi hash jobs ở báo cáo crawl gốc dùng CRLF; manifest lưu hash trực tiếp của file thực nhận. Không sửa raw để khớp hash cũ. Dictionary đầy đủ được giữ ở gốc; khi thay schema, cập nhật từ `reports/data_dictionary.md` sau khi chạy pipeline.

## EDA & Visualization — Member 4

Phân tích giá rao bán căn hộ và mức lương quảng cáo Entry-level/Fresher theo mục 7.4 của tài liệu phân công. Sử dụng schema `dq-integration-v2`; không sửa dữ liệu hay policy preprocessing.

### Chạy EDA

Từ thư mục repository, với Python >=3.11 (đã kiểm thử trên Python 3.13.5):

```bash
python -m pip install -r requirements.txt
jupyter execute --inplace --timeout=180 notebooks/housing_eda.ipynb notebooks/salary_eda.ipynb
```

Hoặc mở từng notebook trong Jupyter/VS Code và chọn Restart Kernel & Run All. Hai file clean và raw jobs đã có trong repository; không cần crawl lại hoặc chạy preprocessing chỉ để chạy EDA. Notebook tự xác định thư mục gốc, tạo thư mục biểu đồ và lưu PNG 220 dpi. Các notebook bàn giao đã có output thực thi.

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
  salary_sample_coverage.png
  salary_distribution.png
  salary_occupation_groups.png
reports/eda_findings.md          # 8 insights, feature candidates, sample coverage
```

Housing dùng toàn bộ 11.424 tin accepted. Salary giới hạn tin xác định Hà Nội và khoảng yêu cầu kinh nghiệm giao với 0–12 tháng; tỷ lệ có nhãn lương được tính từ raw bằng parser của Member 3. Phân phối lương chính sử dụng 3.204 tin có hai cận VND/tháng dương. Chỉ một nguồn tuyển dụng (TopCV); `occupation_group` là nhóm nghề suy từ chức danh, không phải ngành doanh nghiệp. Không suy diễn lương thực nhận hoặc giá giao dịch.

Khi cập nhật dữ liệu, chạy lại notebook và cập nhật `reports/eda_findings.md` theo kết quả mới. Báo cáo hiện tại ghi hash dữ liệu sử dụng và liên kết tới từng biểu đồ. Giữ các file audit QA của Member 3 ngoài Git.
