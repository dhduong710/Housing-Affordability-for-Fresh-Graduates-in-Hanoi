# Housing Affordability for Fresh Graduates in Hanoi

Module dữ liệu tuyển dụng thu thẻ tin TopCV, lưu raw CSV cùng checkpoint phục vụ
resume, rồi dùng pandas bổ sung trường địa điểm, kinh nghiệm và lương cho phân tích.

| Tài liệu | Nội dung |
| --- | --- |
| [Môi trường](docs/environment.md) | Python, dependency và cấu hình chạy |
| [Collection](src/collection/README.md) | Luồng thu thập dữ liệu |
| [Crawler jobs](src/collection/jobs/README.md) | Chạy, resume, mở lượt quét và theo dõi tiến độ |
| [Schema jobs](docs/jobs_schema.md) | Raw CSV, checkpoint và các trường processed |
| [Preprocessing](src/preprocessing/README.md) | Chuẩn hóa và báo cáo chất lượng |
| [Báo cáo dữ liệu](reports/jobs_collection.md) | Các snapshot raw/processed và số liệu tại từng mốc đối chiếu |

Chạy các lệnh từ gốc repository bằng môi trường `.venv`.
Dataset raw nằm trong `data/raw/jobs/<run_id>/`, gồm `jobs_topcv.csv` và `checkpoint.json`.
CSV giữ dữ liệu tin; checkpoint v6 giữ thông tin phục hồi và mốc commit.
