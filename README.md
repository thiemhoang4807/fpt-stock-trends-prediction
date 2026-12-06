# Dự báo giá đóng cửa FPT ở phiên kế tiếp

Đồ án môn CS114 - Machine Learning của nhóm Lê Vũ Thiêm Hoàng (25520584), Nguyễn Tấn Dũng (25520367) và Lưu Hoàng Minh Duy (25520424).

## Kết quả chính

- **ARIMA(1,0,0) được chọn để dự báo phiên kế tiếp**, với MAE giá trung bình thấp nhất qua 5 lượt CV trên Train, ở mức 0,266401 nghìn đồng/cổ phiếu.
- **XGBoost Nhánh 1 có MAE thấp nhất trên Test**, ở mức 1,109982 nghìn đồng/cổ phiếu. Cấu hình này cũng có RMSE thấp nhất và R² cao nhất trên Test.
- Trên cùng **455 phiên Test**, Nhánh 2 có MAE cao hơn ở cả bốn cặp. Mức tăng từ **5,83 đồng/cổ phiếu với XGBoost** đến **51,45 đồng/cổ phiếu với ARIMA/SARIMAX**. R² log return của XGBoost Nhánh 1 là **0,002895** dù R² giá là 0,98885.

## Bài toán

Sau phiên `t`, hệ thống dự báo **giá đóng cửa FPT ở phiên giao dịch kế tiếp**. Mô hình ước lượng lợi nhuận logarit `r = ln(C(t+1)/C(t))`, rồi quy đổi về giá bằng `C(t) × exp(r)`. Câu hỏi thực nghiệm là liệu dữ liệu bổ trợ có hạ sai số giá so với chỉ dùng dữ liệu FPT hay không.

## Dữ liệu

| Nguồn | Phạm vi lưu | Vai trò |
|---|---|---|
| OHLCV FPT, Vietcap qua vnstock | 4.671 hàng từ 02/01/2007 đến 30/09/2025 | Tạo 32 biến giá, khối lượng và kỹ thuật từ 4.669 phiên sau lọc lịch HOSE. |
| VN-Index, DNSE và CafeF | 4.668 mức đóng cửa sau bổ sung 33 phiên và sửa 16 mức giá | Tính log return và độ biến động thị trường 20 phiên. |
| USD/VND, XAU/USD từ Investing.com | 4.893 quan sát tỷ giá và 4.858 quan sát vàng, 2007–30/09/2025 | Dùng tỷ giá và giá vàng quốc tế quy đổi sang VND/ounce. |
| CPI và GDP năm, World Bank WDI Archives | 97 bản lưu theo tháng từ 04/2012 đến 07/2025 | Thêm lạm phát cả năm theo % và GDP danh nghĩa theo USD, lấy niên độ đã kết thúc có số liệu trong từng bản lưu. |

**Nhánh 1** dùng 32 biến FPT gồm 5 cột giá và khối lượng, 23 chỉ báo kỹ thuật và 4 đặc trưng nến. **Nhánh 2** thêm 4 biến thị trường và 2 biến WDI, thành 38 biến. VN-Index, tỷ giá và giá vàng được dùng sau một ngày lịch. CPI và GDP có hiệu lực từ đầu tháng sau tháng lưu. Báo cáo quý FPT được giữ để đối chiếu nguồn vì chuỗi ngày công bố và phiên bản còn thiếu bằng chứng. [Nguồn và cách xử lý](data/README.md) · [EDA và công thức đặc trưng](docs/EDA_VA_DAC_TRUNG.md)

## Thiết kế thực nghiệm

Các cấu hình dùng cùng **3.031 nhãn từ 07/08/2013 đến 30/09/2025**, sau khi đủ 38 biến và 60 phiên ngữ cảnh. Chia theo ngày mục tiêu, với **2.576 mẫu Train** đến 29/11/2023 và **455 mẫu Test** từ 30/11/2023.

- **Ridge, XGBoost và GRU** chạy trên cả 32 và 38 biến. Chọn siêu tham số theo MAE giá trong `TimeSeriesSplit(n_splits=5, gap=1)` trên Train Nhánh 1 rồi áp dụng cùng thiết lập cho Nhánh 2.
- Cặp **ARIMA/SARIMAX** dùng cùng bậc và tắt mùa vụ. ARIMA nhận chuỗi log return FPT. SARIMAX nhận chuỗi đó cùng sáu biến bổ trợ.
- MAE giá trung bình qua năm lượt CV quyết định cấu hình dùng để dự báo sau snapshot. Test dùng 455 phiên lịch sử đã xuất hiện ở các phiên bản trước. Kết quả mô tả đối sánh trên giai đoạn đó.

## Bảng đối sánh chính

N1 và N2 được chấm trên cùng 455 phiên Test. MAE và RMSE tính bằng nghìn đồng/cổ phiếu trên thang giá đã điều chỉnh. Chênh lệch bằng `(MAE N2 − MAE N1) × 1.000`, tính bằng đồng/cổ phiếu. Số dương biểu thị sai số tăng ở Nhánh 2.

| Phương pháp | MAE N1 ↓ | MAE N2 ↓ | RMSE N1 ↓ | RMSE N2 ↓ | R² N1 ↑ | R² N2 ↑ | ΔMAE (đồng/cổ phiếu) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ridge | 1,1229 | 1,1516 | 1,5794 | 1,6054 | 0,98858 | 0,98820 | +28,72 |
| XGBoost | 1,1100 | 1,1158 | 1,5610 | 1,5700 | 0,98885 | 0,98872 | +5,83 |
| GRU (20 phiên) | 1,1131 | 1,1378 | 1,5624 | 1,5869 | 0,98883 | 0,98848 | +24,68 |
| ARIMA / SARIMAX | 1,1105 | 1,1620 | 1,5644 | 1,6173 | 0,98880 | 0,98803 | +51,45 |

R² so sai số bình phương của mô hình với sai số khi dùng giá trung bình của tập Test cho mọi phiên. Mọi cấu hình được chấm trên cùng giá thực tế nên RMSE càng thấp thì R² càng cao. Đọc MAE và ΔMAE để biết sai số và chênh lệch giữa hai nhánh tính bằng tiền.

![MAE, RMSE và chênh lệch MAE trên Test](figures/main_benchmark_metrics.png)

[Báo cáo thực nghiệm và phụ lục](docs/REPORT.md) · [So sánh hai nhánh](reports/branch_comparison.csv) · [Đủ 10 cấu hình Test](reports/all_test_metrics.csv) · [Biểu đồ giá và phần phóng to](figures/main_benchmark_prices.png)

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
python src/diagnostics.py
python src/explain.py
python src/predict.py
python -m pytest -q
```

- Chạy theo ô bằng [00_RUN_ALL.ipynb](notebooks/00_RUN_ALL.ipynb) hoặc [các notebook theo từng bước](notebooks/README.md). Notebook gọi cùng mã trong `src/`.
- Dựng lại biểu đồ đối sánh từ kết quả đã lưu bằng `python src/plots.py`.
- Xem dự báo ARIMA từ 30/09/2025 cho phiên 01/10/2025. Giá đầu ra theo thang điều chỉnh của snapshot. [JSON dự báo](reports/latest_prediction.json) · [Cách chạy với dữ liệu mới](docs/HUONG_DAN_KIEM_TRA_VA_BO_SUNG_DU_LIEU.md#6-chạy-dự-báo-với-csv-mới)
- Xem chênh lệch Train–Validation, ΔMAE theo quý và độ nhạy theo khối phiên. Các chẩn đoán Test mô tả 455 phiên đã khảo sát. [Bảng Train–Validation](reports/diagnostics/train_validation.csv) · [Độ nhạy theo khối](reports/diagnostics/paired_block_sensitivity.csv)

| Thư mục | Nội dung |
|---|---|
| [src/](src/), [tests/](tests/) | Pipeline và bộ kiểm thử |
| [data/](data/), [notebooks/](notebooks/) | Dữ liệu đầu vào, bảng đặc trưng và hướng dẫn chạy |
| [reports/](reports/), [figures/](figures/) | Kiểm toán dữ liệu, điểm CV/Test, dự báo từng phiên và hình minh họa |
| [models/](models/) | 10 tệp đánh giá và 1 tệp ARIMA phục vụ dự báo |
| [docs/](docs/) | Báo cáo, cẩm nang và đề xuất đã nộp |

[Slide PowerPoint](docs/CS114_BAO_VE.pptx) · [Kịch bản bảo vệ 15 phút](docs/THUYET_TRINH_15_PHUT.md) · [Cẩm nang học chung](docs/CAM_NANG_HIEU_DU_AN.md) · [Bản đề xuất đã nộp](docs/cs114_proposal.pdf)
