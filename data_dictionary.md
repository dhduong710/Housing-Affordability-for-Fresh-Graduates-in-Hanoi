# Data dictionary

Schema: dq-integration-v2. CSV UTF-8 BOM, LF; ô trống = chưa biết/không có, không phải 0. ID là chuỗi. Boolean là true/false/trống. Decimal xuất không qua float.

data/processed chứa clean (status=accepted). reports/audit chứa annotated (toàn bộ dòng) và withheld (review/excluded), cùng schema; audit không push Git. Raw nằm riêng và không bị ghi đè.

Các trường *_raw lưu giá trị crawler trước khi chuẩn hóa. Những cột raw dạng text giữ bằng chứng gốc. Chi tiết chính sách và nguồn trong config/quality_policy.json và README.md.

Phiên bản dữ liệu và hash bàn giao nằm trong data/processed/dataset_manifest.json. Schema không đổi khi chỉ thay version dữ liệu hoặc chính sách có cùng cột. Reports/audit và nhật ký QA có thể tái tạo từ raw, code, policy và config/qa_findings.json.

## Housing

| Cột | Kiểu lưu | Ý nghĩa và quy tắc |
|---|---|---|
| source_site | string nullable | Tên nguồn housing trong snapshot gốc. |
| listing_id | string nullable | ID tin nhà, chuỗi; không đồng nghĩa ID căn hộ vật lý. |
| source_url | string nullable | URL trang tin nguyên bản để truy xuất nguồn. |
| page_url | string nullable | URL trang danh sách nơi crawler quan sát tin. |
| collected_at_utc | string nullable | Thời điểm quan sát theo UTC; housing giữ nguyên raw, salary chuyển từ collected_at có timezone. |
| title | string nullable | Tiêu đề nhà đã chuẩn hóa Unicode và khoảng trắng. |
| price_text | string nullable | Chuỗi tổng giá trên thẻ tin; giá thỏa thuận không được biến thành 0. |
| area_text | string nullable | Chuỗi diện tích trên thẻ tin, giữ bằng chứng đơn vị. |
| price_per_m2_text | string nullable | Giá/m² nguồn hiển thị nếu có; không phải giá tổng. |
| bedrooms_text | string nullable | Số phòng ngủ hiển thị trên thẻ tin. |
| bathrooms_text | string nullable | Số phòng tắm/WC hiển thị trên thẻ tin. |
| location_text | string nullable | Chuỗi địa điểm housing nguyên bản. |
| description_text | string nullable | Mô tả ngắn trên thẻ; không điền từ suy đoán khi thiếu. |
| posted_date_text | string nullable | Nhãn thời gian đăng nhà nguyên bản. |
| price_vnd | decimal nullable | Tổng giá quảng cáo phân tích lại từ price_text, VND, nullable, dương khi có. |
| area_m2 | decimal nullable | Diện tích phân tích lại từ area_text, m², nullable, dương khi có. |
| price_per_m2_million | decimal nullable | price_vnd / area_m2 / 1e6, làm tròn 2 số lẻ; triệu VND/m²; phục vụ kiểm tra chất lượng. |
| bedrooms | integer nullable | Số phòng ngủ nguyên dương; chỉ bổ sung từ detail khi thẻ thiếu và có bằng chứng. |
| bathrooms | integer nullable | Số phòng tắm/WC nguyên dương; chính sách bổ sung giống bedrooms. |
| district | string nullable | Nhãn quận/huyện raw; không khẳng định là phiên bản địa giới hiện hành. |
| ward | string nullable | Nhãn phường/xã raw. |
| project_name | string nullable | Tên dự án quan sát trong sample detail; missing ngoài vùng có thông tin. |
| floor_text | string nullable | Tầng theo trang detail nếu có; không suy ra từ tiêu đề. |
| furniture_text | string nullable | Nội thất do nguồn detail cung cấp. |
| legal_status_text | string nullable | Mô tả pháp lý của người đăng; chưa được xác minh pháp lý. |
| house_direction_text | string nullable | Hướng nhà theo detail. |
| balcony_direction_text | string nullable | Hướng ban công theo detail. |
| detail_price_text | string nullable | Giá raw từ detail, dùng phát hiện mâu thuẫn; không tự ghi đè giá thẻ. |
| detail_area_text | string nullable | Diện tích raw từ detail, dùng phát hiện mâu thuẫn. |
| detail_bedrooms_text | string nullable | Số phòng ngủ raw từ detail. |
| detail_bathrooms_text | string nullable | Số phòng tắm raw từ detail. |
| detail_text | string nullable | Mô tả dài raw trong sample detail; timestamp riêng chưa được cung cấp. |
| quality_flags | string nullable | Danh sách cờ ngăn bằng ;, gồm lý do review và thông tin. D1: title_*_mentioned/upstream_*_reclassified/qa_evidence_recorded là thông tin; reason_codes mới quyết định review housing. Các cờ có thể chồng lấn. |
| input_row | integer nullable | Số dòng trong CSV input gồm header ở dòng 1; khóa đối soát một lần xuất. |
| record_id | string nullable | Khóa lineage dataset:source:ID:input_row, duy nhất trong snapshot; không dùng làm ID thực thể lâu dài. |
| source | string nullable | Nguồn dữ liệu; batdongsan.com.vn hoặc topcv, không phải nguồn được suy ra từ nội dung. |
| canonical_url | string nullable | URL đã kiểm tra host và loại query/fragment; dùng kiểm tra trùng. |
| collected_at | string nullable | Housing: timestamp chuẩn UTC. Salary: giá trị raw từ crawler được giữ nguyên. |
| posted_date | string nullable | Ngày nguồn ghi rõ hoặc ước lượng từ nhãn ngày và ngày crawl ở UTC+7; chưa rõ thì trống. |
| posted_date_precision | string nullable | source_day, relative_day, relative_coarse hoặc unknown; relative_day là ước lượng. |
| price_vnd_raw | string nullable | Giá trị crawler nguyên bản của price_vnd; giữ để đối chiếu, không tự coi là đã sạch. |
| area_m2_raw | string nullable | Giá trị crawler nguyên bản của area_m2; giữ để đối chiếu, không tự coi là đã sạch. |
| bedrooms_raw | string nullable | Giá trị crawler nguyên bản của bedrooms; giữ để đối chiếu, không tự coi là đã sạch. |
| bathrooms_raw | string nullable | Giá trị crawler nguyên bản của bathrooms; giữ để đối chiếu, không tự coi là đã sạch. |
| quality_flags_raw | string nullable | Giá trị crawler nguyên bản của quality_flags; giữ để đối chiếu, không tự coi là đã sạch. |
| district_normalized | string nullable | Bỏ tiền tố Q./H./Quận/Huyện và chuẩn hóa khoảng trắng; không chuyển địa giới. |
| ward_normalized | string nullable | Bỏ tiền tố P./X./Phường/Xã; không suy ra mã hành chính. |
| administrative_reference | string nullable | source_labels_no_boundary_remapping; phạm vi địa danh theo nguồn. |
| property_type | string nullable | apartment khi URL thuộc category nguồn bán căn hộ; chưa phải xác minh loại nhà thực tế. |
| property_type_basis | string nullable | source_url_category hoặc unknown. |
| detail_available | boolean nullable | true khi ID nằm trong file sample detail được cung cấp. |
| detail_provenance | string nullable | Tên phạm vi sample được cung cấp hoặc not_supplied; không giả tạo timestamp detail. |
| bedrooms_basis | string nullable | listing_card, detail_sample hoặc missing; nguồn của số phòng ngủ. |
| bathrooms_basis | string nullable | listing_card, detail_sample hoặc missing; nguồn của số phòng tắm. |
| duplicate_group_id | string nullable | Housing D2: nhóm liên thông ID/URL và signature đủ title/địa điểm/diện tích, bedrooms bổ trợ. Dùng làm group chia tập cho M5, không làm feature hoặc ID căn vật lý. Ổn định khi raw/membership không đổi và độc lập thứ tự dòng; đổi membership có thể đổi ID. Salary: nhóm nghi lặp theo policy v2 cũ. |
| status | string nullable | Housing: accepted/review/excluded theo D1 và D2; nghi trùng hoặc signature mâu thuẫn giữ review, chỉ exact duplicate được loại tự động. Salary v2: accepted nếu không ngoài Hà Nội và có nhãn lương; excluded chỉ vì hai điều kiện. Không phải chứng nhận sự thật. |
| primary_reason | string nullable | Housing: reason chữ cái trong lớp hard/review. Salary: outside_hanoi ưu tiên, sau đó missing_salary_label; dùng đối soát không cộng trùng. |
| reason_codes | string nullable | Tất cả lý do excluded/review ngăn bằng ;. Hard exclusion ưu tiên hơn review. |

## Salary

| Cột | Kiểu lưu | Ý nghĩa và quy tắc |
|---|---|---|
| job_id | string nullable | ID tin tuyển dụng, chuỗi; không đồng nghĩa một vị trí tuyển dụng duy nhất. |
| source | string nullable | Nguồn dữ liệu; batdongsan.com.vn hoặc topcv, không phải nguồn được suy ra từ nội dung. |
| source_url | string nullable | URL trang tin nguyên bản để truy xuất nguồn. |
| collected_at | string nullable | Housing: timestamp chuẩn UTC. Salary: giá trị raw từ crawler được giữ nguyên. |
| job_title | string nullable | Chức danh raw được giữ nguyên; không tự coi chức danh là ngành của doanh nghiệp. |
| company | string nullable | Tên công ty raw được giữ nguyên. |
| location | string nullable | Địa điểm raw của job, có thể nhiều nơi hoặc bị rút gọn. |
| experience | string nullable | Yêu cầu kinh nghiệm raw; dùng cùng cận tháng và cờ bao gồm cận. |
| salary_text | string nullable | Chuỗi lương quảng cáo raw, không phải lương thực nhận. |
| posted_text | string nullable | Nhãn thời gian đăng job raw. |
| input_row | integer nullable | Số dòng trong CSV input gồm header ở dòng 1; khóa đối soát một lần xuất. |
| record_id | string nullable | Khóa lineage dataset:source:ID:input_row, duy nhất trong snapshot; không dùng làm ID thực thể lâu dài. |
| canonical_url | string nullable | URL đã kiểm tra host và loại query/fragment; dùng kiểm tra trùng. |
| collected_at_utc | string nullable | Thời điểm quan sát theo UTC; housing giữ nguyên raw, salary chuyển từ collected_at có timezone. |
| posted_date | string nullable | Ngày nguồn ghi rõ hoặc ước lượng từ nhãn ngày và ngày crawl ở UTC+7; chưa rõ thì trống. |
| posted_date_precision | string nullable | source_day, relative_day, relative_coarse hoặc unknown; relative_day là ước lượng. |
| location_normalized | string nullable | Địa điểm job chuẩn khoảng trắng/alias Hà Nội và bỏ nhãn (mới); giữ raw location để đối chiếu. |
| is_hanoi | boolean nullable | true: Hà Nội xuất hiện rõ; false: địa phương khác xác định; trống: chưa rõ. |
| is_multi_location | boolean nullable | true khi có nhiều nơi hoặc phần địa điểm bị ẩn; không xác định đầy đủ nơi làm việc. |
| experience_min_months | decimal nullable | Cận dưới kinh nghiệm đổi sang tháng; Không yêu cầu có min=0 và max trống. |
| experience_max_months | decimal nullable | Cận trên kinh nghiệm theo tháng nếu có. |
| experience_min_inclusive | boolean nullable | Cận dưới có bao gồm giá trị biên không; cần đọc cùng experience raw. |
| experience_max_inclusive | boolean nullable | Cận trên có bao gồm giá trị biên không. |
| is_entry_level | boolean nullable | Khoảng yêu cầu giao với [0,12] tháng; xử lý cận mở. Không suy từ job_title. |
| is_initial_year_reference | boolean nullable | Nhãn tham chiếu 0–12 tháng, cùng nghĩa is_entry_level; không dùng loại dòng. |
| has_salary_label | boolean nullable | Có số tiền kèm đơn vị tiền trong salary_text, kể cả 0, ngoại tệ, lương giờ/ngày hoặc chuỗi chưa parse được. Thỏa thuận/không lương không có số tiền = false. |
| is_eligible | boolean nullable | Salary v2: is_hanoi không phải false AND has_salary_label=true. Không phụ thuộc kinh nghiệm hoặc cảnh báo QA. |
| needs_review | boolean nullable | Có cảnh báo cần xem xét trong review_flags. Với salary, dòng vẫn ở clean nếu đạt đúng hai điều kiện lọc. |
| review_flags | string nullable | Cảnh báo salary về địa điểm chưa rõ, provenance, chức danh/kinh nghiệm, trùng, đơn vị hoặc parse; không làm loại dòng. |
| salary_min | decimal nullable | Cận dưới số tiền quảng cáo theo salary_currency/salary_period nguyên bản. |
| salary_max | decimal nullable | Cận trên số tiền quảng cáo theo đơn vị nguyên bản; thiếu cận giữ trống. |
| salary_currency | string nullable | VND, USD, EUR hoặc trống; đơn vị triệu/tr/nghìn/k/tỷ của TopCV suy luận VND. |
| salary_period | string nullable | month, year, day, hour hoặc trống khi chưa rõ/mâu thuẫn. |
| salary_period_basis | string nullable | explicit nếu chuỗi ghi kỳ; assumed_month nếu thiếu kỳ, kể cả khi policy không cho dùng giả định. |
| salary_type | string nullable | base, total, commission, negotiable hoặc unknown; chỉ phân loại từ salary_text. |
| salary_tax_basis | string nullable | net, gross hoặc unknown; không tính chuyển gross/net. |
| salary_bound_type | string nullable | closed (bao gồm điểm), lower_only, upper_only hoặc missing. |
| salary_min_inclusive | boolean nullable | false cho trên/hơn; true cho từ hoặc cận khoảng; trống khi thiếu cận. |
| salary_max_inclusive | boolean nullable | false cho dưới; true cho tới hoặc cận khoảng; trống khi thiếu cận. |
| salary_min_vnd_month | decimal nullable | Cận dưới chuẩn VND/tháng; VND/năm chia 12; ngoại tệ/ngày/giờ chưa quy đổi giữ trống. |
| salary_max_vnd_month | decimal nullable | Cận trên chuẩn VND/tháng; quy tắc giống cận dưới. |
| salary_avg_vnd_month | decimal nullable | Trung điểm hai cận VND/tháng khi đủ cận. Không phải trung bình thực tế hay lương net. |
| salary_conversion_basis | string nullable | Cơ sở quy đổi annual_divided_by_12, vnd_month_explicit/assumed_month hoặc unavailable. |
| occupation_group | string nullable | Gợi ý nhóm nghề theo từ khóa chức danh; nhiều nhóm khớp hoặc không khớp thì unknown. |
| occupation_basis | string nullable | title_keyword hoặc unresolved. Cần rà soát trước khi coi như nhãn chính thức. |
| industry | string nullable | unknown: ngành doanh nghiệp không nằm trong dữ liệu đã thu; không dùng occupation_group thay thế. |
| duplicate_group_id | string nullable | Housing D2: nhóm liên thông ID/URL và signature đủ title/địa điểm/diện tích, bedrooms bổ trợ. Dùng làm group chia tập cho M5, không làm feature hoặc ID căn vật lý. Ổn định khi raw/membership không đổi và độc lập thứ tự dòng; đổi membership có thể đổi ID. Salary: nhóm nghi lặp theo policy v2 cũ. |
| quality_flags | string nullable | Danh sách cờ ngăn bằng ;, gồm lý do review và thông tin. D1: title_*_mentioned/upstream_*_reclassified/qa_evidence_recorded là thông tin; reason_codes mới quyết định review housing. Các cờ có thể chồng lấn. |
| status | string nullable | Housing: accepted/review/excluded theo D1 và D2; nghi trùng hoặc signature mâu thuẫn giữ review, chỉ exact duplicate được loại tự động. Salary v2: accepted nếu không ngoài Hà Nội và có nhãn lương; excluded chỉ vì hai điều kiện. Không phải chứng nhận sự thật. |
| primary_reason | string nullable | Housing: reason chữ cái trong lớp hard/review. Salary: outside_hanoi ưu tiên, sau đó missing_salary_label; dùng đối soát không cộng trùng. |
| reason_codes | string nullable | Tất cả lý do excluded/review ngăn bằng ;. Hard exclusion ưu tiên hơn review. |
