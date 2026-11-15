# Jobs data collection

## Phạm vi và nguồn

Nguồn: [TopCV — việc làm mới nhất](https://www.topcv.vn/tim-viec-lam-moi-nhat?page=1).
Thu thẻ tin danh sách ở các địa điểm và mức kinh nghiệm. Mỗi bản ghi là một tin đăng;
mức lương là thông tin quảng cáo, cần xác minh thành phần thu nhập khi phân tích.
Các ID khác nhau có thể cùng một nhu cầu tuyển dụng.

## Snapshot raw ngày 12/11/2026

Đối chiếu lúc 03:34:59 ngày 12/11/2026 (giờ Việt Nam, UTC+7),
dataset `20261103T135708605718Z_topcv_browser`.

| File | Nội dung |
| --- | --- |
| [Raw CSV](../data/raw/jobs/20261103T135708605718Z_topcv_browser/jobs_topcv.csv) | 17.131 dòng và 17.131 job_id duy nhất, 10 cột raw schema v7 |
| [Checkpoint](../data/raw/jobs/20261103T135708605718Z_topcv_browser/checkpoint.json) | v6; 17.131 dòng đã commit; result=limited, stop_reason=max_pages; auto_resume.status=target_reached; mục tiêu trang 100 |

Lượt quét gần nhất đã hoàn tất 100 trang, từ trang 1 đến trang 100, và chốt tiến độ
lúc 03:13:37 ngày 12/11/2026. Queue giữ trang 101, offset 0 cho lần mở rộng mục tiêu.
Trạng thái `target_reached` xác nhận đã đạt giới hạn trang 100 của lượt này.
CSV có kích thước 5.119.037 byte; checkpoint 18.857 byte.
Toàn bộ 10 trường raw có nội dung trên 17.131 dòng; mức lương thỏa thuận vẫn là
chuỗi raw có nội dung và để trống các cận lương số khi preprocessing.

Dataset tích lũy qua nhiều phiên/lượt quét và giữ bản thu đầu tiên của mỗi ID.
Thứ tự tin trên nguồn thay đổi theo thời điểm truy cập; số tin phản ánh các quan sát
đã tích lũy trong dataset. Mỗi phiên bổ sung các ID chưa có; thông tin thay đổi ở
ID đã lưu vẫn giữ theo bản thu đầu tiên. Khi trình bày kết quả, ghi riêng
**100 trang của lượt quét gần nhất** và **17.131 tin duy nhất tích lũy qua nhiều phiên**.

## Snapshot processed ngày 12/11/2026

Preprocessing hoàn tất lúc 03:33:53 ngày 12/11/2026, dùng toàn bộ snapshot raw
17.131 tin nêu trên. Đầu ra giữ nguyên thứ tự, giá trị và 10 cột raw, bổ sung
11 trường địa điểm, kinh nghiệm, lương và điều kiện chọn mẫu.

| File | Nội dung |
| --- | --- |
| [Processed CSV](../data/processed/jobs/20261103T135708605718Z_topcv_browser_schema_v2/salary_clean.csv) | 17.131 dòng, 21 cột; processed schema v2 |
| [quality_report.json](preprocessing/jobs/20261103T135708605718Z_topcv_browser/quality_report.json) | 17.131 dòng đầu vào/đầu ra, 0 dòng bị loại, 0 dòng trùng source/job_id; quy tắc phân loại và SHA256 truy xuất |

Đã đối chiếu SHA256 của raw, processed và `src/preprocessing/job_parsers.py`
với lần lượt `input_sha256`, `output_sha256` và `rules_sha256` trong báo cáo chất lượng.
Raw và checkpoint giữ nguyên sau preprocessing. Policy hiện tại:
`jobs-0-24-months-month-default-v2`.

Các mốc đối chiếu trước của cùng dataset:

| Thời điểm (giờ Việt Nam) | Snapshot được ghi nhận |
| --- | --- |
| 08/11/2026, 12:54 | Raw và processed 11.200 tin; lượt quét khi đó hoàn tất trang 200/200 |
| 11/11/2026, 21:40 | Raw 11.729 tin; lượt quét khi đó hoàn tất trang 41–50, queue tại trang 51 |

Các mốc trên mô tả dữ liệu tại thời điểm đối chiếu; kết quả chất lượng bên dưới
thuộc lần preprocessing ngày 12/11/2026.

## Cách thu thập và chạy lại

Python/Playwright mở Chrome qua CDP; Beautiful Soup trích trường trên thẻ.
Crawler áp dụng robots, chống trùng ID, click Next nguyên bản và chờ document/AJAX.
Cards được lưu trước khi xử lý. Mỗi 10 thẻ, tính cả thẻ trùng, crawler ghi CSV nếu có
tin mới rồi chốt số dòng và offset vào checkpoint. Resume đọc dữ liệu từ CSV và
tiếp tục theo queue/cards/offset đã lưu. Cấu hình mặc định:
Chrome có cửa sổ, delay 15 giây + jitter 0–5, timeout 30 giây mỗi bước,
tối đa 2 retry với backoff nền 15/30 giây, cooldown nền 30 giây.
Retry-After xác định thời hạn chờ bổ sung khi nguồn yêu cầu.

~~~powershell
python -m pip install -r requirement.txt
Copy-Item .env.example .env
python src/collection/jobs/crawl_jobs.py
~~~

Thư mục run mới được tạo theo `JOBS_OUTPUT_DIRECTORY` hoặc run ID tự sinh.
Cấu hình đặt trong `.env` theo `.env.example`. `JOBS_RESUME` chọn dataset có sẵn;
`JOBS_START` trống dùng tiến độ đã lưu, đặt N mở lượt quét từ trang N;
`JOBS_END` chọn trang cuối. Khi resume với `JOBS_START` trống, `JOBS_END` trống
dùng mục tiêu đã lưu. Khi đặt `JOBS_START=N` để mở lượt quét mới, `JOBS_END` trống
nghĩa là thu đến hết Next.
Khi cần mở rộng mục tiêu sau trang 100, lệnh PowerShell một dòng sau tiếp tục
dataset từ queue đã lưu đến trang 200:

~~~powershell
$env:JOBS_RESUME='data/raw/jobs/20261103T135708605718Z_topcv_browser'; $env:JOBS_OUTPUT_DIRECTORY=''; $env:JOBS_MAX_JOBS=''; $env:JOBS_START=''; $env:JOBS_END='200'; .\.venv\Scripts\python.exe -X utf8 -B src/collection/jobs/crawl_jobs.py
~~~

Giữ CSV và checkpoint cùng thư mục dataset. Hướng dẫn mở lại lượt quét sau lỗi
browser và xem tiến độ nằm trong [README crawler](../src/collection/jobs/README.md#resume-và-theo-dõi-tiến-độ).
Lệnh dưới xuất processed và QA từ bản raw tại thời điểm bắt đầu preprocessing:

~~~powershell
.\.venv\Scripts\python.exe -X utf8 -B src/preprocessing/preprocess_jobs.py --input data/raw/jobs/20261103T135708605718Z_topcv_browser --output-directory data/processed/jobs/20261103T135708605718Z_topcv_browser_schema_v2
~~~

Preprocessing là bước chạy riêng; chạy lại lệnh này sau mỗi lượt thu có thêm dữ liệu
để cập nhật processed và QA theo snapshot raw cần bàn giao.

## Chất lượng snapshot processed 17.131 tin

Các số liệu dưới đây thuộc lần preprocessing của snapshot 17.131 tin ngày 12/11/2026.
Đầu ra giữ nguyên số dòng của snapshot đầu vào.

| Trường/điều kiện | Có dữ liệu hoặc đạt | Thiếu/chưa rõ |
| --- | --- | --- |
| Số ô thiếu raw (tổng 10 cột) | — | 0 |
| salary_min | 11.316 | 5.815 |
| salary_max | 11.313 | 5.818 |
| salary_currency | 11.808 | 5.323 |
| salary_period | 17.131 | 0; có dùng mặc định tháng |
| Xác định được is_hanoi | 16.678 | 453 |
| Xác định được is_entry_level | 17.131 | 0 |

Có **5.302 tin lương thỏa thuận (30,9%)** trong raw. Toàn bộ dataset có 11.797 tin
có ít nhất một cận lương số và 10.785 tin có đủ hai cận VND/tháng.

| Phân loại | True | False | Chưa rõ |
| --- | --- | --- | --- |
| is_hanoi | 7.504 | 9.174 | 453 |
| is_entry_level | 13.900 | 3.231 | 0 |
| is_eligible | 5.925 | 10.814 | 392 |

Nhóm `is_eligible=true` chiếm 34,59% dataset. Trong nhóm này, 4.613 tin có ít nhất
một cận lương số; **4.255 tin có đủ hai cận VND/tháng**.

Tiêu chí kinh nghiệm là khoảng yêu cầu giao với 0–24 tháng.
Tin đa địa điểm có thể gồm Hà Nội cùng các nơi khác.
Kỳ lương tháng là giả định khi nguồn thiếu kỳ; lương giữ theo tiền tệ và mức quảng cáo.
Nhóm có đủ hai cận VND/tháng bao gồm các tin dùng giả định kỳ tháng.

## Kiểm chứng lần cập nhật


- 4 kiểm thử preprocessing đã đạt với lệnh dưới đây.
- Đối chiếu toàn bộ 17.131 dòng processed xác nhận thứ tự và giá trị 10 cột raw được giữ nguyên.
- Số dòng và SHA256 raw/processed/quy tắc khớp báo cáo chất lượng; SHA256 raw và checkpoint giữ nguyên trước/sau xử lý.

~~~powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests/preprocessing -t . -v
~~~

## Bước tiếp theo

Xác minh mẫu 30–50 tin, rà ngoại lệ lương và địa điểm, phân nhóm nghề,
thống nhất tập phân tích với nhóm. Chọn các bản ghi cùng tiền tệ/kỳ và đủ cận
cho phép tính yêu cầu khoảng lương đầy đủ. Thống nhất chính sách làm mới thông tin
và lưu thay đổi của ID đã có nếu cần phân tích theo thời gian.
