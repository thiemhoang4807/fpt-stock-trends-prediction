# Nguồn, biến và xử lý dữ liệu FPT

## 1. Phạm vi và dữ liệu gốc

Tệp giá lưu 4.671 hàng từ 02/01/2007 đến 30/09/2025. Pipeline bỏ hai ngày HOSE đóng cửa 23–24/01/2018, còn 4.669 phiên. Sau 49 phiên tích lũy cho SMA50, bảng kỹ thuật có 4.620 hàng. Cố định ngữ cảnh chung từ 15/05/2013 để cả hai nhánh dùng cùng mẫu. Phiên đầu vào 06/08/2013 có đủ 60 phiên liên tiếp và được gán nhãn bằng ngày mục tiêu 07/08/2013. Bảng chung có 3.032 hàng gồm 3.031 nhãn và đầu vào 30/09/2025 dành cho dự báo.

| Nguồn | Phạm vi và quan sát | Cách dùng |
|---|---|---|
| FPT OHLCV, Vietcap qua vnstock | 4.671 hàng lưu, 2007–30/09/2025 | 4.669 phiên sau lọc lịch HOSE. Giá nghìn VND/cổ phiếu, khối lượng tính bằng cổ phiếu. |
| VN-Index, DNSE và CafeF | 4.668 giá đóng cửa sau bổ sung 33 phiên và sửa 16 mức giá | Tính log return và độ biến động 20 phiên. |
| USD/VND, Investing.com | 4.893 quan sát, 2007–30/09/2025 | VND trên một USD. |
| XAU/USD, bản xuất Investing.com | 4.858 giá ngày, 01/01/2007–30/09/2025 | Nhân với tỷ giá để có VND mỗi ounce vàng quốc tế. |
| CPI và GDP năm, World Bank WDI Archives | 97 bản lưu từ 04/2012 đến 07/2025 | Lạm phát CPI cả năm theo % và GDP danh nghĩa cả năm theo USD hiện hành. |

Tệp `data/sources.json` ghi mã nguồn và đơn vị. Hồ sơ nguồn lưu mã băm của từng tệp, độ phủ và các truy vấn dùng để đối chiếu VN-Index. [Hồ sơ nguồn](raw/supplemental/study_2013_lineage.json)

| Cột giá | Ý nghĩa | Đơn vị |
|---|---|---|
| `time` | Ngày giao dịch theo lịch Việt Nam | YYYY-MM-DD |
| `open`, `high`, `low`, `close` | Giá mở, cao nhất, thấp nhất và đóng | Nghìn VND/cổ phiếu theo thang giá Vietcap |
| `volume` | Số cổ phiếu giao dịch trong phiên | Cổ phiếu |

Bản giá điều chỉnh dùng hệ số căn chuỗi lịch sử 0,8875 cho OHLC trong đợt lưu trước. Khối lượng giữ đơn vị gốc. [Lineage OHLCV](../reports/data_lineage.json)

## 2. Cách lấy và kiểm tra từng nguồn

- **Giá FPT** được lưu từ `Quote.history` của VCI qua vnstock. `python src/fetch_data.py --verify` kiểm tra cấu trúc OHLCV, số hàng và mã SHA-256 của snapshot với hồ sơ nguồn. Pipeline tái lập bằng CSV lưu sẵn.
- **USD/VND** dùng giá đóng cửa của CSV lịch sử. Giá `26,421` là 26.421 VND/USD. Ngày trong tệp là ngày/tháng/năm. [Lịch sử USD/VND](https://vn.investing.com/currencies/usd-vnd-historical-data)
- **Vàng** dùng toàn bộ chuỗi giá đóng cửa đã kiểm tra và cắt về 30/09/2025 của bản xuất do thành viên cung cấp. Ví dụ `3,858.51` là 3.858,51 USD/ounce. Giá vàng ghi trong mô hình là tích **hai số đã ghép đúng thời điểm** của XAU/USD và USD/VND. [Lịch sử XAU/USD](https://vn.investing.com/currencies/xau-usd-historical-data)
- **CPI/GDP** dùng các bản World Development Indicators lưu theo tháng, nguồn số 57. Mỗi bản lưu lấy của từng chỉ tiêu niên độ gần nhất đã kết thúc và có số liệu trong chính bản đó. Tháng lưu, ngày khả dụng, niên độ và số liệu được giữ riêng để truy vết. [Kho WDI](https://datatopics.worldbank.org/world-development-indicators/wdi-archives.html) · [Hồ sơ tải và SHA-256](raw/supplemental/wdi_annual_vintages_lineage.json)
- **Báo cáo tài chính FPT** được giữ để đối chiếu nguồn. Kiểm toán phát hiện số EBIT và lợi nhuận sau thuế cổ đông công ty mẹ quý II/2025 trong bản lưu khớp số đã điều chỉnh sau soát xét. Chuỗi ngày công bố và phiên bản của 50 quý chưa được xác minh đầy đủ, vì vậy bảng điểm hiện hành chỉ dùng dữ liệu thị trường và WDI bên cạnh OHLCV FPT. [Công bố FPT](https://fpt.com/en/ir/information-disclosures)

Đối chiếu lịch từ năm 2013 cho thấy DNSE thiếu 33 phiên có giao dịch FPT. Dùng giá đóng cửa CafeF cho các phiên thiếu và 16 mức khác nhau trong các khoảng đối chiếu năm 2020. Báo cáo phiên của các công ty chứng khoán xác nhận các mức CafeF được kiểm tra chéo, như 869,91 điểm ngày 15/07/2020 và 903,98 điểm ngày 29/09/2020. Sau hiệu chỉnh, các phiên FPT trong phạm vi từ 2013 đều có giá đóng cửa VN-Index. Hai ngày HOSE đóng cửa được loại khỏi lịch phiên trước khi tính nhãn. [Lịch sử CafeF](https://cafef.vn/du-lieu/lich-su-giao-dich-vnindex-1.chn) · [Bản tin Funan](https://funan.com.vn/en/diem-tin-giao-dich-15072020.409463) · [Xác nhận lịch HOSE](https://baochinhphu.vn/hose-giao-dich-tro-lai-sau-hai-ngay-dong-cua-102233882.htm)

## 3. Biến bổ trợ và thời điểm sử dụng

| Nhánh | Dữ liệu cho Ridge, XGBoost và GRU | Số đặc trưng |
|---|---|---:|
| 1 — Giá và khối lượng FPT | 5 trường OHLCV, 23 chỉ báo kỹ thuật và 4 đặc trưng nến | 32 |
| 2 — Thêm dữ liệu bổ trợ | 32 biến của Nhánh 1, 4 biến thị trường và 2 biến WDI | 38 |

Phụ lục dùng cấu hình XGBoost 36 biến gồm dữ liệu FPT và bốn biến thị trường. So sánh 32 → 36 → 38 giúp tách bước bổ sung thị trường khỏi bước bổ sung CPI và GDP.

ARIMA học từ chuỗi log return FPT. SARIMAX học từ cùng chuỗi đó và sáu biến bổ trợ của Nhánh 2.

| Biến bổ trợ | Ý nghĩa/đơn vị | Mục đích thử nghiệm |
|---|---|---|
| `vnindex_return_1d` | Logarithm tỷ số hai mức đóng cửa VN-Index liên tiếp trong nguồn; không có đơn vị | Mô tả hướng chuyển động thị trường gần nhất trong lịch đã đối chiếu |
| `vnindex_volatility_20d` | Độ lệch chuẩn 20 log return thị trường, chia phương sai cho 20 | Mô tả giai đoạn thị trường bình lặng hay biến động mạnh |
| `usd_vnd_rate` | VND để mua một USD; tỷ giá tăng nghĩa là cần nhiều VND hơn | Thử thông tin bối cảnh tỷ giá, có thể liên quan thu nhập/chi phí ngoại tệ |
| `gold_vnd_per_ounce` | XAU/USD nhân USD/VND đã căn thời điểm; VND/ounce vàng quốc tế | Thử thông tin từ một thị trường tài sản khác |
| `cpi_annual_inflation_pct` | Lạm phát CPI cả năm, đơn vị % | Bối cảnh lạm phát trong năm gần nhất đủ điều kiện sử dụng |
| `gdp_usd` | GDP cả năm theo USD hiện hành | Mô tả quy mô kinh tế dài hạn; không thay cho tốc độ tăng GDP thực |

Giá VN-Index, USD/VND và vàng được dùng sau một ngày lịch, tối đa 10 ngày từ lúc khả dụng. Bản WDI được dùng từ ngày đầu tháng sau tháng lưu, tối đa 550 ngày tính từ ngày khả dụng. Quy tắc ngày này mang tính bảo thủ vì kho lưu trữ xác định tháng của bản lưu. Ngày 30/06/2025, mô hình còn dùng GDP 2023. GDP 2024 khoảng 476,388 tỷ USD từ bản WDI tháng 07/2025 được dùng từ 01/08/2025. Ghép chỉ tìm bản đủ điều kiện ở bên trái trên trục thời gian. [Bản cập nhật WDI tháng 07/2025](https://datatopics.worldbank.org/world-development-indicators/release-note/jul-2025.html)

Các đặc trưng kỹ thuật được giải thích bằng công thức và ví dụ riêng. [EDA và đặc trưng](../docs/EDA_VA_DAC_TRUNG.md)

## 4. Kiểm tra độ phủ và tái lập

- Tập chung có 60 phiên đầu vào đủ 38 biến cho mỗi dự báo. Từ 15/05/2013 đến cutoff, các phiên trong bảng bổ trợ đủ biến. Pipeline báo lỗi nếu xuất hiện khoảng trống.
- Bản giá có ba bất nhất OHLC trước 2010. Chúng nằm ngoài tập chung. Một mốc VN-Index còn lệch trước 2013 và 22 quý thiếu trước 2013 được ghi trong kiểm toán.
- Cả hai nhánh dùng cùng 2.576 mẫu Train và 455 mẫu Test theo ngày mục tiêu, để chênh lệch điểm giữa hai bộ biến không đến từ khác biệt giai đoạn đánh giá. Mô hình dùng log return để quy đổi về giá đóng cửa phiên sau. [Báo cáo thực nghiệm](../docs/REPORT.md)

```bash
python src/fetch_data.py --verify
python src/fetch_supplemental.py --from-cache
python src/audit_data_quality.py
python src/prepare.py
```

`--from-cache` đọc các tệp đầu vào đã chuẩn hóa bên dưới, tạo `data/processed/fpt_multisource_features.csv` và lưu danh sách tệp cùng mã SHA-256 trong hồ sơ ghép. [Kiểm toán nguồn](../reports/supplemental_data_audit.json)

| Nhóm | Tệp đầu vào trong `data/raw/supplemental/` |
|---|---|
| VN-Index | `vnindex_source.csv`, `vnindex_close_corrections.csv` |
| Tỷ giá và vàng | `usd_vnd_daily.csv`, `gold_xauusd_study.csv` |
| Vĩ mô năm theo bản lưu | `wdi_annual_vintages.csv` |

`prepare_macro_refresh.py` kiểm tra tệp xuất vàng và gói CSV WDI CPI. `python src/fetch_supplemental.py --download-market` tải một bản VN-Index ứng viên vào `tmp/market_candidate/` để đối chiếu trước khi cập nhật dữ liệu nghiên cứu. [Hướng dẫn kiểm tra bản mới](../docs/HUONG_DAN_KIEM_TRA_VA_BO_SUNG_DU_LIEU.md)

Tệp kiểm toán giữ cả thống kê của các bản xuất CPI/GDP gần đây và tệp tài chính cũ để truy vết. Bảng thực nghiệm đọc bản WDI theo tháng nêu trên. [Kiểm toán độ phủ](../reports/data_quality_review.json)
