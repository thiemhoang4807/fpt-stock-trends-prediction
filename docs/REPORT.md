# Dự báo biến động cổ phiếu FPT ở phiên kế tiếp bằng học máy và mô hình chuỗi thời gian

Báo cáo đồ án CS114. Câu hỏi chính là liệu thêm 10 biến thị trường, vĩ mô và tài chính doanh nghiệp có cải thiện dự báo một phiên FPT hay không. Nhóm đánh giá các cấu hình trên cùng cửa sổ ngày mục tiêu từ 07/08/2013 đến 30/09/2025, gồm 3.031 nhãn. [Toàn bộ kết quả Test](../reports/all_test_metrics.csv)

## Kết quả chính

- **Nhánh 1 có sai số giá MAE và RMSE log return thấp hơn trong cả bốn cặp.** Sau khi thêm 10 biến, Ridge và GRU giảm lần lượt 1,14 và 0,45 điểm phần trăm độ đúng hướng. XGBoost và cặp ARIMA/SARIMAX cho cùng tỷ lệ đúng hướng giữa hai nhánh.
- **ARIMA(0,0,0) được chọn để dự báo sau snapshot** với RMSE log return CV 0,015860. Last-Close có MAE giá Test thấp nhất (1,1097 nghìn VND/cổ phiếu). XGBoost 32 biến có RMSE giá Test thấp nhất (1,5610).
- **Phân tích bổ sung cho thấy thêm dữ liệu có thể thay đổi các độ đo theo hướng khác nhau.** XGBoost 38 biến đoán đúng 242/440 phiên đổi giá (55,00%), nhiều hơn 9 phiên so với bộ 32 biến, đồng thời MAE giá tăng từ 1,1100 lên 1,1164 nghìn VND/cổ phiếu.

## 1. Bài toán

Mỗi hàng dùng thông tin có vào cuối phiên $t$ để dự báo lợi nhuận logarit và suy ra giá đóng cửa của phiên quan sát kế tiếp $t+1$.

$$r_{t+1}=\ln(C_{t+1}/C_t),\qquad \widehat C_{t+1}=C_t\exp(\widehat r_{t+1}).$$

Mọi mô hình dùng cùng mục tiêu `next_log_return`. Dấu dương, âm và bằng 0 lần lượt tương ứng với tăng, giảm và đứng giá. Ví dụ giá hôm nay là 100 nghìn VND/cổ phiếu, log return dự báo `ln(1,01) ≈ 0,00995` cho giá dự báo 101 nghìn VND/cổ phiếu và hướng tăng.

![Sơ đồ dự báo và đối sánh hai nhánh](../figures/00_two_branch_pipeline.png)

## 2. Dữ liệu và căn thời điểm công bố

### 2.1. Nguồn thực tế và cách thu thập

| Nguồn | Phạm vi và quan sát | Cách dùng |
|---|---|---|
| FPT OHLCV, Vietcap qua vnstock | 4.671 hàng lưu, 2007–30/09/2025 | 4.669 phiên sau lọc lịch HOSE. Giá nghìn VND/cổ phiếu, khối lượng tính bằng cổ phiếu. |
| VN-Index, DNSE và CafeF | 4.668 giá đóng cửa sau bổ sung 33 phiên và sửa 16 mức giá | Tính log return và độ biến động 20 phiên. |
| USD/VND, Investing.com | 4.893 quan sát, 2007–30/09/2025 | VND trên một USD. |
| XAU/USD, bản xuất Investing.com | 4.858 giá ngày, 01/01/2007–30/09/2025 | Nhân với tỷ giá để có VND mỗi ounce vàng quốc tế. |
| CPI năm, World Bank WDI `FP.CPI.TOTL.ZG` | 20 năm 2005–2024 | Tỷ lệ lạm phát cả năm, đơn vị %. |
| GDP năm, World Bank WDI `NY.GDP.MKTP.CD` | 20 năm 2005–2024 | GDP danh nghĩa cả năm, USD hiện hành. |
| Kết quả kinh doanh FPT, Vietcap qua vnstock | 50 quý liên tục 2013Q1–2025Q2 trong phạm vi dùng | Doanh thu thuần, lợi nhuận gộp, EBIT và lợi nhuận sau thuế của cổ đông công ty mẹ. |

Đối chiếu lịch từ năm 2013 cho thấy DNSE thiếu 33 phiên có giao dịch FPT. Dùng giá đóng cửa CafeF cho các phiên thiếu và 16 mức khác nhau trong các khoảng đối chiếu năm 2020. Báo cáo phiên của các công ty chứng khoán xác nhận các mức CafeF được kiểm tra chéo, như 869,91 điểm ngày 15/07/2020 và 903,98 điểm ngày 29/09/2020. Sau hiệu chỉnh, các phiên FPT trong phạm vi từ 2013 đều có giá đóng cửa VN-Index. Hai ngày HOSE đóng cửa được loại khỏi lịch phiên trước khi tính nhãn. [Lịch sử CafeF](https://cafef.vn/du-lieu/lich-su-giao-dich-vnindex-1.chn) · [Bản tin Funan](https://funan.com.vn/en/diem-tin-giao-dich-15072020.409463) · [Xác nhận lịch HOSE](https://baochinhphu.vn/hose-giao-dich-tro-lai-sau-hai-ngay-dong-cua-102233882.htm)

Tệp vàng do nhóm cung cấp. Báo cáo tài chính thiếu dữ liệu từ quý III/2007 đến quý IV/2012, trước phạm vi thí nghiệm. [Từ điển dữ liệu](../data/README.md) · [Kiểm toán chi tiết](../reports/data_quality_review.json)

### 2.2. Hai nhánh dữ liệu và ý nghĩa các biến

| Nhánh | Nội dung | Số biến |
|---|---|---:|
| 1 · Giá và kỹ thuật FPT | 5 OHLCV hiện tại + 23 chỉ báo + 4 biến nến | 32 |
| 2 · Giá và dữ liệu bổ trợ | 32 biến FPT + 6 biến thị trường/vĩ mô + 4 chỉ tiêu tài chính quý FPT | 42 |

Các biến giá mô tả trạng thái giao dịch, biến thị trường mô tả bối cảnh chung và biến tài chính mô tả hoạt động kinh doanh. Trong phân tích bổ sung, XGBoost chạy thêm bộ 38 biến gồm 32 biến FPT và 6 biến thị trường/vĩ mô để xem ảnh hưởng của từng bước bổ sung trên cùng các ngày dự báo.

| Biến bổ trợ | Ý nghĩa/đơn vị | Mục đích thử nghiệm |
|---|---|---|
| `vnindex_return_1d` | Logarithm tỷ số hai mức đóng cửa VN-Index liên tiếp trong nguồn; không có đơn vị | Mô tả hướng chuyển động thị trường gần nhất trong lịch đã đối chiếu |
| `vnindex_volatility_20d` | Độ lệch chuẩn 20 log return thị trường, chia phương sai cho 20 | Mô tả giai đoạn thị trường bình lặng hay biến động mạnh |
| `usd_vnd_rate` | VND để mua một USD; tỷ giá tăng nghĩa là cần nhiều VND hơn | Thử thông tin bối cảnh tỷ giá, có thể liên quan thu nhập/chi phí ngoại tệ |
| `gold_vnd_per_ounce` | XAU/USD nhân USD/VND đã căn thời điểm; VND/ounce vàng quốc tế | Thử thông tin từ một thị trường tài sản khác |
| `cpi_annual_inflation_pct` | Lạm phát CPI cả năm, đơn vị % | Bối cảnh lạm phát trong năm gần nhất đủ điều kiện sử dụng |
| `gdp_usd` | GDP cả năm theo USD hiện hành | Mô tả quy mô kinh tế dài hạn; không thay cho tốc độ tăng GDP thực |
| `fpt_net_revenue_vnd` | Doanh thu sau các khoản giảm trừ, VND/quý | Mô tả quy mô hoạt động kinh doanh |
| `fpt_gross_profit_vnd` | Doanh thu thuần trừ giá vốn, VND/quý | Mô tả phần còn lại sau chi phí trực tiếp, chưa trừ mọi chi phí |
| `fpt_ebit_vnd` | Lợi nhuận trước thuế + trị tuyệt đối chi phí lãi vay, VND/quý | Xấp xỉ lợi nhuận trước lãi vay và thuế theo quy tắc của dự án |
| `fpt_parent_net_profit_vnd` | Lợi nhuận sau thuế thuộc cổ đông công ty mẹ, VND/quý | Phân biệt lợi ích thuộc cổ đông FPT với phần của cổ đông không kiểm soát |

Ví dụ, doanh thu thuần 100 và giá vốn 70 cho lợi nhuận gộp 30. Lợi nhuận trước thuế 20 và lãi vay 2 cho EBIT 22 theo quy tắc dự án. Nếu lợi nhuận sau thuế là 16 và phần của cổ đông không kiểm soát là 2, phần của cổ đông công ty mẹ là 14.

### 2.3. Ngày hiệu lực, dữ liệu thiếu và cửa sổ chung

Mỗi phiên lấy quan sát gần nhất đã khả dụng và còn trong giới hạn độ cũ. Các giả định áp dụng cho những nguồn chưa xác minh được ngày công bố thực tế.

| Nguồn | Ngày khả dụng | Độ cũ tối đa từ ngày khả dụng |
|---|---|---:|
| VN-Index, USD/VND và vàng | Ngày quan sát cộng 1 ngày lịch | 10 ngày |
| Báo cáo tài chính | Cuối quý cộng 45 ngày | 150 ngày |
| CPI và GDP năm | Cuối năm cộng 180 ngày | 550 ngày |

Theo quy tắc này, số liệu CPI và GDP năm 2024 có thể dùng từ phiên 30/06/2025. Một giá trị quý hoặc năm được lặp trên nhiều hàng theo ngày vẫn chỉ đại diện cho một kỳ quan sát.

Tệp giá lưu 4.671 hàng từ 02/01/2007 đến 30/09/2025. Pipeline bỏ hai ngày HOSE đóng cửa 23–24/01/2018, còn 4.669 phiên. Sau 49 phiên tích lũy cho SMA50, bảng kỹ thuật có 4.620 hàng. Chuỗi chung đủ 42 biến từ 15/05/2013. Phiên đầu vào 06/08/2013 có đủ 60 phiên liên tiếp và được gán nhãn bằng ngày mục tiêu 07/08/2013. Bảng chung có 3.032 hàng gồm 3.031 nhãn và đầu vào 30/09/2025 dành cho dự báo.

Hai nhánh và các cấu hình bổ sung dùng cùng ngày. Pipeline kiểm tra tính liên tiếp bằng `session_index` và báo lỗi nếu còn thiếu biến bổ trợ từ khi báo cáo quý I/2013 có thể dùng.

### 2.4. EDA: kiểm tra gì, rồi quyết định xử lý thế nào?

Phân tích khám phá dữ liệu (EDA) kiểm tra tính nhất quán, thang đo và những đặc điểm ảnh hưởng đến cách tạo đầu vào.

| Kiểm tra/biểu đồ | Kết quả quan sát | Ý nghĩa đối với xử lý |
|---|---|---|
| Kiểu ngày, sắp xếp, ngày trùng, ô thiếu | 4.669 phiên sau kiểm tra lịch, không có ô thiếu hoặc ngày trùng | Chuẩn hóa ngày, sắp tăng dần và báo lỗi khi đầu vào sai cấu trúc |
| Quan hệ OHLC | 3 hàng bất nhất: 17/08/2007, 10/06/2009, 07/12/2009 | Ghi rõ ngày và giữ nguyên nguồn; nằm trước mẫu thí nghiệm chung |
| Khối lượng bằng 0 và độ lớn | 0 phiên có volume bằng 0 sau lọc lịch; lớn nhất 23.514.300 cổ phiếu | Không coi 0 là ô thiếu; dùng `log(1+volume)` để biến đổi hữu hạn và giảm chênh lệch thang đo |
| Đường giá đóng cửa | Giá từ 1,61525 đến 118,073 nghìn VND | Mức giá thay đổi đáng kể theo giai đoạn; xem thêm tỷ lệ và log return thay vì chỉ độ chênh tuyệt đối |
| Phân phối lợi nhuận đơn giản | Trung bình 0,0644%, độ lệch chuẩn 1,9193%. Phân vị 1% và 99% là −4,9475% và +4,9717%. | Giữ các biến động lớn để phân tích sai số ở đuôi phân phối |
| Tần số hướng của phiên kế tiếp | 2.118 tăng, 2.074 giảm, 476 không đổi | Phân biệt các phiên thật sự đổi giá khi đọc độ đúng hướng; tổng 4.668 chuyển tiếp |
| Độ phủ nguồn bổ trợ | Mốc đầu khác nhau, có khoảng trống nội bộ | Ghép theo hiệu lực, giới hạn độ cũ, rồi xác định mẫu chung |

Biểu đồ khối lượng dùng trục `symlog` để nén các giá trị lớn và giữ vùng gần 0. Biểu đồ phân phối biểu diễn lợi nhuận đơn giản `C_t/C_(t-1) − 1`, trong đó 0,01 tương ứng 1%. Độ lệch chuẩn EDA dùng mẫu số `n−1`, còn đặc trưng biến động dùng `n` trong cửa sổ.

EDA mô tả toàn bộ dữ liệu lưu. Kiểm định chuỗi thời gian chính ở mục 3 chỉ dùng lịch sử đến cuối Train. [Tệp kiểm toán OHLCV](../reports/data_audit.json)

![Giá đóng cửa](../figures/01_fpt_close.png)

![Khối lượng](../figures/02_fpt_volume.png)

![Phân phối lợi nhuận](../figures/03_daily_return_distribution.png)

### 2.5. Tại sao dùng các công thức đặc trưng?

| Nhóm | Phép biến đổi chính | Thông tin muốn đưa cho mô hình |
|---|---|---|
| Lợi nhuận 1/2/5/10/20 phiên | `C_t/C_(t-k) − 1` | Mức thay đổi giá tích lũy trong `k` phiên |
| SMA và EMA | `C_t/trung bình − 1` | Chênh lệch tương đối so với mức gần đây. SMA chia đều trọng số, EMA ưu tiên các phiên gần. |
| RSI | So phần tăng và giảm đã làm mượt, lưu về thang 0–1 | Sức tăng tương đối so với sức giảm gần đây |
| MACD | EMA12 trừ EMA26; đường tín hiệu EMA9; chia cho giá hiện tại | Chênh lệch xu hướng ngắn/dài và sự thay đổi của chênh lệch ấy |
| Bollinger | Vị trí trong dải trung bình ±2 độ lệch chuẩn, độ rộng chia trung bình | Vị trí tương đối và mức phân tán gần đây |
| Volatility | Độ lệch chuẩn lợi nhuận 5/20 phiên | Mức dao động gần đây |
| Khối lượng | Chênh lệch log-volume và khoảng cách so trung bình 20 phiên | Hoạt động giao dịch có tăng hoặc bất thường so lịch sử gần không |
| Nến OHLC | Biên độ, thân nến, khoảng nhảy mở cửa, vị trí đóng cửa | Diễn biến trong phiên mà riêng close không mô tả hết |

Ví dụ giá 105, SMA20 bằng 100 thì `sma_20_ratio = 105/100 − 1 = 0,05`: cao hơn trung bình 5%. Tỷ lệ tương đối giúp so sánh các giai đoạn có mức giá khác nhau. Nếu 20 ngày volume cùng một mức, độ lệch chuẩn bằng 0 làm z-score không xác định; code giữ thiếu rồi loại hàng không đủ chỉ báo, không chia cho 0 hoặc điền bằng dữ liệu tương lai.

Ridge dùng `StandardScaler` sau khi tạo đặc trưng để đưa các cột về thang có thể so sánh. Mỗi giá trị được trừ trung bình Train rồi chia cho độ lệch chuẩn Train. Riêng z-score khối lượng là một đặc trưng được tính từ cửa sổ kết thúc tại từng phiên. [Công thức và phép tính mẫu](EDA_VA_DAC_TRUNG.md) · [Cẩm nang](CAM_NANG_HIEU_DU_AN.md)

## 3. Đặc điểm chuỗi thời gian

Phân tích chính dùng 4.214 mức giá và 4.213 log return từ lịch sử đến cuối Train 29/11/2023. ADF dùng hằng số với độ trễ theo AIC. KPSS dùng giả thuyết dừng mức quanh hằng số và độ trễ tự động.

| Chuỗi | ADF statistic | ADF p | KPSS statistic | KPSS p | Diễn giải ở mức 5% |
|---|---:|---:|---:|---:|---|
| Close | 2,5645 | 0,9991 | 6,9677 | < 0,01 | Không bác bỏ nghiệm đơn vị, bác bỏ dừng mức |
| Log return | −9,8117 | 5,63 × 10⁻¹⁷ | 0,5349 | 0,0338 | Bác bỏ nghiệm đơn vị và bác bỏ dừng mức |

ADF và KPSS kiểm tra hai giả thuyết khác nhau. Log return có bằng chứng chống lại nghiệm đơn vị, nhưng vẫn bác bỏ dừng mức ở ngưỡng 5%. Kết quả này ủng hộ việc khảo sát biến động tương đối và cho thấy cần thận trọng khi giả định phân phối ổn định. [Kết quả kiểm định](../reports/stationarity_tests.csv)

ACF đo tương quan với dữ liệu ở từng độ trễ. PACF đo phần tương quan còn lại sau khi tính đến các độ trễ ngắn hơn. Dải 95% ứng với từng độ trễ. Việc quét nhiều độ trễ làm tăng khả năng xuất hiện đỉnh do ngẫu nhiên.

Huấn luyện trên log return đưa biến động về cùng thang tương đối. Giá dự báo dùng giá phiên hiện tại làm mốc, nên mô hình cây học tỷ lệ thay đổi và giao bước tính mức giá cho công thức khôi phục.

![ACF và PACF](../figures/12_acf_pacf.png)

## 4. Cách mỗi phương pháp dùng hai nhánh

| Phương pháp | Nhánh 1 · Dữ liệu FPT | Nhánh 2 · Có dữ liệu bổ trợ | Thiết lập kiểm tra trên Train |
|---|---|---|---|
| Last-Close Baseline | Giá đóng cửa hiện tại | Cùng dự báo của Nhánh 1 | Log return bằng 0 |
| Ridge Regression | 32 biến của phiên hiện tại | 42 biến của phiên hiện tại | StandardScaler + Ridge, thử alpha 10 và 100 |
| XGBoost Regressor | 32 biến của phiên hiện tại | 42 biến của phiên hiện tại | 120 cây, thử độ sâu 2 và 3, tốc độ học 0,04 |
| GRU | Cửa sổ nhiều phiên, 32 biến mỗi phiên | Cùng độ dài cửa sổ, 42 biến mỗi phiên | 1 lớp, 16 nút ẩn, 12 lượt học, thử 20 và 60 phiên |
| Họ ARIMA | ARIMA dùng chuỗi log return FPT | SARIMAX dùng chuỗi log return FPT và 10 biến bổ trợ | Thử bậc (0,0,0) và (1,0,0) cho ARIMA, dùng cùng bậc đã chọn cho SARIMAX |

Ridge chọn `alpha=100` và XGBoost chọn cây sâu 2. XGBoost cố định `subsample=0.85`, `colsample_bytree=0.85`, `min_child_weight=8`, `reg_lambda=3`, seed 42 và một luồng. GRU dùng Adam, tốc độ học 0,001, weight decay 0,0001, lô 64 mẫu và ngưỡng cắt gradient 1. GRU và mô hình thống kê học trên log return nhân 100 rồi quy đổi lại khi dự báo. [Cấu hình chọn trên Train](../reports/experiment_plan.json)

ARIMA và SARIMAX dùng cùng bậc, có hệ số chặn và tắt thành phần mùa vụ. SARIMAX dùng 10 biến bổ trợ làm biến ngoại sinh, tức biến giải thích nằm ngoài chuỗi log return FPT. Các biến này được chuẩn hóa trên Train. Ridge, XGBoost và GRU là ba phương pháp dùng đủ các cột 32 và 42 của từng nhánh. Trong mỗi cặp, siêu tham số được giữ cố định và trọng số được học lại theo dữ liệu đầu vào của từng cấu hình.

## 5. Thiết kế đánh giá

Chia 85%/15% theo ngày mục tiêu, với 2.576 mẫu Train (07/08/2013–29/11/2023) và 455 mẫu Test (30/11/2023–30/09/2025). Mỗi dự báo dùng dữ liệu đến khi đóng cửa phiên liền trước ngày mục tiêu.

1. **Cố định cách so sánh từ Train.** `TimeSeriesSplit(n_splits=5, gap=1)` mở rộng tập học qua 430, 859, 1.288, 1.717 và 2.146 hàng. Mỗi lượt chừa một hàng giữa tập học và 429 hàng kiểm định. Lấy RMSE log return trung bình nhỏ nhất để chọn siêu tham số và độ dài cửa sổ ở Nhánh 1, rồi dùng cùng thiết lập cho cấu hình tương ứng ở Nhánh 2. Mọi tham số chuẩn hóa được tính lại từ phần học của từng lượt và từng cấu hình.
2. **Chọn mô hình dự báo và chấm Test.** Xếp hạng các cấu hình trong bảng chính bằng RMSE log return trung bình trên năm lượt CV. Huấn luyện từng cấu hình trên toàn bộ Train và giữ nguyên tham số trong Test. ARIMA và SARIMAX cập nhật trạng thái khi có kết quả thực tế, sau khi đã phát dự báo cho phiên đó. GRU lấy cửa sổ kết thúc tại phiên phát dự báo và giữ nguyên trọng số.
3. **Tạo dự báo sau snapshot.** Sau khi lưu điểm Test, huấn luyện lại mô hình được CV chọn trên toàn bộ phiên có nhãn. Tệp này được lưu riêng để dự báo sau phiên cuối. [Kế hoạch](../reports/experiment_plan.json) · [Ranh giới từng lượt CV](../reports/training_summary.json) · [Dự báo sau phiên 30/09/2025](../reports/latest_prediction.json)

Các độ đo giá dùng đủ 455 phiên. Các độ đo hướng dùng 440 phiên đổi giá.

- **MAE và RMSE giá** tính bằng nghìn VND/cổ phiếu. MAE là trung bình độ lệch tuyệt đối giữa giá dự báo và giá thực tế. RMSE lấy căn bậc hai sau khi tính trung bình bình phương sai số, nên nhạy hơn với sai số lớn.
- **RMSE log return** áp dụng cùng công thức trên lợi nhuận logarit. Điểm CV báo trung bình ± độ lệch chuẩn mẫu qua năm lượt.
- **Đúng hướng** là tỷ lệ dấu dự báo trùng dấu thực tế trong các phiên đổi giá. Dự báo đứng giá bị tính sai trên những phiên này.
- **Dung sai ±1%** là tỷ lệ phiên mà độ lệch tuyệt đối chia giá thực tế không vượt 1%. Trung bình của các tỷ số sai lệch đó, tính theo phần trăm, là MAPE giá.

Tệp kết quả giữ thêm MAE/RMSE log return, MAPE giá và dung sai ±0,5% và ±2%. MAE/RMSE thích hợp hơn MAPE cho log return vì mục tiêu có thể bằng hoặc gần 0. [Đủ độ đo](../reports/all_test_metrics.csv) · [Ứng viên CV](../reports/cv_candidate_summary.csv) · [Kết quả từng lượt CV](../reports/cv_fold_metrics.csv)

## 6. Kết quả hai nhánh

### 6.1. Đối sánh chính giữa hai nhánh

MAE giá tính bằng nghìn VND/cổ phiếu trên 455 phiên. Độ đúng hướng tính trên 440 phiên đổi giá. Chênh lệch lấy Nhánh 2 trừ Nhánh 1, do đó giá trị dương ở cột độ đúng hướng là cải thiện, còn giá trị dương ở cột MAE là sai số tăng.

| Phương pháp | Đúng hướng N1 | Đúng hướng N2 | Chênh lệch (điểm %) | MAE giá N1 | MAE giá N2 | Chênh lệch MAE |
|---|---:|---:|---:|---:|---:|---:|
| Last-Close (mốc chung) | 0,00% | 0,00% | 0,00 | 1,1097 | 1,1097 | 0,0000 |
| Ridge | 48,41% | 47,27% | −1,14 | 1,1229 | 1,1517 | +0,0288 |
| XGBoost | 52,95% | 52,95% | 0,00 | 1,1100 | 1,1167 | +0,0067 |
| GRU (60 phiên) | 49,77% | 49,32% | −0,45 | 1,1114 | 1,1159 | +0,0045 |
| ARIMA / SARIMAX | 52,27% | 52,27% | 0,00 | 1,1106 | 1,2753 | +0,1647 |

Điểm tổng hợp bằng nhau vẫn có thể che những thay đổi ở từng phiên. XGBoost đúng 233/440 phiên ở cả hai nhánh. Khi thêm dữ liệu, mô hình đúng thêm 18 phiên từng bị dự báo sai và sai thêm 18 phiên từng được dự báo đúng. ARIMA và SARIMAX đều dự báo tăng ở cả 455 phiên, nên cùng đúng 230/440 phiên đổi giá. Tuy cùng dấu, biên độ SARIMAX ước lượng khác, khiến MAE giá tăng 0,1647 nghìn VND/cổ phiếu. [Bảng theo cặp](../reports/branch_comparison.csv) · [Dự báo từng phiên](../reports/test_predictions.csv) · [Biểu đồ ARIMA/SARIMAX](../figures/statistical_extension_prices.png)

Ridge mất ròng 5 phiên đúng hướng khi chuyển sang Nhánh 2, GRU mất ròng 2 phiên. RMSE log return trên Test cũng tăng ở mọi cặp. Ví dụ, Ridge tăng từ 0,017204 lên 0,017495, còn GRU tăng từ 0,017052 lên 0,017115. Last-Close trả về giá hôm nay ở mọi phiên. Cách này cho sai số giá trung bình thấp dù đúng hướng bằng 0% trên các phiên có thay đổi. [Bảng chính đủ độ đo](../reports/main_benchmark.csv)

![So sánh điểm CV, sai số giá và độ đúng hướng giữa hai nhánh](../figures/main_benchmark_metrics.png)

Mỗi điểm là một dự báo một bước có giá phiên trước làm mốc. Vì vậy, các đường dự báo thường sát nhau trên thang giá. Dùng MAE và RMSE trong bảng để so độ lệch, và dùng tỷ lệ đúng hướng để xem mô hình có nhận ra chiều biến động hay không.

![Giá thực tế và dự báo, toàn Test và 80 phiên cuối](../figures/main_benchmark_prices.png)

### 6.2. Phân tích bổ sung — XGBoost với 38 biến

| Đầu vào XGBoost | Test RMSE log return ↓ | Test MAE giá ↓ | Số phiên đúng hướng / 440 | Đúng hướng ↑ |
|---|---:|---:|---:|---:|
| Giá và kỹ thuật (32) | **0,017012** | **1,1100** | 233 | 52,95% |
| Thêm thị trường và vĩ mô (38) | 0,017121 | 1,1164 | **242** | **55,00%** |
| Thêm tài chính FPT (42) | 0,017148 | 1,1167 | 233 | 52,95% |

Ba cấu hình dùng cùng siêu tham số học trên bộ 32 biến. Bộ 38 dự báo đúng chiều nhiều hơn 9 phiên so với bộ 32, nhưng có RMSE log return và MAE giá cao hơn. Đúng dấu và ước lượng sát độ lớn biến động là hai tiêu chí khác nhau. [Bảng đủ độ đo](../reports/ablation.csv)

![XGBoost theo ba cấp dữ liệu](../figures/ablation_metrics.png)

### 6.3. Phân tích bổ sung — Cửa sổ GRU

| Cửa sổ | CV RMSE log return ↓ | Test MAE giá ↓ | Đúng hướng ↑ | Dung sai ±1% ↑ |
|---|---:|---:|---:|---:|
| 20 phiên | 0,016068 ± 0,002157 | 1,1131 | 49,09% | **56,26%** |
| 60 phiên | **0,016054 ± 0,002182** | **1,1114** | **49,77%** | 55,16% |

CV trên Nhánh 1 chọn cửa sổ 60 phiên với chênh lệch RMSE log return trung bình khoảng 0,000014. Hai nhánh dùng cửa sổ 60 phiên cho đối sánh chính. Ở Nhánh 1, cửa sổ 20 phiên có tỷ lệ trong dung sai ±1% cao hơn trên Test. Hai cửa sổ dùng cùng kiến trúc, seed và số lượt học. [Kết quả cửa sổ trên Nhánh 1](../reports/lookback.csv)

![Khảo sát cửa sổ GRU](../figures/lookback_metrics.png)

Đối sánh chính có 9 cấu hình duy nhất, gồm một Last-Close dùng chung và bốn cặp. XGBoost 38 biến và GRU 20 phiên bổ sung hai cấu hình Test, nâng tổng số lên 11. Bản ARIMA học lại trên toàn bộ dữ liệu có nhãn ước lượng giá đóng cửa phiên kế tiếp là 82,6189 nghìn VND/cổ phiếu, tăng 0,0956% từ mức 82,5400 ở cuối ngày 30/09/2025. Bản này minh họa đầu ra sau mốc dữ liệu. [Danh mục cấu hình đánh giá](../reports/evaluation_manifest.json) · [Dự báo phiên kế tiếp](../reports/latest_prediction.json)

## 7. Giải thích mô hình và phân tích lỗi

### 7.1. Permutation Importance

Với XGBoost của mỗi nhánh đã học trên Train, xáo trộn riêng từng cột Test 10 lần rồi đo mức tăng RMSE log return. Mức tăng lớn cho thấy dự báo của mô hình phụ thuộc nhiều hơn vào cột đó trong phép thử. Điểm âm nghĩa là sai số giảm sau khi xáo trộn. Cả hai nhánh có cùng ba cột đứng đầu là `ema_10_ratio`, `macd_ratio` và `return_5d`. Ở Nhánh 2, lợi nhuận VN-Index một phiên đứng thứ tư, với mức tăng RMSE log return trung bình khoảng 0,0000207. Thứ hạng này mô tả mức độ mô hình sử dụng tín hiệu trên Test. Chất lượng thêm cả nhóm biến được đánh giá riêng ở bảng đối sánh chính. [Kết quả Nhánh 1](../reports/permutation_importance.csv) · [Kết quả Nhánh 2](../reports/permutation_importance_financial.csv)

![Permutation Importance của XGBoost Nhánh 1](../figures/permutation_importance.png)

![Permutation Importance của XGBoost Nhánh 2](../figures/permutation_importance_financial.png)

### 7.2. Ba ca sai số giá lớn nhất

Ba phiên có sai số giá tuyệt đối lớn nhất của ARIMA. Các cột giá tính bằng nghìn VND/cổ phiếu. [Bảng ca lỗi](../reports/error_cases.csv)

| Ngày mục tiêu | Giá hôm trước | Giá thực tế | Giá dự báo | Sai số tuyệt đối | FPT thực tế | VN-Index cùng phiên |
|---|---:|---:|---:|---:|---:|---:|
| 03/04/2025 | 93,3561 | 86,8508 | 93,4497 | 6,5990 | −6,97% | −6,68% |
| 16/04/2025 | 88,7678 | 82,5641 | 88,8568 | 6,2926 | −6,99% | −1,42% |
| 03/02/2025 | 117,3808 | 111,3369 | 117,4984 | 6,1616 | −5,15% | −0,95% |

Cả ba phiên FPT giảm mạnh trong khi ARIMA(0,0,0) dự báo tăng khoảng 0,10%. Ngày 03/04/2025, FPT và VN-Index cùng giảm trên 6%. Ngày 16/04, FPT giảm 6,99% và VN-Index giảm 1,42%. Sau kỳ nghỉ, đầu vào 24/01 dự báo phiên 03/02. Các số VN-Index cùng phiên chỉ mô tả bối cảnh sau khi chấm.

### Phụ lục bổ trợ

SHAP dùng 100 hàng Train làm dữ liệu nền và giải thích 150 dự báo Test của XGBoost 32 biến.

![SHAP bổ trợ](../figures/appendix_shap.png)

STL mô tả xu thế, dao động theo chu kỳ quy ước 5 phiên và phần dư trên log giá. Chu kỳ quy ước phục vụ khảo sát. Kiểm tra giá trị dự báo của mùa vụ sẽ cần đánh giá một cấu hình mùa vụ trên log return qua các lượt kiểm định trong Train.

![STL bổ trợ](../figures/13_time_series_decomposition.png)
## Giới hạn nghiên cứu & Hướng phát triển

- **Thiết kế.** Test hiện hành nằm trong giai đoạn từng khảo sát ở thiết kế trước. Đánh giá trên một giai đoạn mới sẽ giúp kiểm tra khả năng lặp lại. Siêu tham số cố định giữa hai nhánh giúp đo ảnh hưởng của việc thêm biến trong cùng thiết lập. Một thí nghiệm tối ưu riêng từng nhánh sẽ trả lời một câu hỏi khác. Các chênh lệch cho biết hiệu năng dự báo trên mẫu Test này. Để đánh giá tác động nhân quả của từng biến cần một thiết kế nghiên cứu riêng.
- **Dữ liệu.** Giá lưu đã điều chỉnh. Ngày khả dụng của báo cáo quý và dữ liệu năm phần lớn dựa trên độ trễ giả định, còn dữ liệu WDI có thể đã được hiệu chỉnh sau thời điểm dự báo. Ưu tiên thu thập ngày và phiên bản công bố thực để tái dựng đầu vào sát thời điểm lịch sử. Ba hàng OHLC bất nhất và một ngày FPT chưa khớp lịch chỉ số nằm trước mẫu huấn luyện.
- **Độ ổn định.** GRU mới chạy với một seed và 12 lượt học. Permutation theo cột có thể phá thứ tự thời gian và chia phần đóng góp giữa các biến tương quan. Có thể thử thêm seed, độ dài cửa sổ và xáo trộn theo khối ở lần nghiên cứu kế tiếp.
- **Phạm vi sử dụng.** Đây là thực nghiệm học thuật trên một mã cổ phiếu, không phải khuyến nghị đầu tư. Đánh giá hiệu quả giao dịch cần một mô phỏng riêng có phí, trượt giá và quy tắc ra quyết định.
