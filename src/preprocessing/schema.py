"""Column descriptions used to generate the complete handoff data dictionary."""

DESCRIPTIONS = {
    'source_site': 'Tên nguồn housing trong snapshot gốc.',
    'source': 'Nguồn dữ liệu; batdongsan.com.vn hoặc topcv, không phải nguồn được suy ra từ nội dung.',
    'listing_id': 'ID tin nhà, chuỗi; không đồng nghĩa ID căn hộ vật lý.',
    'job_id': 'ID tin tuyển dụng, chuỗi; không đồng nghĩa một vị trí tuyển dụng duy nhất.',
    'source_url': 'URL trang tin nguyên bản để truy xuất nguồn.',
    'page_url': 'URL trang danh sách nơi crawler quan sát tin.',
    'canonical_url': 'URL đã kiểm tra host và loại query/fragment; dùng kiểm tra trùng.',
    'collected_at_utc': 'Thời điểm quan sát theo UTC; housing giữ nguyên raw, salary chuyển từ collected_at có timezone.',
    'collected_at': 'Housing: timestamp chuẩn UTC. Salary: giá trị raw từ crawler được giữ nguyên.',
    'title': 'Tiêu đề nhà đã chuẩn hóa Unicode và khoảng trắng.',
    'job_title': 'Chức danh raw được giữ nguyên; không tự coi chức danh là ngành của doanh nghiệp.',
    'company': 'Tên công ty raw được giữ nguyên.',
    'location': 'Địa điểm raw của job, có thể nhiều nơi hoặc bị rút gọn.',
    'experience': 'Yêu cầu kinh nghiệm raw; dùng cùng cận tháng và cờ bao gồm cận.',
    'salary_text': 'Chuỗi lương quảng cáo raw, không phải lương thực nhận.',
    'posted_text': 'Nhãn thời gian đăng job raw.',
    'price_text': 'Chuỗi tổng giá trên thẻ tin; giá thỏa thuận không được biến thành 0.',
    'area_text': 'Chuỗi diện tích trên thẻ tin, giữ bằng chứng đơn vị.',
    'price_per_m2_text': 'Giá/m² nguồn hiển thị nếu có; không phải giá tổng.',
    'bedrooms_text': 'Số phòng ngủ hiển thị trên thẻ tin.',
    'bathrooms_text': 'Số phòng tắm/WC hiển thị trên thẻ tin.',
    'location_text': 'Chuỗi địa điểm housing nguyên bản.',
    'description_text': 'Mô tả ngắn trên thẻ; không điền từ suy đoán khi thiếu.',
    'posted_date_text': 'Nhãn thời gian đăng nhà nguyên bản.',
    'price_vnd': 'Tổng giá quảng cáo phân tích lại từ price_text, VND, nullable, dương khi có.',
    'area_m2': 'Diện tích phân tích lại từ area_text, m², nullable, dương khi có.',
    'price_per_m2_million': 'price_vnd / area_m2 / 1e6, làm tròn 2 số lẻ; triệu VND/m²; phục vụ kiểm tra chất lượng.',
    'bedrooms': 'Số phòng ngủ nguyên dương; chỉ bổ sung từ detail khi thẻ thiếu và có bằng chứng.',
    'bathrooms': 'Số phòng tắm/WC nguyên dương; chính sách bổ sung giống bedrooms.',
    'district': 'Nhãn quận/huyện raw; không khẳng định là phiên bản địa giới hiện hành.',
    'ward': 'Nhãn phường/xã raw.',
    'district_normalized': 'Bỏ tiền tố Q./H./Quận/Huyện và chuẩn hóa khoảng trắng; không chuyển địa giới.',
    'ward_normalized': 'Bỏ tiền tố P./X./Phường/Xã; không suy ra mã hành chính.',
    'administrative_reference': 'source_labels_no_boundary_remapping; phạm vi địa danh theo nguồn.',
    'project_name': 'Tên dự án quan sát trong sample detail; missing ngoài vùng có thông tin.',
    'floor_text': 'Tầng theo trang detail nếu có; không suy ra từ tiêu đề.',
    'furniture_text': 'Nội thất do nguồn detail cung cấp.',
    'legal_status_text': 'Mô tả pháp lý của người đăng; chưa được xác minh pháp lý.',
    'house_direction_text': 'Hướng nhà theo detail.',
    'balcony_direction_text': 'Hướng ban công theo detail.',
    'detail_price_text': 'Giá raw từ detail, dùng phát hiện mâu thuẫn; không tự ghi đè giá thẻ.',
    'detail_area_text': 'Diện tích raw từ detail, dùng phát hiện mâu thuẫn.',
    'detail_bedrooms_text': 'Số phòng ngủ raw từ detail.',
    'detail_bathrooms_text': 'Số phòng tắm raw từ detail.',
    'detail_text': 'Mô tả dài raw trong sample detail; timestamp riêng chưa được cung cấp.',
    'input_row': 'Số dòng trong CSV input gồm header ở dòng 1; khóa đối soát một lần xuất.',
    'record_id': 'Khóa lineage dataset:source:ID:input_row, duy nhất trong snapshot; không dùng làm ID thực thể lâu dài.',
    'posted_date': 'Ngày nguồn ghi rõ hoặc ước lượng từ nhãn ngày và ngày crawl ở UTC+7; chưa rõ thì trống.',
    'posted_date_precision': 'source_day, relative_day, relative_coarse hoặc unknown; relative_day là ước lượng.',
    'detail_available': 'true khi ID nằm trong file sample detail được cung cấp.',
    'detail_provenance': 'Tên phạm vi sample được cung cấp hoặc not_supplied; không giả tạo timestamp detail.',
    'bedrooms_basis': 'listing_card, detail_sample hoặc missing; nguồn của số phòng ngủ.',
    'bathrooms_basis': 'listing_card, detail_sample hoặc missing; nguồn của số phòng tắm.',
    'property_type': 'apartment khi URL thuộc category nguồn bán căn hộ; chưa phải xác minh loại nhà thực tế.',
    'property_type_basis': 'source_url_category hoặc unknown.',
    'location_normalized': 'Địa điểm job chuẩn khoảng trắng/alias Hà Nội và bỏ nhãn (mới); giữ raw location để đối chiếu.',
    'is_hanoi': 'true: Hà Nội xuất hiện rõ; false: địa phương khác xác định; trống: chưa rõ.',
    'is_multi_location': 'true khi có nhiều nơi hoặc phần địa điểm bị ẩn; không xác định đầy đủ nơi làm việc.',
    'experience_min_months': 'Cận dưới kinh nghiệm đổi sang tháng; Không yêu cầu có min=0 và max trống.',
    'experience_max_months': 'Cận trên kinh nghiệm theo tháng nếu có.',
    'experience_min_inclusive': 'Cận dưới có bao gồm giá trị biên không; cần đọc cùng experience raw.',
    'experience_max_inclusive': 'Cận trên có bao gồm giá trị biên không.',
    'is_entry_level': 'Khoảng yêu cầu giao với [0,12] tháng; xử lý cận mở. Không suy từ job_title.',
    'is_initial_year_reference': 'Nhãn tham chiếu 0–12 tháng, cùng nghĩa is_entry_level; không dùng loại dòng.',
    'has_salary_label': 'Có số tiền kèm đơn vị tiền trong salary_text, kể cả 0, ngoại tệ, lương giờ/ngày hoặc chuỗi chưa parse được. Thỏa thuận/không lương không có số tiền = false.',
    'is_eligible': 'Salary v2: is_hanoi không phải false AND has_salary_label=true. Không phụ thuộc kinh nghiệm hoặc cảnh báo QA.',
    'needs_review': 'Có cảnh báo cần xem xét trong review_flags. Với salary, dòng vẫn ở clean nếu đạt đúng hai điều kiện lọc.',
    'review_flags': 'Cảnh báo salary về địa điểm chưa rõ, provenance, chức danh/kinh nghiệm, trùng, đơn vị hoặc parse; không làm loại dòng.',
    'salary_min': 'Cận dưới số tiền quảng cáo theo salary_currency/salary_period nguyên bản.',
    'salary_max': 'Cận trên số tiền quảng cáo theo đơn vị nguyên bản; thiếu cận giữ trống.',
    'salary_currency': 'VND, USD, EUR hoặc trống; đơn vị triệu/tr/nghìn/k/tỷ của TopCV suy luận VND.',
    'salary_period': 'month, year, day, hour hoặc trống khi chưa rõ/mâu thuẫn.',
    'salary_period_basis': 'explicit nếu chuỗi ghi kỳ; assumed_month nếu thiếu kỳ, kể cả khi policy không cho dùng giả định.',
    'salary_type': 'base, total, commission, negotiable hoặc unknown; chỉ phân loại từ salary_text.',
    'salary_tax_basis': 'net, gross hoặc unknown; không tính chuyển gross/net.',
    'salary_bound_type': 'closed (bao gồm điểm), lower_only, upper_only hoặc missing.',
    'salary_min_inclusive': 'false cho trên/hơn; true cho từ hoặc cận khoảng; trống khi thiếu cận.',
    'salary_max_inclusive': 'false cho dưới; true cho tới hoặc cận khoảng; trống khi thiếu cận.',
    'salary_min_vnd_month': 'Cận dưới chuẩn VND/tháng; VND/năm chia 12; ngoại tệ/ngày/giờ chưa quy đổi giữ trống.',
    'salary_max_vnd_month': 'Cận trên chuẩn VND/tháng; quy tắc giống cận dưới.',
    'salary_avg_vnd_month': 'Trung điểm hai cận VND/tháng khi đủ cận. Không phải trung bình thực tế hay lương net.',
    'salary_conversion_basis': 'Cơ sở quy đổi annual_divided_by_12, vnd_month_explicit/assumed_month hoặc unavailable.',
    'occupation_group': 'Gợi ý nhóm nghề theo từ khóa chức danh; nhiều nhóm khớp hoặc không khớp thì unknown.',
    'occupation_basis': 'title_keyword hoặc unresolved. Cần rà soát trước khi coi như nhãn chính thức.',
    'industry': 'unknown: ngành doanh nghiệp không nằm trong dữ liệu đã thu; không dùng occupation_group thay thế.',
    'duplicate_group_id': 'Housing D2: nhóm liên thông ID/URL và signature đủ title/địa điểm/diện tích, bedrooms bổ trợ. Dùng làm group chia tập cho M5, không làm feature hoặc ID căn vật lý. Ổn định khi raw/membership không đổi và độc lập thứ tự dòng; đổi membership có thể đổi ID. Salary: nhóm nghi lặp theo policy v2 cũ.',
    'quality_flags': 'Danh sách cờ ngăn bằng ;, gồm lý do review và thông tin. D1: title_*_mentioned/upstream_*_reclassified/qa_evidence_recorded là thông tin; reason_codes mới quyết định review housing. Các cờ có thể chồng lấn.',
    'status': 'Housing: accepted/review/excluded theo D1 và D2; nghi trùng hoặc signature mâu thuẫn giữ review, chỉ exact duplicate được loại tự động. Salary v2: accepted nếu không ngoài Hà Nội và có nhãn lương; excluded chỉ vì hai điều kiện. Không phải chứng nhận sự thật.',
    'primary_reason': 'Housing: reason chữ cái trong lớp hard/review. Salary: outside_hanoi ưu tiên, sau đó missing_salary_label; dùng đối soát không cộng trùng.',
    'reason_codes': 'Tất cả lý do excluded/review ngăn bằng ;. Hard exclusion ưu tiên hơn review.',
}

NUMERIC = {'price_vnd', 'area_m2', 'price_per_m2_million', 'salary_min', 'salary_max',
           'experience_min_months', 'experience_max_months', 'salary_min_vnd_month', 'salary_max_vnd_month', 'salary_avg_vnd_month'}
INTEGER = {'input_row', 'bedrooms', 'bathrooms'}
BOOLEAN = {'detail_available', 'is_hanoi', 'is_multi_location', 'is_entry_level', 'is_eligible',
           'is_initial_year_reference', 'has_salary_label', 'needs_review',
           'experience_min_inclusive', 'experience_max_inclusive', 'salary_min_inclusive', 'salary_max_inclusive'}


def dictionary(housing_columns, salary_columns):
    lines = ['# Data dictionary', '', 'Schema: dq-integration-v2. CSV UTF-8 BOM, LF; ô trống = chưa biết/không có, không phải 0. ID là chuỗi. Boolean là true/false/trống. Decimal xuất không qua float.', '',
             'data/processed chứa clean (status=accepted). reports/audit chứa annotated (toàn bộ dòng) và withheld (review/excluded), cùng schema; audit không push Git. Raw nằm riêng và không bị ghi đè.', '',
             'Các trường *_raw lưu giá trị crawler trước khi chuẩn hóa. Những cột raw dạng text giữ bằng chứng gốc. Chi tiết chính sách và nguồn trong config/quality_policy.json và README.md.', '',
             'Phiên bản dữ liệu và hash bàn giao nằm trong data/processed/dataset_manifest.json. Schema không đổi khi chỉ thay version dữ liệu hoặc chính sách có cùng cột. Reports/audit và nhật ký QA có thể tái tạo từ raw, code, policy và config/qa_findings.json.', '']
    for dataset, columns in [('Housing', housing_columns), ('Salary', salary_columns)]:
        lines += ['## ' + dataset, '', '| Cột | Kiểu lưu | Ý nghĩa và quy tắc |', '|---|---|---|']
        for key in columns:
            if key.endswith('_raw'):
                description = 'Giá trị crawler nguyên bản của ' + key[:-4] + '; giữ để đối chiếu, không tự coi là đã sạch.'
                dtype = 'string nullable'
            else:
                description = DESCRIPTIONS[key]
                dtype = 'decimal nullable' if key in NUMERIC else 'integer nullable' if key in INTEGER else 'boolean nullable' if key in BOOLEAN else 'string nullable'
            lines.append(f'| {key} | {dtype} | {description} |')
        lines += ['']
    return '\n'.join(lines)

