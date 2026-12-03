# Housing-Affordability-for-Fresh-Graduates-in-Hanoi

## Chạy crawler căn hộ Hà Nội

Từ thư mục gốc của repo, cài thư viện và chạy thử tối đa hai trang danh sách:

```powershell
python -m pip install -r requirements-requests.txt
python -B src/collection/housing_requests_crawler.py --config config/housing_requests.json --max-pages 2
```

Xem [báo cáo bàn giao H2](reports/housing_collection.md) để biết cấu hình, cách chạy tiếp từ checkpoint và giới hạn dữ liệu.
