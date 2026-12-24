# H1. Báo cáo kiểm chứng tin rao căn hộ

Đợt đối chiếu ngày **01/12/2026** so sánh các tin trên Batdongsan.com.vn với dữ liệu thu ngày **04/11/2026**. [Bảng kiểm chứng](housing_manual_qa.csv) ghi kết luận tạm thời cho từng tin (`review_status=provisional`).

## Kết quả đối chiếu

| Kết luận | Mẫu ban đầu | Mẫu bổ sung từ nhóm đã qua lọc | Tổng | Ý nghĩa |
| --- | ---: | ---: | ---: | --- |
| Đủ căn cứ (`valid`) | 30 | 8 | 38 | Bằng chứng từ tin nguồn đủ để giữ cặp giá rao và diện tích. |
| Cần xem lại (`ambiguous`) | 17 | 7 | 24 | Cần làm rõ thông tin được ghi chú trước khi dùng giá hoặc đặc điểm của căn. |
| Giá không dùng được (`invalid`) | 3 | 1 | 4 | Tin thiếu giá rao cụ thể có thể dùng cho một căn riêng lẻ. |
| Không đối chiếu được (`unavailable`) | 0 | 0 | 0 | Không truy cập được bằng chứng cần thiết để kiểm chứng. |
| **Tổng** | **50** | **16** | **66** | |

Mỗi dòng ghi giá và diện tích khi thu thập, đường dẫn tin, thông tin hiển thị khi kiểm chứng và đề xuất xử lý. Chi tiết quan sát được lưu trong [nhật ký đối chiếu](housing_qa_live_observations.jsonl). Cùng một ID có thể hiển thị giá, diện tích hoặc ngày đăng khác sau khi người đăng cập nhật. Dùng bản thu ngày 04/11 làm mốc lịch sử.

## 24 tin cần xem lại, gộp thành 5 nhóm vấn đề

Bảng gồm 17 tin từ mẫu ban đầu và 7 tin từ mẫu bổ sung. Mỗi tin được tính một lần theo vấn đề chính tại thời điểm kiểm chứng. Mã trong phần dưới là mã liên quan của bộ lọc Mem 3. Một tin có thể mang nhiều mã hoặc chỉ được phát hiện khi mở trang nguồn. Bấm vào ID để mở tin hoặc xem [bảng kiểm chứng chi tiết](housing_manual_qa.csv) để đọc bằng chứng từng tin.

| Vấn đề chính | Số tin | ID tin |
| --- | ---: | --- |
| Giá hoặc diện tích thay đổi, mâu thuẫn | 9 | [46504576](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-nguyen-van-huyen-hanoi-signature/ban-gap-3pn-3wc-gia-sieu-hoi-30-ty-tai-so-6-cau-giay-ha-noi-pr46504576), [46495411](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-hoang-minh-giam-mandarin-garden/quy-view-cong-vien-gia-tot-chu-thien-chi-ban-som-pr46495411), [46502695](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-xuan-thuy-indochina-plaza-hanoi/gia-cuc-tot-iph-ban-3pn-2wc-117m2-co-slot-o-to-vinh-vien-tang-ep-tam-view-ac-biet-pr46502695), [46475433](https://batdongsan.com.vn/ban-can-ho-chung-cu-phuong-hoang-liet-rice-city-linh-dam/chinh-chu-ban-truc-12-toa-bac-69-8m2-2pn-2vs-ban-cong-b-n-full-noi-that-pr46475433), [46404494](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-dai-lo-thang-long-lumi-hanoi/ep-chu-ban-giai-toa-ap-luc-nhan-nha-t10-2026-2n2w-von-2-ty-nhan-nha-ngay-pr46404494), [46499253](https://batdongsan.com.vn/ban-can-ho-chung-cu-phuong-mai-dong-1-vinhomes-times-city-park-hill/ban-gap-57m-1pn-gia-sieu-re-4-95-ty-pr46499253), [45985609](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-xuan-dinh-chung-cu-789-xuan-dinh/ban-ch-toa-789-inh-62m2-chi-7-x-ty-tang-vip-lo-goc-view-cong-vien-full-noi-that-xin-pr45985609), [44691145](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-to-huu-the-charm-an-hung/quy-chuyen-nhuong-gia-tot-thang-12-2025-gia-thuc-khong-dang-ao-pr44691145), [46452405](https://batdongsan.com.vn/ban-can-ho-chung-cu-pho-hoang-dao-thuy-ha-noi-center-point/moi-gia-tot-ban-gap-3pn-2wc-dt-80m2-gia-7-9-ty-tang-trung-view-ong-nam-cc-hn-centerpoint-pr46452405) |
| Chưa xác định tổng giá của một căn | 9 | [46385925](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-quang-trung-the-vista-van-la/cuc-hiem-von-ban-au-tu-1-ty-so-huu-cao-cap-71m2-2pn-2vs-tai-ha-ong-pr46385925), [42151297](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-to-huu-the-pride/tong-hop-cac-2-pn-3pn-dang-giao-dich-tai-thang-2-2025-gia-cuc-tot-pr42151297), [46416122](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-ho-tung-mau-goldmark-city/cc-3pn-130m-dien-tich-rong-rai-full-noi-that-ep-vao-o-ngay-8ty-pr46416122), [46393610](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-xuan-dieu-d-le-roi-soleil/chinh-chu-chu-hongkong-ban-110m2-view-cao-17-ty-xx-leroi-soleil-pr46393610), [45194341](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-dai-lo-thang-long-imperia-sola-park/tong-hop-99-gia-tot-tai-the-mua-au-tu-hay-o-gia-chi-tu-74tr-m2-tai-smart-city-pr45194341), [46385906](https://batdongsan.com.vn/ban-can-ho-chung-cu-xa-an-khanh-4-moonlight-2-an-lac-green-symphony/tra-truoc-4-2-ty-co-ngay-90m2-3pn-huong-ong-nam-u-o-co-bon-tam-nam-view-biet-thu-cv-pr46385906), [46408058](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-ham-nghi-khu-do-thi-my-dinh-i/re-nhat-inh-ban-a4-k-t-inh-tu-liem-dt-95m2-3pn-chi-4-9ty-pr46408058), [46485790](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-quang-trung-the-vista-van-la/von-ban-au-chi-tu-900tr-so-huu-cao-cap-71m2-2pn-2vs-tai-tam-ha-ong-pr46485790), [46495001](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-do-muoi-mandarin-garden-3-yen-so/ra-mat-du-an-hoa-phat-3-on-gia-tu-6x-trieu-nam-canh-vanh-ai-3-0963-609-888-pr46495001) |
| Số phòng ngủ mâu thuẫn | 3 | [46270732](https://batdongsan.com.vn/ban-can-ho-chung-cu-phuong-van-quan-new-skyline/ban-goc-truc-04-thap-b-newsky-dien-tich-105m-2pn-1-full-o-lhcc-pr46270732), [36664877](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-me-tri-the-manor-ha-noi/chinh-gui-ban-3pn-cc-gia-cuc-ky-thien-chi-lh-0988288234-khong-chao-ao-cau-view-pr36664877), [41849825](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-huynh-van-nghe-le-grand-jardin-sai-dong/quy-chuyen-nhuong-gia-tot-nhat-du-an-jarin-tro-vay-ngan-hang-san-so-pr41849825) |
| Hai tin nghi trùng | 2 | [46393299](https://batdongsan.com.vn/ban-can-ho-chung-cu-pho-tran-quy-kien-7/chinh-chu-ban-chcc-tai-kien-pr46393299), [46393313](https://batdongsan.com.vn/ban-can-ho-chung-cu-pho-tran-quy-kien-7/chinh-chu-ban-chcc-tai-kien-pr46393313) |
| Chưa rõ loại căn có thuộc phạm vi nghiên cứu | 1 | [46038646](https://batdongsan.com.vn/ban-can-ho-chung-cu-duong-nguyen-trai-hanoi-seasons-garden/sieu-pham-sky-villa-600m-biet-thu-tren-khong-ang-cap-nhat-cao-xa-la-chinh-thuc-mo-ban-pr46038646) |
| **Tổng** | **24** | |

### Nhóm 1. Giá và diện tích lệch giữa các phần của tin hoặc giữa các lần thu

**Nguyên nhân từ tin thật.**

- **Nội dung thay đổi theo thời gian.** Tin `46504576` lưu **30 tỷ / 200 m²** trên thẻ và **50 tỷ / 400 m²** trong mẫu chi tiết cũ. Lần mở trang ngày 01/12 và lần chạy lại crawler ngày 02/12 đều thấy **70 tỷ / 400 m²**. Ba cặp số đến từ các bản lưu hoặc lần quan sát khác nhau.
- **Các phần của cùng một tin ghi khác nhau.** Với tin Rice City `46475433`, lần đối chiếu ngày 01/12 thấy thẻ ghi **5 tỷ / 68 m²**, còn mô tả nêu rõ **5,2 tỷ / 69,8 m²**. Tiêu đề cũng ghi 69,8 m². Chưa có bằng chứng cho thấy chênh lệch là do làm tròn.

**Mã `reason_codes` liên quan.**

- Khi **tiêu đề lệch thẻ tin**, dùng `title_card_price_mismatch`, `title_card_area_mismatch`.
- Khi **thẻ tin lệch trang chi tiết**, dùng `card_detail_price_mismatch`, `card_detail_area_mismatch`.

Bộ lọc gốc dùng ngưỡng chênh trên 1% với giá và trên 2% với diện tích. Muốn biết chênh lệch có phải do cập nhật tin hay không, cần đối chiếu thời điểm thu.

**Cách xử lý.**

1. Nếu số liệu thay đổi giữa các lần thu, lấy lại trang chi tiết, lưu **cặp giá và diện tích mới cùng ngày thu**, giữ bản cũ để đối chiếu. Với `46504576`, dùng **70 tỷ / 400 m²** cho bản cập nhật.
2. Nếu các phần của cùng một bản tin ghi khác nhau, ưu tiên **cả cặp giá và diện tích trong mô tả** khi mô tả ghi rõ tổng giá rao của một căn cụ thể. Với Rice City, dùng **5,2 tỷ / 69,8 m²** cho lần quan sát ngày 01/12. Nếu chưa xác định được cặp số hoặc thời điểm, giữ cờ cần xem lại.

### Nhóm 2. Con số trên tin chưa chắc là tổng giá của căn chính

**Nguyên nhân từ tin thật.**

- **Tin nêu nhiều khoản tiền khác nhau.** The Vista `46385925` ghi vốn ban đầu từ **1 tỷ** trong tiêu đề, còn thẻ hiển thị **6 tỷ / 71 m²**. Hai số nói về hai khoản khác nhau. Tin `45194341` ghi **“từ 58 triệu/m²”**, tức đơn giá khởi điểm.
- **Tiêu đề ghi giá ước chừng.** Tin `46408058` ghi **“6,x tỷ”**, còn thẻ ghi cụ thể **6,8 tỷ / 126 m²**. Mô tả cũng nói về một căn 126 m².
- **Mô tả nhắc nhiều căn.** Tin `46393610` có cụm **“chuỗi căn 3PN”**, còn tiêu đề và thẻ đều nêu **17 tỷ / 110 m²** cho căn chính. Một số tin khác liệt kê nhiều cặp giá và diện tích mà không chỉ rõ căn chính.

**Mã `reason_codes` liên quan.**

- `starting_price` là dấu hiệu giá khởi điểm. Bộ lọc gốc có thể bỏ sót cách viết như “từ 6,x tỷ”.
- `possible_multi_unit` là dấu hiệu rao nhiều căn. Bản gốc có thể gắn mã này chỉ vì tiêu đề có nhiều con số, kể cả khi một số là tiền trả trước. Bản gốc chưa có mã riêng cho khoản trả trước.

**Cách xử lý.**

1. Cột giá căn hộ chỉ nhận **tổng giá rao**. Giữ tiền trả trước và đơn giá trong nội dung gốc. Với The Vista, chỉ dùng **6 tỷ / 71 m²** khi xác định được giá đó thuộc căn 71 m².
2. Khi tiêu đề chỉ ghi ước chừng, dùng giá cụ thể trên thẻ nếu giá phù hợp với tiêu đề, thẻ và mô tả chỉ ra cùng một căn, và không có tổng giá khác mâu thuẫn. Theo cách này, đề xuất giữ **6,8 tỷ / 126 m²** cho `46408058`.
3. Nếu mô tả nhắc nhiều căn nhưng tiêu đề và thẻ cùng chỉ rõ một cặp giá và diện tích cho căn chính, giữ **một dòng** cho căn đó. Theo cách này, đề xuất giữ **17 tỷ / 110 m²** cho `46393610`. Nếu chưa gắn được cặp số với một căn cụ thể, giữ cờ cần xem lại.

### Nhóm 3. Số phòng ngủ khác nhau giữa nội dung tin và ô số phòng

**Nguyên nhân từ tin thật.** Tin `46270732` và `41849825` ghi **2PN + 1** trong tiêu đề hoặc mô tả, còn mục **“Đặc điểm bất động sản”** ghi **3 phòng ngủ**. Cụm “+1” nói đến một không gian phụ và có thể được ghi khác trong ô số phòng. Tin `36664877` ghi **3PN** ở tiêu đề, còn ô số phòng ghi **2PN**.

**Mã `reason_codes` liên quan.**

- `flex_room_count_requires_review` xuất hiện khi code đọc thấy cách ghi như “2PN + 1” trong tiêu đề.
- `title_card_bedrooms_mismatch` xuất hiện khi số phòng đọc từ tiêu đề khác số phòng trên thẻ. Tin `41849825` được code gốc cho qua vì khác biệt chỉ xuất hiện khi đọc mô tả.

**Cách xử lý.** Lấy số phòng từ trường **“Số phòng ngủ”** trong mục **“Đặc điểm bất động sản”** khi trường này ghi rõ. Kết quả đã chốt là `46270732` **3 phòng**, `36664877` **2 phòng**, `41849825` **3 phòng**.

### Nhóm 4. Cùng một căn có nhiều ID tin đăng

**Nguyên nhân từ tin thật.** Hai tin Trần Quý Kiên `46393299` và `46393313` có hai ID nhưng trùng tiêu đề, địa chỉ, mô tả và ba đường dẫn ảnh. Cả hai cùng ghi **5,5 tỷ / 62 m²** và đều thiếu số phòng ngủ trên thẻ.

**Mã `reason_codes` liên quan.** `suspected_same_entity` là mã nghi cùng một căn. Bộ lọc gốc bỏ qua việc so nhóm nếu thiếu một trường trong khóa so sánh, trong đó có số phòng ngủ. Vì vậy, hai tin này được xếp vào hai nhóm khác nhau dù có nhiều dấu hiệu trùng.

**Cách xử lý.**

1. Dùng địa chỉ, dự án, diện tích và dấu hiệu cụ thể như nội dung hoặc ảnh để nhóm tin nghi trùng. Số phòng ngủ là thông tin bổ trợ khi có. Chỉ trùng giá và diện tích chưa đủ để xác nhận cùng căn.
2. Khi đã xác nhận cùng căn, gộp thành **một dòng trong dữ liệu sạch**. Nếu tổng giá rao giống nhau thì giữ mức đó. Nếu khác nhau thì chọn **tổng giá rao thấp hơn** theo quy ước của dự án. Giữ mọi ID và giá gốc để đối chiếu. Nếu mới nghi trùng, xếp cùng nhóm và giữ cờ xem lại.

### Nhóm 5. Diện tích vượt ngưỡng kiểm tra

**Nguyên nhân và mã liên quan.** Tin Sky Villa `46038646` ghi **120 tỷ / 600 m²**, khớp khi đối chiếu. Code gắn `review_large_area` vì diện tích vượt ngưỡng **500 m²** của Mem 3.

**Cách xử lý.** Nếu xác nhận Sky Villa thuộc phạm vi căn hộ chung cư Hà Nội, giữ tin kèm cờ diện tích lớn. Nếu chưa rõ loại hình, giữ trong `review`.

## Các kết luận khác

- **Bốn tin thiếu giá dùng được (`invalid`).** Khi thu thập, `38247031`, `46475108` và `45430326` ghi giá thỏa thuận. Tin [46502081](https://batdongsan.com.vn/ban-can-ho-chung-cu-phuong-my-dinh-1-the-emerald/em-hue-dan-tong-hop-chuyen-nhuong-gia-tot-tai-thang-11-pr46502081) chỉ ghi giá khởi điểm theo số phòng ngủ và chưa xác nhận 5,7 tỷ là giá của một căn 80 m². Đề xuất loại bốn tin khỏi tập huấn luyện dự đoán giá.
- **Ba tin từng bị gắn cờ có căn cứ để giữ giá.** `43395288` có giá cao nhưng nguồn ghi rõ. Với `46254858`, giá 4,192 tỷ được làm tròn thành 4,19 tỷ trên thẻ. Với `46431110`, 5,650 tỷ và 5,65 tỷ biểu thị cùng một giá.

