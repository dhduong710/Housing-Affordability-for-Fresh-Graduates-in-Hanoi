# Mô phỏng mua nhà: tiền mặt và vay ngân hàng

Module `financial_simulator.py` ước tính sau bao nhiêu tháng tiết kiệm thì đủ
tiền mua một căn nhà, không vay ngân hàng.

- `simulate_cash_purchase(...)` trả về `{"months_to_buy": ..., "history": [...]}`.
- `calculate_months_to_buy(...)` chỉ trả về số tháng (hoặc `None`).

## Đầu vào

| Tham số | Ý nghĩa | Mặc định |
|---|---|---|
| `house_price` | Giá nhà hiện tại (VND, > 0) | bắt buộc |
| `monthly_income` | Thu nhập thực nhận mỗi tháng (VND) | bắt buộc |
| `monthly_expense` | Chi tiêu mỗi tháng (VND) | bắt buộc |
| `initial_savings` | Tiền tiết kiệm ban đầu (VND) | bắt buộc |
| `max_months` | Số tháng tối đa khảo sát | 600 (50 năm) |
| `transaction_fee` | Phí giao dịch cố định khi mua (VND) | 0 |
| `transaction_fee_rate` | Phí theo tỷ lệ giá nhà ở tháng mua (0.005 = 0,5%); không dùng cùng `transaction_fee` | 0 |
| `annual_savings_rate` | Lãi suất tiết kiệm/năm, dạng thập phân (0.06 = 6%) | 0 |
| `annual_salary_growth` | Tốc độ tăng lương/năm | 0 |
| `annual_house_price_growth` | Tốc độ tăng giá nhà/năm | 0 |
| `annual_expense_growth` | Tốc độ tăng chi tiêu/năm (ví dụ lạm phát) | 0 |
| `reserve` | Quỹ dự phòng phải còn lại sau khi mua (VND) | 0 |

## Giả định

1. **Đơn vị tiền:** mọi khoản tiền là số nguyên VND, không âm. Số thực, `True`/`False`
   bị từ chối (`TypeError`); số âm bị từ chối (`ValueError`).
2. **Dòng tiền cuối tháng:** tháng 0 là thời điểm bắt đầu, chỉ có tiền tiết kiệm
   ban đầu. Từ tháng 1, lãi, lương và chi tiêu được cộng/trừ vào cuối mỗi tháng.
3. **Lãi tiết kiệm:** lãi tháng = số dư đầu tháng × lãi suất năm / 12 (lãi kép theo
   tháng). Chỉ tính trên số dư dương; số dư âm không phát sinh lãi.
4. **Làm tròn:** lãi, lương sau khi tăng và giá nhà được làm tròn đến 1 VND theo kiểu
   ROUND_HALF_UP (0,5 làm tròn lên), dùng `Decimal` để tránh sai số dấu phẩy động.
5. **Tăng lương và chi tiêu theo bậc:** giữ nguyên trong 12 tháng đầu, tăng ở tháng 13,
   25, 37… Lương tháng m = lương ban đầu × (1 + tăng lương)^((m − 1) // 12); chi tiêu
   tính cùng cách với `annual_expense_growth` (10 triệu, 3%/năm → tháng 12: 10 triệu,
   tháng 13: 10,3 triệu). Mức tăng 0 cho đúng kết quả cũ.
6. **Giá nhà tăng liên tục theo tháng:** giá tháng m = giá ban đầu × (1 + tăng giá)^(m / 12).
   Ví dụ 1.200 VND tăng 21%/năm → tháng 12: 1.452, tháng 24: 1.757.
7. **Mục tiêu mua:** cần có giá nhà tại tháng đó + phí giao dịch của tháng đó + quỹ dự
   phòng. Phí có thể cố định hoặc bằng tỷ lệ × giá tháng đó (0,5% của 4 tỷ là 20 triệu,
   của 8 tỷ là 40 triệu). Tháng mua là tháng đầu tiên số dư ≥ mục tiêu (có thể là tháng 0).
   Quỹ dự phòng vẫn nằm trong số dư để tính lãi trước khi mua, và được giữ lại sau khi mua.
8. **Giới hạn thời gian:** nếu hết `max_months` mà chưa đủ tiền thì trả về `None`.
   `None` chỉ có nghĩa "không mua được trong khoảng thời gian và giả định đã chọn".
9. **Lịch sử:** mỗi tháng một dòng gồm `month`, `income`, `expense`, `interest`,
   `savings`, `house_price`, `transaction_fee`, `target_price`. Mua được ở tháng m thì có m + 1 dòng;
   trả về `None` thì có `max_months` + 1 dòng.
10. **Số dư âm:** khi chi tiêu lớn hơn thu nhập, số dư có thể âm. Đây chỉ là kết quả
    phép tính dòng tiền, không mô phỏng khoản vay hay khả năng chi tiêu thực tế: không
    tính lãi vay tiêu dùng và số âm không được coi là tiền để mua nhà. App hiện cảnh báo.

## Khác biệt so với công thức trong kế hoạch nhóm

Công thức ban đầu: *tiết kiệm tháng này = tiết kiệm tháng trước + lương − chi tiêu*,
với giá nhà, lương và chi tiêu cố định. Phiên bản hiện tại giữ nguyên công thức đó khi
mọi tham số tùy chọn bằng 0, và mở rộng thêm:

- cộng lãi tiết kiệm (chỉ trên số dư dương);
- lương tăng theo bậc mỗi 12 tháng;
- giá nhà tăng dần theo tháng;
- chi tiêu tăng theo bậc mỗi 12 tháng (tùy chọn);
- cộng phí giao dịch vào mục tiêu cần đạt (cố định hoặc theo giá tháng mua);
- giữ lại quỹ dự phòng sau khi mua (mặc định 0);
- trả về lịch sử từng tháng để vẽ biểu đồ.

Vay ngân hàng được mô phỏng riêng trong `mortgage.py`, ba kịch bản và giá nhà từ mô hình
ML trong `scenarios.py` (xem các phần dưới). Chưa mô phỏng: thuế, bảo hiểm, dòng tiền sau khi mua.

## Mua nhà có vay ngân hàng (`mortgage.py`)

- `monthly_payment(principal, annual_rate, months)`: khoản trả góp đều mỗi tháng.
- `build_repayment_schedule(principal, rate_schedule, months, method)`: lịch trả nợ
  từng tháng (`payment`, `interest`, `principal`, `balance`).
- `simulate_home_purchase(...)`: nhận các tham số của `simulate_cash_purchase` và thêm
  thông tin khoản vay, trả về 3 mốc thời gian, chi tiết khoản vay và lịch sử tiết kiệm.

### Tham số thêm

| Tham số | Ý nghĩa | Mặc định |
|---|---|---|
| `down_payment_ratio` | Tỷ lệ trả trước **tối thiểu** trên giá nhà, trong (0, 1] | bắt buộc |
| `down_payment_mode` | `"minimum"`: dùng hết tiền có để trả trước (vay ít nhất); `"fixed"`: luôn trả đúng tỷ lệ | `"minimum"` |
| `reserve` | Quỹ dự phòng giữ lại sau khi mua, không dùng để trả trước (VND) | 0 |
| `loan_term_months` | Kỳ hạn vay (tháng) | bắt buộc |
| `rate_schedule` | Lịch lãi suất năm theo giai đoạn, ví dụ `[(12, 0.065), (None, 0.10)]` | bắt buộc |
| `repayment_method` | `"annuity"` (trả góp đều) hoặc `"declining"` (dư nợ giảm dần) | `"annuity"` |
| `max_dti` | Ngưỡng nợ trên thu nhập: khoản trả cao nhất / thu nhập tháng | 0.43 |
| `min_monthly_buffer` | Tiền tối thiểu còn lại mỗi tháng sau chi tiêu và trả nợ (VND) | 0 |

### Công thức và giả định

1. **Trả góp đều (annuity):** A = L × r / [1 − (1 + r)^(−n)], với r = lãi năm / 12;
   nếu r = 0 thì A = L / n. Ví dụ vay 2,1 tỷ, 20 năm, 9%/năm: khoảng 18.894.245 VND/tháng.
2. **Dư nợ giảm dần (declining):** gốc trả đều L / n mỗi tháng, lãi tính trên dư nợ còn
   lại, nên (khi lãi không đổi) tháng đầu trả nhiều nhất. Theo Vietnamnet (13/03/2026), các ngân hàng thường
   dùng cách này. Cùng ví dụ: tháng đầu 24.500.000, tháng cuối 8.815.625 VND.
3. **Lãi theo giai đoạn:** lãi ưu đãi áp dụng trong số tháng đã khai báo; lãi của giai
   đoạn cuối kéo dài đến hết kỳ hạn. Với annuity, khi lãi đổi thì khoản trả được tính
   lại theo dư nợ và số tháng còn lại (ví dụ trên với 6,5% trong 12 tháng rồi 10%:
   15.657.036 → 20.086.927 VND/tháng).
4. **Làm tròn:** lãi và khoản trả làm tròn đến 1 VND (ROUND_HALF_UP). Tháng cuối trả nốt
   phần chênh lệch để dư nợ về đúng 0.
5. **Ba mốc thời gian.** Gọi vốn khả dụng A = max(0, tiết kiệm − phí − quỹ dự phòng).
   - `cash`: đủ tiền mua bằng tiền mặt và giữ dự phòng (giá + phí + quỹ dự phòng),
     giống `simulate_cash_purchase`.
   - `down_payment`: A ≥ tỷ lệ tối thiểu × giá tháng đó.
   - `affordable_loan` (trên app ghi "Đạt điều kiện trả nợ mô phỏng"): đã đủ trả trước
     tối thiểu; trả trước thực tế D = min(giá, A) ở chế độ `minimum` (mặc định), hoặc
     đúng tỷ lệ × giá ở chế độ `fixed`; khoản vay L = giá − D; khoản trả cao nhất của cả
     kỳ vay (tính cả sau khi hết ưu đãi) ≤ `max_dti` × thu nhập tháng đó, **và** thu nhập
     − chi tiêu − khoản trả cao nhất ≥ `min_monthly_buffer`. Đây chỉ là kiểm tra theo giả
     định, chưa xét hồ sơ, tuổi, định giá, hạn mức và phê duyệt của ngân hàng.
   - Nếu tháng đó đã đủ tiền mua thẳng (hoặc khoản vay bằng 0) thì tính là mua thẳng,
     không lập lịch trả nợ.
6. **Thận trọng về thu nhập:** khả năng trả nợ được kiểm tra bằng thu nhập ở tháng mua,
   không tính trước các lần tăng lương sau này.
7. **Trạng thái mốc vay:** `reached` (đạt), `cash_first` (đủ tiền mua thẳng trước hoặc
   cùng tháng với lúc khoản vay đạt điều kiện, nên không vay; app ghi "Mua thẳng trước"),
   `not_reached` (không đạt trong `max_months`; không có nghĩa là không bao giờ).
8. **Giá trị khoản vay:** khoản vay = giá nhà − tiền trả trước thực tế. Mô hình chưa tính giá định
   giá của ngân hàng, hạn mức tối đa, phí trả nợ trước hạn, thuế và bảo hiểm.

### Nguồn tham khảo ngưỡng DTI

Không tìm thấy quy định của Ngân hàng Nhà nước về trần DTI cho vay mua nhà cá nhân.
Mức mặc định 43% lấy theo VPBank (DTI trên 43% phải bổ sung hồ sơ); 36% là mức
"năng lực tài chính tốt" theo VPBank; 50% là mức tối đa chuyên gia khuyên trên báo
Tiền Phong (04/10/2026). Đây là giả định, có thể chỉnh khi chạy kịch bản.

## Ba kịch bản (`scenarios.py`)

Số liệu của 3 kịch bản nằm trong `config/simulation_scenarios.csv`. Mỗi dòng là một cặp
(kịch bản, tham số), với các cột giống file `financial_assumptions.csv` mà M2 dự kiến giao:
`scenario_id, parameter, value, unit, observed/assumed, source/date, notes`. Khi có file
của M2 cùng định dạng, chỉ cần truyền đường dẫn mới vào `load_scenarios(path)`.

- `load_scenarios(path)`: đọc và kiểm tra bảng, đổi phần trăm thành số thập phân (7 → 0.07).
- `scenario_prices(prediction, manual_price)`: giá nhà của từng kịch bản. Nếu nhập giá tay
  thì cả 3 kịch bản dùng giá đó. Nếu không, lấy từ kết quả `predict_price` của M5:
  thận trọng = `sensitivity_high_vnd`, cơ sở = `price_vnd`, lạc quan = `sensitivity_low_vnd`.
- `run_scenarios(prices, monthly_income, monthly_expense, initial_savings, **overrides)`:
  chạy `simulate_home_purchase` cho từng kịch bản. `overrides` áp dụng cho cả 3 kịch bản,
  ví dụ `repayment_method="declining"` hoặc `min_monthly_buffer=5_000_000`.
- `summary_rows(results)`: bảng tóm tắt 3 mốc thời gian và khoản vay của từng kịch bản.

| Tham số | Thận trọng | Cơ sở | Lạc quan |
|---|---|---|---|
| Tăng lương/năm | 3% | 7% | 10% |
| Tăng giá nhà/năm | 10% | 5% | 2% |
| Lãi tiết kiệm/năm | 5,4% | 6,5% | 7,0% |
| Tỷ lệ trả trước | 40% | 30% | 20% |
| Kỳ hạn vay | 25 năm | 25 năm | 25 năm |
| Lãi vay | 9% trong 12 tháng, sau đó 11,5% | 6,5% trong 12 tháng, sau đó 10,75% | 6,5% trong 12 tháng, sau đó 9% |
| Ngưỡng DTI | 36% | 43% | 50% |
| Lệ phí trước bạ | 0,5% | 0,5% | 0,5% |
| Giá nhà từ mô hình | mức cao | mức giữa | mức thấp |

Nguồn và ghi chú của từng con số nằm trong file CSV. Dòng ghi `assumed` là giả định của
nhóm, không phải dự báo.

1. **Tài chính người dùng:** thu nhập, chi tiêu, mức tăng chi tiêu (`annual_expense_growth`,
   mặc định 0) và tiết kiệm ban đầu do người dùng nhập, giống nhau ở cả 3 kịch bản.
2. **Lệ phí trước bạ:** 0,5% × giá nhà ở tháng mua (Nghị định 10/2022/NĐ-CP, Điều 8),
   truyền vào simulator bằng `transaction_fee_rate`. Chưa tính các chi phí mua nhà khác.
3. **Giá cao/thấp của mô hình** không phải khoảng tin cậy, chỉ dùng để phân tích kịch bản
   (theo `README_ML_FINAL.md`).
4. **Cách trả nợ** không thuộc kịch bản: mặc định trả góp đều, đổi được bằng `overrides`.
5. Kết quả là ước tính theo giả định, không phải ngày mua nhà chắc chắn hay cam kết duyệt
   vay của ngân hàng.

Ví dụ: nhập tay giá 3 tỷ, thu nhập 50 triệu, chi tiêu 15 triệu, tiết kiệm 200 triệu.

| Mốc | Thận trọng | Cơ sở | Lạc quan |
|---|---|---|---|
| Đủ trả trước tối thiểu | tháng 35 | tháng 21 | tháng 12 |
| Đạt điều kiện trả nợ mô phỏng | tháng 60 | tháng 21 | tháng 12 |
| Đủ tiền mua tiền mặt | tháng 163 | tháng 71 | tháng 58 |

## App (`app.py`)

Trang Streamlit ở thư mục gốc repo, dùng mô hình M5-v2 (`src.modeling_v2.predict`), ba kịch
bản ở trên và các hàm hiển thị trong `dashboard.py`.

```powershell
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe -m pip install -r requirements-app.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

- **Thanh bên:** (1) căn hộ: chọn quận, phường, diện tích, số phòng để mô hình dự đoán giá,
  hoặc tự nhập giá; (2) thu nhập thực nhận, chi tiêu, chi tiêu tăng mỗi năm, tiền tiết kiệm;
  (3) giả định kịch bản cơ sở: lương tăng, giá nhà tăng, trả trước tối thiểu, kỳ hạn vay, lãi
  ưu đãi và số tháng ưu đãi, lãi sau ưu đãi, ngưỡng DTI, lãi tiết kiệm, lệ phí khi mua. Mặc định là số trong file cấu hình; nút "Về mặc định" đặt lại.
  Kịch bản thận trọng và lạc quan giữ nguyên để so sánh; (4) tùy chọn: cách trả trước (dùng
  hết tiền có, mặc định; hoặc đúng tỷ lệ tối thiểu), quỹ dự phòng, cách trả nợ, lãi sau
  ưu đãi cao hơn dự kiến (kiểm tra sức chịu đựng, cả 3 kịch bản), tiền tối thiểu còn lại mỗi
  tháng, số năm mô phỏng (mặc định 30). Mục (2)–(4) nằm trong một form: sửa nhiều ô rồi bấm
  "Tính toán" một lần mới tính lại; mục (1) cập nhật ngay để danh sách phường theo đúng quận.
- **Đầu trang:** thanh đỏ HUST · SOICT · IT4142E và tên đề tài, rồi 3 tab: lập kế hoạch mua
  nhà; khám phá dữ liệu (hình và số liệu EDA của M4, hiển thị nguyên bản); mô hình & đánh giá
  (đọc `models/v2/model_metadata.json` và các file trong `results/` của M5, không tính lại).
  Màu đỏ `#a6192e` và vàng `#f2c75c` là màu tự chọn gần với nhận diện HUST, không phải mã màu
  chính thức.
- **Tab lập kế hoạch:** câu trả lời của kịch bản cơ sở bằng một con số to (ghi "giả định bạn chỉnh"
  khi đã đổi giả định); giá mức cao/giữa/thấp; 3 thẻ thời gian (đạt điều kiện trả nợ mô phỏng,
  đủ trả trước, mua thẳng); cảnh báo khi thu nhập không lớn hơn chi tiêu hoặc tiền tiết kiệm
  bị âm. Mỗi kịch bản có: khoản vay ở tháng mua (giá, trả trước tối thiểu và thực tế, lệ phí,
  khoản vay, trả tháng đầu và cao nhất, DTI, tiền dư) hoặc lý do chưa vay được (điều kiện nào
  chưa đạt); biểu đồ tiền tiết kiệm so với số tiền cần có; biểu đồ thu nhập so với trần trả nợ
  (DTI × thu nhập), trần theo tiền dư (thu nhập − chi tiêu − tiền dư tối thiểu) và khoản trả
  góp cao nhất nếu mua ở tháng đó (khoản vay = giá − vốn khả dụng); và biểu đồ gốc/lãi theo năm. Sai số mô hình, bảng so sánh, bảng trả nợ và giả định nằm trong các mục
  gập; giải thích ngắn nằm trong dấu (?) cạnh nhãn.
- **So sánh khu vực** (khi dùng giá mô hình): cùng diện tích và số phòng, mô hình định giá ở
  từng quận (phường có nhiều tin nhất trong dữ liệu huấn luyện; quận đang chọn dùng phường bạn
  chọn), rồi chạy kịch bản cơ sở: thời gian đủ trả trước, đạt điều kiện trả nợ, mua thẳng và thu
  nhập tối thiểu (DTI) để vay ngay khi chỉ trả trước mức tối thiểu (khoản trả cao nhất ÷
  ngưỡng DTI). Trên biểu đồ, chấm đặc là đã đạt, vòng rỗng ở mốc cuối là chưa đạt trong thời
  gian mô phỏng; không có chấm "đạt điều kiện trả nợ" nghĩa là mua thẳng trước. Quận mô hình
  báo ít dữ liệu bị bỏ qua. Phần này chỉ tính khi bấm "Tính so sánh khu vực" (mất vài giây);
  khi thông số đổi, kết quả cũ bị ẩn và app nhắc bấm tính lại.
- Nếu mô hình không tải được hoặc không dự đoán được (khu vực lạ, diện tích ngoài khoảng),
  app báo lỗi và chuyển sang ô nhập giá tay.
- Ý tưởng giao diện tham khảo từ các trang tính khả năng mua nhà (NerdWallet, Rocket
  Mortgage: câu trả lời nhanh ở đầu trang, bảng so sánh, DTI cạnh khoản trả) và trang tính
  lãi vay tiếng Việt (mecanik.dev, Báo Hà Tĩnh: thẻ tóm tắt, biểu đồ gốc/lãi, bảng trả nợ,
  thử lãi cao hơn 1–2 điểm).
- Giao diện theo phong cách shadcn/ui của
  [streamlit-shadcn-ui](https://github.com/ObservedObserver/streamlit-shadcn-ui), làm lại bằng
  theme có sẵn của Streamlit (không cài thêm thư viện), đặt trong `.streamlit/config.toml`:
  nền trắng, chữ gần đen `#09090b`, viền xám nhạt `#e4e4e7`; chỉ biểu đồ có màu (thận trọng
  cam `#f54900`, cơ sở đen `#18181b`, lạc quan xanh ngọc `#009689`). Font Be Vietnam Pro
  (Google Fonts, giấy phép OFL, thiết kế cho tiếng Việt; không có mạng thì dùng font hệ thống).

## Chạy kiểm thử

Từ thư mục gốc của repository (PowerShell):

```powershell
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_simulation*.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_mortgage.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_scenarios.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_dashboard.py" -v
```
