# Housing data collection

## Phạm vi và nguồn

Nguồn thu là [danh mục bán căn hộ chung cư tại Hà Nội trên Batdongsan.com.vn](https://batdongsan.com.vn/ban-can-ho-chung-cu-ha-noi). Dữ liệu phản ánh giá chào bán trên một nền tảng tại một đợt thu thập. Nhiều tin có thể cùng rao một căn hộ. Phạm vi phân tích phụ thuộc vào cách trang nguồn phân loại tin, mức độ người bán sử dụng nền tảng và việc họ có công khai giá.

## Dữ liệu đã thu

| File | Nội dung |
| --- | --- |
| `data/housing_listings_raw.csv` | 15.723 tin không trùng `listing_id`, thu từ 793 trang danh sách |
| `data/housing_details_sample.csv` | 46 tin mẫu từ 2 trang đầu, đã bổ sung dữ liệu trang chi tiết |

Lượt crawl chính `20261104T095731409845Z` diễn ra ngày **04/11/2026**. Dấu thời gian trên các dòng trải từ 09:57:40 đến 12:01:28 UTC, khoảng 16:57 đến 19:01 giờ Hà Nội. Báo cáo lượt chạy trước đó ghi nhận 793/793 trang, 23.770 thẻ, 15.723 ID duy nhất và thời gian chạy khoảng 2 giờ 4 phút.

Hai CSV là bản lưu để tái lập các bước làm sạch, phân tích và mô hình hóa. [Manifest dữ liệu](../data/housing_snapshot_manifest.json) lưu nguồn, phạm vi, ngày thu, số dòng và SHA-256. Checkpoint JSONL từng trang và log trung gian của lượt cũ đã được dọn, nên dữ liệu hiện có không đủ để chạy lại parser trên từng trang cũ hoặc tiếp tục lượt crawl đó. Một lượt thu mới phản ánh nội dung và thứ tự tin ở thời điểm chạy mới.

| Bản lưu | SHA-256 |
| --- | --- |
| `housing_listings_raw.csv` | `978a53b42ac52dbb244ecbab60ba0f1124399cf11212c9f4d0b818ceeef23826` |
| `housing_details_sample.csv` | `a096d124efe6a670c41cc40a1642317430dc6643b94f1089ea6ac1cc8ed5f6e3` |

Kiểm tra SHA-256 với PowerShell bằng `Get-FileHash -Algorithm SHA256 -LiteralPath data/housing_listings_raw.csv, data/housing_details_sample.csv`.

## Cách thu thập và chạy lại

Chạy lệnh trong PowerShell tại thư mục gốc của repo. Crawler chính là [crawler Requests](../src/collection/housing_requests_crawler.py), dùng thư viện trong [requirements-requests.txt](../requirements-requests.txt). [Crawler Playwright](../src/collection/housing_playwright_crawler.py) có thể dùng khi cần kiểm tra vấn đề hiển thị hoặc parser. Cả hai dùng chung [parser và schema](../src/collection/housing_common.py).

[Cấu hình bàn giao](../config/housing_requests.json) được dựng lại từ code và báo cáo của lượt thu ngày 04/11. Crawler bắt đầu từ trang 1, tự đọc số trang, chờ tối thiểu 8 giây giữa các yêu cầu, đặt timeout 30 giây và mặc định chỉ thu thẻ trên danh sách (`detail_limit=0`). Log cấu hình nguyên bản của lượt thu đã được dọn cùng các checkpoint.

### Chạy thử crawler danh sách

```powershell
python -m pip install -r requirements-requests.txt
python -B src/collection/housing_requests_crawler.py --config config/housing_requests.json --max-pages 2
```

Cấu hình tự đọc số trang từ bộ phân trang của website. `--max-pages 2` dừng sau tối đa hai trang mới và để lại checkpoint. Bỏ tham số này để thu toàn bộ danh sách. Các tham số ghi trực tiếp trên dòng lệnh sẽ ghi đè giá trị cùng tên trong JSON. Khi cần tiếp tục một lượt có checkpoint, thay `RUN_ID` bằng tên thư mục chương trình đã in ra. Crawler đọc cấu hình của lượt cũ từ log.

```powershell
python -B src/collection/housing_requests_crawler.py --resume 'data/raw/RUN_ID' --max-pages 20
```

Thư mục mặc định là `data/raw/<RUN_ID>/`. Các đầu ra gồm `housing_raw.csv`, `housing_raw.jsonl`, `collection_log.json`, `quality_report.md`, `manual_qa.csv` và checkpoint trong `pages/`. Log ghi tên và SHA-256 của file cấu hình khi có dùng JSON, cùng các tham số thực tế của mỗi lần chạy. Kết quả được lọc trùng theo `listing_id` trong một lượt. Tiếp tục từ checkpoint bỏ qua các trang đã lưu, nên cách này có thể bỏ sót tin mới chèn vào đầu danh sách trong thời gian gián đoạn.

Crawler Requests mặc định chờ 8 giây giữa các yêu cầu, áp dụng thời gian chờ dài hơn nếu quy tắc cho tác nhân đang dùng yêu cầu, và đặt timeout 30 giây. Lỗi mạng hoặc một số lỗi máy chủ tạm thời được thử tối đa ba lần tính cả lần đầu. Crawler dừng khi gặp HTTP 401, 403, 429, trang xác minh hoặc đường dẫn bị chặn theo `robots.txt`.

### Playwright và mẫu detail

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
python -B src/collection/housing_playwright_crawler.py --pages 2
```

Để lấy một mẫu trang chi tiết bằng Requests sau khi cài `requirements-requests.txt`:

```powershell
python -B src/collection/housing_requests_detail_sample.py --pages 2
```

Lệnh detail cũng hỗ trợ `--input data/housing_listings_raw.csv` để chọn tin từ CSV đã có và `--resume data/detail_sample/RUN_ID` để tiếp tục một lượt mới đang dở. Kết quả được lưu sau từng tin vào thư mục `data/detail_sample/<RUN_ID>/` và tổng hợp trong `housing_detail_sample.csv`. Trong bản mẫu 46 tin đã lưu, 46 tin có `project_name` và `detail_text`, 34 có nội thất, 39 có thông tin pháp lý và 0 có `floor_text`. Có một cờ lệch giá và một cờ lệch diện tích giữa thẻ và detail.

### Truy cập nguồn và kiểm tra lại

Ngày **01/12/2026**, [robots.txt](https://batdongsan.com.vn/robots.txt) trả HTTP 200 và nhóm tác nhân mặc định cho phép danh mục căn hộ đang dùng. [Điều khoản thỏa thuận của Batdongsan.com.vn](https://trogiup.batdongsan.com.vn/docs/dieu-khoan-thoa-thuan) có quy định riêng về sao chép, sử dụng nội bộ và phân phối nội dung. Kết quả kiểm tra robots chỉ mô tả quyền truy cập kỹ thuật tại thời điểm kiểm tra. Xem điều khoản và xác minh quyền sử dụng trước khi thu thập lại hoặc công bố dữ liệu. Dừng khi nguồn yêu cầu xác minh hoặc chặn truy cập.

Kiểm tra crawler offline bằng `python -B -m unittest discover -s tests -p 'test_housing*.py'`.

## Phạm vi dữ liệu cho mô hình và ứng dụng

Bộ bàn giao gồm dữ liệu từ một nền tảng trong một đợt thu và mẫu chi tiết 46 tin từ hai trang đầu. Mô hình và ứng dụng chỉ dùng các cột có đủ độ phủ trong bộ dữ liệu chính làm đầu vào bắt buộc. Tên dự án (`project_name`), nội thất (`furniture_text`) và tầng (`floor_text`) đều trống trong bộ chính. Mẫu chi tiết minh họa mức độ có dữ liệu của các trường này.

## Giải thích các cột

Mỗi dòng tương ứng một listing_id duy nhất, **không chắc tương ứng một căn
hộ vật lý duy nhất**. Hai CSV hiện có cùng 33 cột. Ô trống nghĩa là nguồn
không hiển thị hoặc parser chưa lấy được, không có nghĩa bằng 0. Các cột
đuôi _text giữ cách ghi trên trang; các cột số là giá trị parser suy ra.

| Cột | Ý nghĩa và đơn vị | Nguồn |
| --- | --- | --- |
| source_site | Tên trang nguồn | Thẻ tin |
| listing_id | Mã tin; khóa đối chiếu thẻ tin với detail | Thẻ tin |
| source_url | URL trang chi tiết của tin | Thẻ tin |
| page_url | URL trang kết quả nơi tin xuất hiện lần đầu | Thẻ tin |
| collected_at_utc | Thời điểm thu thẻ tin theo UTC | Crawler |
| title | Tiêu đề quảng cáo; có thể nói về nhiều căn | Thẻ tin |
| price_text | Giá hiển thị nguyên dạng chữ và đơn vị | Thẻ tin |
| area_text | Diện tích hiển thị | Thẻ tin |
| price_per_m2_text | Giá/m² hiển thị nếu có | Thẻ tin |
| bedrooms_text | Số phòng ngủ hiển thị | Thẻ tin |
| bathrooms_text | Số phòng tắm hiển thị | Thẻ tin |
| location_text | Địa điểm hiển thị | Thẻ tin |
| description_text | Mô tả ngắn trên thẻ tin | Thẻ tin |
| posted_date_text | Nhãn thời gian đăng, có thể là ngày tương đối; chưa chuẩn hóa | Thẻ tin |
| price_vnd | Giá tổng được tách thành số, đơn vị VND; có thể trống nếu giá mơ hồ | Suy ra từ price_text |
| area_m2 | Diện tích dạng số, đơn vị m² | Suy ra từ area_text |
| price_per_m2_million | price_vnd / area_m2 / 1.000.000; đơn vị triệu VND/m² | Tính từ hai cột số |
| bedrooms | Số phòng ngủ dạng số nguyên | Suy ra từ bedrooms_text |
| bathrooms | Số phòng tắm dạng số nguyên | Suy ra từ bathrooms_text |
| district | Tên quận/huyện tách từ location_text, chưa chuẩn hóa mã hành chính | Suy ra từ thẻ tin |
| ward | Tên phường/xã tách từ location_text, chưa chuẩn hóa mã hành chính | Suy ra từ thẻ tin |
| project_name | Tên dự án nếu trang chi tiết có | Trang detail |
| floor_text | Tầng; chưa thu được trong mẫu 46 tin | Trang detail |
| furniture_text | Thông tin nội thất | Trang detail |
| legal_status_text | Thông tin pháp lý do người đăng cung cấp | Trang detail |
| house_direction_text | Hướng nhà | Trang detail |
| balcony_direction_text | Hướng ban công | Trang detail |
| detail_price_text | Giá hiển thị trên trang chi tiết | Trang detail |
| detail_area_text | Diện tích hiển thị trên trang chi tiết | Trang detail |
| detail_bedrooms_text | Số phòng ngủ hiển thị trên trang chi tiết | Trang detail |
| detail_bathrooms_text | Số phòng tắm hiển thị trên trang chi tiết | Trang detail |
| detail_text | Mô tả dài của tin | Trang detail |
| quality_flags | Các cờ nhắc xem lại, ngăn bằng dấu chấm phẩy | Crawler |

quality_flags chỉ đánh dấu để xem xét, **không tự loại dòng**:

| Cờ | Ý nghĩa |
| --- | --- |
| missing_or_ambiguous_price | Chưa tách được một giá tổng rõ ràng |
| missing_area, missing_district, missing_bedrooms | Trường tương ứng thiếu hoặc chưa tách được |
| review_price_per_m2 | Giá tính theo m² dưới 10 hoặc trên 500 triệu VND |
| starting_price | Tiêu đề quảng cáo giá “từ” một mức nào đó |
| possible_multi_unit | Tiêu đề có dấu hiệu quảng cáo nhiều căn hoặc bảng giá |
| review_property_type | Đường dẫn khác nhóm bán căn hộ chung cư dự kiến |
| card_detail_price_mismatch | Giá tổng trên thẻ và detail lệch quá 1% |
| card_detail_area_mismatch | Diện tích trên thẻ và detail lệch quá 2% |

Dữ liệu nhà và dữ liệu tuyển dụng không có khóa nối từng dòng. Việc so
sánh khả năng mua nhà cần dựa trên nhóm nghề, địa bàn và các giả định
mô phỏng được ghi rõ, không ghép tùy ý một tin nhà với một tin tuyển dụng.

## Chất lượng dữ liệu chính

| Trường | Có dữ liệu | Thiếu |
| --- | ---: | ---: |
| Giá dạng số (`price_vnd`) | 13.740 | 1.983 |
| Diện tích, quận/huyện, phường/xã, tiêu đề, URL | 15.723 | 0 |
| Phòng ngủ | 14.528 | 1.195 |
| Phòng tắm | 13.960 | 1.763 |
| Mô tả trên thẻ tin | 429 | 15.294 |
| Tên dự án trong lượt crawl chính | 0 | 15.723 |

Trong bộ raw, 739 tin có cờ `possible_multi_unit`, 105 tin có cờ `starting_price` và 23 tin có cờ `review_price_per_m2`. Giá chào bán dạng số có trung vị 6,3 tỷ đồng và nằm trong khoảng 115 triệu đến 240 tỷ đồng.

`posted_date_text` có trên toàn bộ các dòng và thường là nhãn tương đối như “Đăng 1 tuần trước”. Khi phân tích thời gian, diễn giải nhãn này theo `collected_at_utc` của từng dòng.
