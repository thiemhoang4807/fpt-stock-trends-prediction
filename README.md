# Dự báo giá đóng cửa FPT ở phiên kế tiếp

Đồ án môn CS114 của nhóm Lê Vũ Thiêm Hoàng (25520584), Nguyễn Tấn Dũng (25520367) và Lưu Hoàng Minh Duy (25520424).

## Kết quả chính

- Last-Close đạt **MAE 1,1097 nghìn đồng/cổ phiếu** và **R² 0,9888** trên 455 phiên Test. Đây là mốc trực tiếp để đo phần giá trị tăng thêm khi đã biết giá phiên trước.
- **Huber Nhánh 2 được chọn qua CV.** MAE trung bình là 0,265568, thấp hơn Huber Nhánh 1 khoảng 0,17%. Trên Test, MAE của cặp này tăng từ 1,1061 lên 1,1166 nghìn đồng/cổ phiếu khi thêm dữ liệu.
- **Huber Nhánh 1 có MAE Test thấp nhất**, giảm 0,32% so với Last-Close. Cả năm cặp mở rộng đều có MAE Test cao hơn bản chỉ dùng FPT.

## Bài toán

Sau phiên `t`, hệ thống dự báo **giá đóng cửa FPT ở phiên giao dịch kế tiếp**. Mô hình ước lượng lợi nhuận logarit `r = ln(C(t+1)/C(t))`, rồi quy đổi về giá bằng `C(t) × exp(r)`. Câu hỏi thực nghiệm là liệu dữ liệu bổ trợ có hạ sai số giá so với chỉ dùng dữ liệu FPT hay không.

## Dữ liệu

| Nguồn | Phạm vi lưu | Vai trò |
|---|---|---|
| OHLCV FPT, Vietcap qua vnstock | 4.671 hàng từ 02/01/2007 đến 30/09/2025 | Tạo 32 biến giá, khối lượng và kỹ thuật từ 4.669 phiên sau lọc lịch HOSE. |
| VN-Index, DNSE và CafeF | 4.668 mức đóng cửa sau bổ sung 33 phiên và sửa 16 mức giá | Tính log return và độ biến động thị trường 20 phiên. |
| USD/VND, XAU/USD từ Investing.com | 4.893 quan sát tỷ giá và 4.858 quan sát vàng, 2007–30/09/2025 | Dùng tỷ giá và giá vàng quốc tế quy đổi sang VND/ounce. |
| CPI và GDP năm, World Bank WDI | 20 quan sát mỗi biến, 2005–2024 | Thêm lạm phát cả năm theo % và GDP danh nghĩa theo USD. |
| Kết quả kinh doanh quý FPT, Vietcap qua vnstock | 50 quý dùng trong nghiên cứu, 2013Q1–2025Q2 | Thêm doanh thu thuần, lợi nhuận gộp, EBIT và lợi nhuận sau thuế của cổ đông công ty mẹ. |

**Nhánh 1** dùng 32 biến FPT gồm 5 cột giá và khối lượng, 23 chỉ báo kỹ thuật và 4 đặc trưng nến. **Nhánh 2** thêm 6 biến thị trường/vĩ mô và 4 chỉ tiêu tài chính quý, thành 42 biến. Trong đối sánh chuẩn, nguồn ngày dùng sau một ngày lịch. Cặp Huber dùng VN-Index từ cuối phiên đầu vào. Các nguồn quý và năm có độ trễ giả định 45 và 180 ngày sau cuối kỳ. [Nguồn và cách xử lý](data/README.md) · [EDA và công thức đặc trưng](docs/EDA_VA_DAC_TRUNG.md)

## Thiết kế thực nghiệm

Các cấu hình dùng cùng **3.031 nhãn từ 07/08/2013 đến 30/09/2025**, sau khi đủ 42 biến và 60 phiên ngữ cảnh. Chia theo ngày mục tiêu, với **2.576 mẫu Train** đến 29/11/2023 và **455 mẫu Test** từ 30/11/2023.

- **Ridge, XGBoost và GRU** chạy trên cả 32 và 42 biến. Chọn siêu tham số theo MAE giá trong `TimeSeriesSplit(n_splits=5, gap=1)` trên Train Nhánh 1 rồi áp dụng cùng thiết lập cho Nhánh 2.
- **Last-Close** là mốc chung dùng giá hiện tại. Cặp **ARIMA/SARIMAX** dùng cùng bậc và tắt mùa vụ. ARIMA nhận chuỗi log return FPT. SARIMAX nhận chuỗi đó cùng 10 biến bổ trợ.
- **Huber** dùng mất mát bền vững trước giá trị cực đoan và thu mức log return dự báo về gần mốc Last-Close. Huber Nhánh 2 dùng VN-Index phiên hiện tại khi cả hai giá đã quan sát được. [Chi tiết về Huber và thời điểm dữ liệu](docs/REPORT.md#41-cặp-huber-dùng-dữ-liệu-đã-biết-khi-thị-trường-đóng-cửa)
- MAE giá trung bình qua năm lượt CV quyết định cấu hình dùng để dự báo sau snapshot. Test dùng 455 phiên lịch sử đã xuất hiện ở các phiên bản trước. Kết quả mô tả đối sánh trên giai đoạn đó.

## Bảng đối sánh chính

N1 và N2 được chấm trên cùng 455 phiên Test. MAE dùng đơn vị nghìn đồng/cổ phiếu.

| Phương pháp | MAE N1 ↓ | MAE N2 ↓ | R² N1 ↑ | R² N2 ↑ |
| --- | ---: | ---: | ---: | ---: |
| Last-Close (mốc chung) | 1,1097 | 1,1097 | 0,9888 | 0,9888 |
| Ridge | 1,1229 | 1,1517 | 0,9886 | 0,9882 |
| XGBoost | 1,1100 | 1,1167 | 0,9888 | 0,9887 |
| GRU (20 phiên) | 1,1131 | 1,1158 | 0,9888 | 0,9887 |
| ARIMA / SARIMAX | 1,1105 | 1,2783 | 0,9888 | 0,9861 |
| Huber hiệu chỉnh | 1,1061 | 1,1166 | 0,9889 | 0,9888 |

![MAE giá trong CV, MAE và RMSE giá trên Test](figures/main_benchmark_metrics.png)

[Báo cáo thực nghiệm](docs/REPORT.md) · [So sánh hai nhánh](reports/branch_comparison.csv) · [Đủ 13 cấu hình Test](reports/all_test_metrics.csv) · [Biểu đồ giá và phần phóng to](figures/main_benchmark_prices.png)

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
| [models/](models/) | 13 cấu hình học trên Train để chấm Test và 1 bản học lại để dự báo |
| [docs/](docs/) | Báo cáo, cẩm nang và đề xuất đã nộp |

[Kịch bản bảo vệ 15 phút](docs/THUYET_TRINH_15_PHUT.md) · [Cẩm nang học chung](docs/CAM_NANG_HIEU_DU_AN.md) · [Bản đề xuất đã nộp](docs/cs114_proposal.pdf)
