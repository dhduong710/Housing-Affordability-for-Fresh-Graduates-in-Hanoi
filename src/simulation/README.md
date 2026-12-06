# Mô phỏng mua nhà bằng tiền mặt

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
| `transaction_fee` | Phí giao dịch khi mua (VND) | 0 |
| `annual_savings_rate` | Lãi suất tiết kiệm/năm, dạng thập phân (0.06 = 6%) | 0 |
| `annual_salary_growth` | Tốc độ tăng lương/năm | 0 |
| `annual_house_price_growth` | Tốc độ tăng giá nhà/năm | 0 |

## Giả định

1. **Đơn vị tiền:** mọi khoản tiền là số nguyên VND, không âm. Số thực, `True`/`False`
   bị từ chối (`TypeError`); số âm bị từ chối (`ValueError`).
2. **Dòng tiền cuối tháng:** tháng 0 là thời điểm bắt đầu, chỉ có tiền tiết kiệm
   ban đầu. Từ tháng 1, lãi, lương và chi tiêu được cộng/trừ vào cuối mỗi tháng.
3. **Lãi tiết kiệm:** lãi tháng = số dư đầu tháng × lãi suất năm / 12 (lãi kép theo
   tháng). Chỉ tính trên số dư dương; số dư âm không phát sinh lãi.
4. **Làm tròn:** lãi, lương sau khi tăng và giá nhà được làm tròn đến 1 VND theo kiểu
   ROUND_HALF_UP (0,5 làm tròn lên), dùng `Decimal` để tránh sai số dấu phẩy động.
5. **Tăng lương theo bậc:** lương giữ nguyên trong 12 tháng đầu, tăng ở tháng 13,
   25, 37… Lương tháng m = lương ban đầu × (1 + tăng lương)^((m − 1) // 12).
6. **Giá nhà tăng liên tục theo tháng:** giá tháng m = giá ban đầu × (1 + tăng giá)^(m / 12).
   Ví dụ 1.200 VND tăng 21%/năm → tháng 12: 1.452, tháng 24: 1.757.
7. **Mục tiêu mua:** cần có giá nhà tại tháng đó + phí giao dịch. Tháng mua là tháng
   đầu tiên số dư ≥ mục tiêu (có thể là tháng 0).
8. **Giới hạn thời gian:** nếu hết `max_months` mà chưa đủ tiền thì trả về `None`.
   `None` chỉ có nghĩa "không mua được trong khoảng thời gian và giả định đã chọn".
9. **Lịch sử:** mỗi tháng một dòng gồm `month`, `income`, `expense`, `interest`,
   `savings`, `house_price`, `target_price`. Mua được ở tháng m thì có m + 1 dòng;
   trả về `None` thì có `max_months` + 1 dòng.
10. **Số dư âm:** khi chi tiêu lớn hơn thu nhập, số dư có thể âm. Đây chỉ là kết quả
    phép tính dòng tiền, không mô phỏng khoản vay hay khả năng chi tiêu thực tế.

## Khác biệt so với công thức trong kế hoạch nhóm

Công thức ban đầu: *tiết kiệm tháng này = tiết kiệm tháng trước + lương − chi tiêu*,
với giá nhà, lương và chi tiêu cố định. Phiên bản hiện tại giữ nguyên công thức đó khi
mọi tham số tùy chọn bằng 0, và mở rộng thêm:

- cộng lãi tiết kiệm (chỉ trên số dư dương);
- lương tăng theo bậc mỗi 12 tháng;
- giá nhà tăng dần theo tháng;
- cộng phí giao dịch vào mục tiêu cần đạt;
- trả về lịch sử từng tháng để vẽ biểu đồ.

Chưa mô phỏng: vay ngân hàng, lạm phát chi tiêu, thuế, biến động lãi suất, và giá nhà
từ mô hình ML (sẽ nối ở bước sau).

## Chạy kiểm thử

Từ thư mục gốc của repository (PowerShell):

```powershell
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_simulation*.py" -v
```
