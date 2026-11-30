# Dự báo biến động cổ phiếu FPT ở phiên kế tiếp bằng học máy và mô hình chuỗi thời gian

Đồ án môn CS114 của nhóm Lê Vũ Thiêm Hoàng (25520584), Nguyễn Tấn Dũng (25520367) và Lưu Hoàng Minh Duy (25520424).

## Kết quả chính

- **Nhánh 1 có MAE giá thấp hơn trong cả bốn cặp** trên 455 phiên Test. Khi bổ sung 10 biến ở Nhánh 2, tỷ lệ đúng hướng giữ nguyên ở XGBoost và cặp ARIMA/SARIMAX, giảm nhẹ ở Ridge và GRU.
- **ARIMA(0,0,0) được chọn để dự báo sau snapshot** nhờ RMSE log return CV thấp nhất (0,015860). Last-Close có MAE giá thấp nhất trên Test (1,1097 nghìn VND/cổ phiếu), còn XGBoost 32 biến có RMSE giá thấp nhất (1,5610).
- **XGBoost với bộ 38 biến đạt 55,00% đúng hướng** trong phân tích bổ sung. MAE giá là 1,1164 nghìn VND/cổ phiếu, cao hơn mức 1,1100 ở bộ 32 biến.

## Bài toán

Sau khi phiên t đóng cửa, mô hình dự báo lợi nhuận logarit phiên kế tiếp, `r = ln(C(t+1)/C(t))`. Từ một dự báo r, hệ thống tính **giá đóng cửa** bằng `C(t) × exp(r)` và **hướng biến động** bằng dấu của r (dương là tăng, âm là giảm, bằng 0 là đứng giá).

## Dữ liệu

| Nguồn | Phạm vi lưu | Vai trò |
|---|---|---|
| OHLCV FPT, Vietcap qua vnstock | 4.671 hàng từ 02/01/2007 đến 30/09/2025 | Tạo 32 biến giá, khối lượng và kỹ thuật từ 4.669 phiên sau lọc lịch HOSE. |
| VN-Index, DNSE và CafeF | 4.668 mức đóng cửa sau bổ sung 33 phiên và sửa 16 mức giá | Tính log return và độ biến động thị trường 20 phiên. |
| USD/VND, XAU/USD từ Investing.com | 4.893 quan sát tỷ giá và 4.858 quan sát vàng, 2007–30/09/2025 | Dùng tỷ giá và giá vàng quốc tế quy đổi sang VND/ounce. |
| CPI và GDP năm, World Bank WDI | 20 quan sát mỗi biến, 2005–2024 | Thêm lạm phát cả năm theo % và GDP danh nghĩa theo USD. |
| Kết quả kinh doanh quý FPT, Vietcap qua vnstock | 50 quý dùng trong nghiên cứu, 2013Q1–2025Q2 | Thêm doanh thu thuần, lợi nhuận gộp, EBIT và lợi nhuận sau thuế của cổ đông công ty mẹ. |

**Nhánh 1** dùng 32 biến FPT gồm 5 cột giá và khối lượng, 23 chỉ báo kỹ thuật và 4 đặc trưng nến. **Nhánh 2** dùng 42 biến gồm bộ 32, thêm 6 biến thị trường/vĩ mô và 4 chỉ tiêu tài chính quý. Nguồn ngày dùng sau một ngày lịch. Các nguồn quý và năm dùng độ trễ giả định tương ứng 45 và 180 ngày sau cuối kỳ. Mỗi phiên chỉ ghép giá trị nguồn đã khả dụng và còn trong giới hạn độ cũ. [Nguồn và cách xử lý](data/README.md) · [EDA và công thức đặc trưng](docs/EDA_VA_DAC_TRUNG.md)

## Thiết kế thực nghiệm

Các cấu hình dùng cùng **3.031 nhãn từ 07/08/2013 đến 30/09/2025**, sau khi đủ 42 biến và 60 phiên ngữ cảnh. Chia theo ngày mục tiêu, với **2.576 mẫu Train** đến 29/11/2023 và **455 mẫu Test** từ 30/11/2023.

- **Ridge, XGBoost và GRU** chạy trên cả 32 và 42 biến. Nhóm chọn siêu tham số của từng phương pháp ở Nhánh 1 qua `TimeSeriesSplit(n_splits=5, gap=1)` trên Train rồi dùng cùng thiết lập cho Nhánh 2. Hai cấu hình GRU trong bảng chính dùng cùng độ dài cửa sổ.
- **Last-Close** là mốc chung dùng giá hiện tại. Cặp **ARIMA/SARIMAX** dùng cùng bậc và tắt mùa vụ. ARIMA nhận chuỗi log return FPT. SARIMAX nhận chuỗi đó cùng 10 biến bổ trợ.
- GRU với cửa sổ còn lại và XGBoost 38 biến nằm trong phân tích bổ sung. Nhóm chọn cấu hình để dự báo sau snapshot theo RMSE log return trung bình trong các lượt CV của bảng chính.

## Bảng đối sánh chính

MAE giá tính bằng nghìn VND/cổ phiếu trên 455 phiên Test. Tỷ lệ đúng hướng tính trên 440 phiên thực tế đổi giá.

| Phương pháp | Đúng hướng Nhánh 1 | Đúng hướng Nhánh 2 | MAE giá Nhánh 1 | MAE giá Nhánh 2 |
|---|---:|---:|---:|---:|
| Last-Close (mốc chung) | 0,00% | 0,00% | 1,1097 | 1,1097 |
| Ridge | 48,41% | 47,27% | 1,1229 | 1,1517 |
| XGBoost | 52,95% | 52,95% | 1,1100 | 1,1167 |
| GRU (60 phiên) | 49,77% | 49,32% | 1,1114 | 1,1159 |
| ARIMA / SARIMAX | 52,27% | 52,27% | 1,1106 | 1,2753 |

Last-Close luôn dự báo đứng giá nên có độ đúng hướng 0,00% trên các phiên đổi giá. ARIMA và SARIMAX đều dự báo tăng trên toàn bộ Test, với mức biến động dự báo khác nhau.

![Kết quả đối sánh hai nhánh](figures/main_benchmark_metrics.png)

[Báo cáo thực nghiệm](docs/REPORT.md) · [Bảng hai nhánh dạng CSV](reports/branch_comparison.csv) · [Đủ 11 cấu hình Test](reports/all_test_metrics.csv) · [Biểu đồ giá và phần phóng to](figures/main_benchmark_prices.png)

## Tái lập kết quả

Chạy từ thư mục gốc của dự án với Python 3.14. Pipeline dùng các tệp dữ liệu lưu sẵn. [Phiên bản môi trường thực nghiệm](reports/environment_versions.json)

```bash
python -m pip install -r requirements.txt
python src/fetch_data.py --verify
python src/fetch_supplemental.py --from-cache
python src/audit_data_quality.py
python src/eda.py
python src/prepare.py
python src/time_series_analysis.py
python src/train.py
python src/explain.py
python src/predict.py
python -m pytest -q
```

- Chạy theo ô bằng [00_RUN_ALL.ipynb](notebooks/00_RUN_ALL.ipynb) hoặc [các notebook theo từng bước](notebooks/README.md). Notebook gọi cùng mã trong `src/`.
- Dựng lại biểu đồ đối sánh từ kết quả đã lưu bằng `python src/plots.py`.
- Xem đầu ra dự báo tại [latest_prediction.json](reports/latest_prediction.json). Tệp dùng mô hình học lại sau đánh giá để minh họa dự báo sau phiên 30/09/2025.

| Thư mục | Nội dung |
|---|---|
| [src/](src/), [tests/](tests/) | Pipeline và bộ kiểm thử |
| [data/](data/), [notebooks/](notebooks/) | Dữ liệu đầu vào, bảng đặc trưng và hướng dẫn chạy |
| [reports/](reports/), [figures/](figures/) | Kiểm toán dữ liệu, điểm CV/Test, dự báo từng phiên và hình minh họa |
| [models/](models/) | 11 cấu hình học trên Train để chấm Test và 1 bản học lại để dự báo |
| [docs/](docs/) | Báo cáo, cẩm nang và đề xuất đã nộp |

[Cẩm nang học chung](docs/CAM_NANG_HIEU_DU_AN.md) · [Bản đề xuất đã nộp](docs/cs114_proposal.pdf)
