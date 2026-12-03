# TopCV jobs crawler

Thu thẻ tin từ [danh sách việc làm TopCV](https://www.topcv.vn/tim-viec-lam-moi-nhat?page=1).
Phạm vi bao gồm các địa điểm và mức kinh nghiệm hiển thị trên danh sách.
Python/Playwright điều khiển Chrome qua CDP; Beautiful Soup trích dữ liệu.

## Chạy

Chạy từ gốc repository, dùng Python 3.12.4 theo `.python-version`.
Cài Google Chrome trên máy để dùng `JOBS_CHANNEL=chrome` mặc định.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirement.txt
Copy-Item .env.example .env
python src/collection/jobs/crawl_jobs.py
```

Trên Linux/macOS, activate bằng `source .venv/bin/activate` và sao chép cấu hình
bằng `cp .env.example .env`. Với browser do Playwright quản lý, chạy
`python -m playwright install chromium` rồi đặt `JOBS_CHANNEL=chromium` trong `.env`.

Chỉnh `.env` trước khi chạy. File được đọc tại gốc repository kể cả khi gọi script
ở thư mục khác. Biến môi trường hệ thống ưu tiên hơn `.env`; giá trị trống dùng mặc định.

| Biến | Giá trị mặc định và ý nghĩa |
| --- | --- |
| `JOBS_END` | Trống, thu đến hết Next; resume giữ mục tiêu đã lưu |
| `JOBS_START` | Trống, run mới từ trang 1, resume tiếp cards/offset đang dở; đặt số để mở lượt quét mới |
| `JOBS_MAX_JOBS` | Trống, không giới hạn số tin; đặt số để giới hạn tổng ID trong dataset, gồm cả tin đã có khi resume |
| `JOBS_OUTPUT_DIRECTORY` | Trống, tạo `data/raw/jobs/<run_id>`; nếu đặt thì thư mục phải chưa tồn tại |
| `JOBS_RESUME` | Trống, tạo run mới; đặt đường dẫn run để tiếp tục dataset |
| `JOBS_DELAY` | 15 giây, tối thiểu 3 |
| `JOBS_TIMEOUT` | 30 giây cho mỗi bước điều hướng/chờ nội dung |
| `JOBS_RESUME_COOLDOWN` | 30 giây giữa phiên, phạm vi 30–1800 |
| `JOBS_CHANNEL` | `chrome`; hỗ trợ `chromium`, `msedge` |
| `JOBS_HEADLESS` | `false`, hiển thị cửa sổ; đặt `true` để chạy headless |

Chọn một trong `JOBS_RESUME` và `JOBS_OUTPUT_DIRECTORY`. Đường dẫn tương đối tính
từ gốc repository. Khóa dataset bảo vệ việc ghi của các tiến trình trên cùng máy.

Ví dụ thu một run mới đến trang 10.

```dotenv
JOBS_END=10
JOBS_START=
JOBS_HEADLESS=false
JOBS_RESUME=
JOBS_OUTPUT_DIRECTORY=data/raw/jobs/my_run
```

Tiếp tục run đó bằng cùng lệnh Python sau khi chỉnh cấu hình.

```dotenv
JOBS_END=20
JOBS_START=
JOBS_RESUME=data/raw/jobs/my_run
JOBS_OUTPUT_DIRECTORY=
```

Đặt thêm `JOBS_START=1` để quét lại từ trang 1 vào dataset này, giữ các ID đã thu.

## Luồng và tiến độ

1. Mở browser với profile tạm, đọc và áp dụng robots.
2. Dùng goto cho trang đầu hoặc trang cần khôi phục.
3. Trích các thẻ, lưu cards/thông tin phân trang vào checkpoint.
4. Cập nhật rows, ID và offset trong RAM; mỗi 10 thẻ, ghi CSV nếu có tin mới rồi commit checkpoint.
5. Hoàn tất trang: lưu tiến độ và trang tiếp theo.
6. Click Next nguyên bản và chờ document/AJAX đúng trang.
7. Kết thúc tại giới hạn chỉ định hoặc khi nguồn hết Next/kết quả rỗng.

CSV và checkpoint cùng xác định mốc phục hồi của dataset:

| Thành phần | Thông tin được lưu và cách sử dụng |
| --- | --- |
| `jobs_topcv.csv` | Các tin đã thu, đủ 10 cột raw schema v7; `job_id` dùng dựng tập chống trùng |
| `manifest.records_collected` | Số dòng CSV đã commit, được đọc khi resume |
| `queue` | URL, số trang và offset của công việc đang dở hoặc chờ xử lý |
| Cards và checksum | Nội dung, thứ tự thẻ đã lấy của trang đang dở; offset tính cả thẻ trùng |
| `manifest.pages` | Trang đang dở và tóm tắt URL/số trang/thời điểm của các trang trong lượt quét hiện tại, dùng kiểm tra vòng lặp |
| Phiên bản và hạn chờ | Checkpoint/schema, fingerprint parser, delay, mục tiêu và deadline phục hồi |

Định dạng xuất là checkpoint v6. Resume hỗ trợ checkpoint v5/v6 và yêu cầu raw schema
v7 cùng fingerprint parser khớp với code hiện tại. Checkpoint v5 được đọc, xuất CSV
và ghi lại theo định dạng v6 trong lần resume.

Mỗi batch gồm 10 thẻ đã xử lý, tính cả thẻ trùng. CSV có tin mới được ghi atomic trước
khi checkpoint chốt số dòng và offset. Ctrl+C, lỗi và giới hạn thu thập chốt batch đang dở.
Khi bị ngắt giữa hai lần ghi, resume đọc đúng số dòng CSV đã commit, dựng tập ID rồi
tiếp tục từ cards/offset đã lưu. Các thẻ vượt mốc commit được xử lý lại từ snapshot đó.
`stored_ids` là ID các dòng đã khôi phục; `seen_ids` gồm các ID đó và ID của trang đang dở.

Giữ CSV và checkpoint cùng thư mục dataset. Phục hồi CSV từ bản sao lưu khi file cần
được sửa trước khi resume. Đọc dữ liệu đầu vào và kiểm tra cấu trúc hoàn tất trước khi ghi tiếp.

Đường dẫn dataset trong checkpoint được lưu tương đối với gốc repository, dùng `/`.
Khi chuyển checkout sang máy khác, đặt `JOBS_RESUME` theo vị trí run trong checkout đó.

`JOBS_RESUME=PATH` cùng `JOBS_START=N` mở lượt mới từ N và giữ dữ liệu CSV đã thu.
Dataset giữ bản thu đầu tiên của mỗi ID. Phần nhận diện tin đăng xem
[data dictionary](../../../docs/jobs_schema.md).

## Resume và theo dõi tiến độ

Chạy PowerShell từ gốc repository. Ví dụ tiếp tục dataset `my_run` đến trang 200:

```powershell
$env:JOBS_RESUME='data/raw/jobs/my_run'; $env:JOBS_OUTPUT_DIRECTORY=''; $env:JOBS_MAX_JOBS=''; $env:JOBS_START=''; $env:JOBS_END='200'; .\.venv\Scripts\python.exe -B src/collection/jobs/crawl_jobs.py
```

`JOBS_START` trống tiếp tục công việc trong `queue`, dùng cards/offset của trang đang dở.
Khi `JOBS_START` trống, `JOBS_END` trống dùng mục tiêu đã lưu. Đặt `JOBS_START=N`
mở lượt quét từ trang N, giữ dữ liệu và tập ID của dataset; `JOBS_END` xác định
trang cuối của lượt đó. Với lượt quét mới này, `JOBS_END` trống nghĩa là thu đến hết Next.

Với lỗi browser cần kiểm tra, xem `manifest.stop_reason`, xử lý nguyên nhân rồi chọn
`JOBS_START` bằng trang muốn mở lại. Các lần resume tiếp theo dùng `JOBS_START` trống
để tiếp tục đúng vị trí đã commit. Biến môi trường đã đặt có hiệu lực trong phiên PowerShell đó.

Xem trang đang dở hoặc chờ xử lý:

```powershell
$s=Get-Content -Raw 'data/raw/jobs/my_run/checkpoint.json' | ConvertFrom-Json; $s.queue | Select-Object page_number,offset,url
```

`manifest.records_collected` cho biết số tin đã commit; `manifest.result` và
`manifest.auto_resume` cho biết kết quả, mục tiêu và lịch chờ phục hồi. So sánh trang
trong `queue` với `target_page` để xác định công việc thuộc giới hạn hiện tại.

## Chờ và phục hồi lỗi

| Tình huống | Xử lý |
| --- | --- |
| Giữa request | Delay + jitter 0–5 giây; thời gian xử lý được tính vào khoảng nghỉ |
| Timeout, 429, 5xx | Tối đa 2 retry trong phiên; backoff nền 15, 30 giây |
| 429 | Tăng delay, giữ giá trị qua resume |
| 403/challenge | Lưu tiến độ và hạn chờ, đóng phiên, cooldown rồi mở phiên mới |
| Retry-After | Ưu tiên thời hạn server; chờ vượt 60 giây giao cho bộ điều phối |
| Lỗi browser ngoài nhóm retry, quyền truy cập, robots, parser/checksum hoặc ghi file | Dừng để kiểm tra |
| Ctrl+C | Giữ checkpoint và hạn chờ |

Số phiên tự tiếp tục được mở theo nhu cầu. Lỗi browser cần kiểm tra trước khi
chủ động tạo lượt mới bằng `JOBS_RESUME=PATH` cùng `JOBS_START=N`.
Chọn resume đơn thuần để giữ chính xác cards/offset đang dở.

Mỗi phiên dùng profile mới. Phản hồi 403 là lỗi truy cập, cần kiểm tra browser và mạng.
Browser mặc định có cửa sổ để quan sát. Khả năng truy cập phụ thuộc chính sách nguồn.

Mỗi trang có tối đa 3 lần thử trong phiên. Chờ `domcontentloaded` tối đa 10 giây;
các bước điều hướng và chờ danh sách dùng `JOBS_TIMEOUT` riêng cho mỗi bước.
Sau lần lỗi cuối, deadline backoff nền 60 giây được lưu để phục hồi phiên.
Thời gian chờ thực tế lấy mức lớn nhất của delay hiện tại, backoff và Retry-After.

## Dữ liệu đầu ra

```text
data/raw/jobs/<run_id>/
  jobs_topcv.csv
  checkpoint.json
```

CSV UTF-8 BOM giữ dữ liệu raw. Checkpoint v6 dùng JSON nhiều dòng, thụt lề 2 dấu cách,
gồm `checkpoint_version`, `manifest` và `queue`. Manifest giữ thông tin phục hồi,
tóm tắt các trang của lượt quét hiện tại và Retry-After gần nhất khi có yêu cầu chờ.
Các sự kiện tiến độ, cooldown và kết quả được in ra terminal dưới dạng JSON.

Nguồn là thẻ tin danh sách; dữ liệu detail cần một bước thu thập riêng.
Thứ tự tin thay đổi theo thời gian, nên kết quả là mẫu quan sát tại các lần truy cập.

## Các file chính

| File | Trách nhiệm |
| --- | --- |
| crawl_jobs.py | CLI và cấu hình |
| resume_controller.py | Cooldown và phục hồi phiên |
| collection_runner.py | Điều phối trang/thẻ, điều kiện kết thúc |
| listing_client.py | Điều hướng browser và native Next/AJAX |
| cdp_browser.py | Vòng đời browser và kết nối CDP |
| sources/topcv_parser.py | Trích trường raw |
| sources/pagination.py | Nhận diện trang đích và Next |
| utils/collection_state.py | Checkpoint, chống trùng và xuất dữ liệu |
| utils/rate_limit.py | Delay, jitter, backoff, Retry-After |
| utils/dataset_lock.py | Khóa ghi dataset |

## Sau crawl

```powershell
python src/preprocessing/preprocess_jobs.py --input data/raw/jobs/<run_id>
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -t . -v
```

Xem [preprocessing](../../preprocessing/README.md) và
[báo cáo bàn giao](../../../reports/jobs_collection.md).
