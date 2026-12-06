# Dự báo giá đóng cửa FPT ở phiên kế tiếp

Báo cáo đồ án CS114. Nghiên cứu đo xem dữ liệu thị trường và vĩ mô có giúp giảm sai số dự báo giá đóng cửa FPT của phiên kế tiếp hay không. Hai nhánh được đối chiếu trên cùng các ngày mục tiêu, với 3.031 mẫu có nhãn từ 07/08/2013 đến 30/09/2025. [Toàn bộ kết quả Test](../reports/all_test_metrics.csv)

## Kết quả chính

- **ARIMA(1,0,0) được chọn qua 5 lượt CV trên Train** với MAE giá trung bình thấp nhất, 0,266401 nghìn đồng/cổ phiếu.
- **XGBoost Nhánh 1 có MAE Test thấp nhất**, 1,109982 nghìn đồng/cổ phiếu. Cấu hình này cũng có RMSE thấp nhất và R² cao nhất trên Test.
- **Nhánh 2 có MAE và RMSE cao hơn, R² thấp hơn ở cả bốn cặp** trên 455 phiên Test. Mức tăng MAE từ 5,83 đồng/cổ phiếu với XGBoost đến 51,45 đồng/cổ phiếu với ARIMA/SARIMAX.

## 1. Bài toán

Sau phiên $t$, nhóm dự báo **một giá đóng cửa** cho phiên giao dịch kế tiếp $t+1$. Mô hình ước lượng mức thay đổi tương đối trên thang log rồi quy đổi về mức giá theo đơn vị nghìn đồng/cổ phiếu.

$$r_{t+1}=\ln(C_{t+1}/C_t),\qquad \widehat C_{t+1}=C_t\exp(\widehat r_{t+1}).$$

Ví dụ, nếu giá hôm nay là 100 nghìn đồng/cổ phiếu và log return ước lượng là $\ln(1{,}01)\approx 0{,}00995$, giá dự báo là 101 nghìn đồng/cổ phiếu. Phép quy đổi cho phép các mô hình học sự thay đổi tương đối, rồi chấm sai số trên thang giá điều chỉnh của snapshot.

![Sơ đồ dự báo và đối sánh hai nhánh](../figures/00_two_branch_pipeline.png)

## 2. Dữ liệu và căn thời điểm công bố

### 2.1. Nguồn thực tế và cách thu thập

| Nguồn | Phạm vi và quan sát | Cách dùng |
|---|---|---|
| FPT OHLCV, Vietcap qua vnstock | 4.671 hàng lưu, 2007–30/09/2025 | 4.669 phiên sau lọc lịch HOSE. Giá nghìn VND/cổ phiếu, khối lượng tính bằng cổ phiếu. |
| VN-Index, DNSE và CafeF | 4.668 giá đóng cửa sau bổ sung 33 phiên và sửa 16 mức giá | Tính log return và độ biến động 20 phiên. |
| USD/VND, Investing.com | 4.893 quan sát, 2007–30/09/2025 | VND trên một USD. |
| XAU/USD, bản xuất Investing.com | 4.858 giá ngày, 01/01/2007–30/09/2025 | Nhân với tỷ giá để có VND mỗi ounce vàng quốc tế. |
| CPI và GDP năm, World Bank WDI Archives | 97 bản lưu theo tháng từ 04/2012 đến 07/2025 | Lạm phát cả năm theo % và GDP danh nghĩa cả năm theo USD hiện hành. |

Đối chiếu lịch từ năm 2013 cho thấy DNSE thiếu 33 phiên có giao dịch FPT. Dùng giá đóng cửa CafeF cho các phiên thiếu và 16 mức khác nhau trong các khoảng đối chiếu năm 2020. Báo cáo phiên của các công ty chứng khoán xác nhận các mức CafeF được kiểm tra chéo, như 869,91 điểm ngày 15/07/2020 và 903,98 điểm ngày 29/09/2020. Sau hiệu chỉnh, các phiên FPT trong phạm vi từ 2013 đều có giá đóng cửa VN-Index. Hai ngày HOSE đóng cửa được loại khỏi lịch phiên trước khi tính nhãn. [Lịch sử CafeF](https://cafef.vn/du-lieu/lich-su-giao-dich-vnindex-1.chn) · [Bản tin Funan](https://funan.com.vn/en/diem-tin-giao-dich-15072020.409463) · [Xác nhận lịch HOSE](https://baochinhphu.vn/hose-giao-dich-tro-lai-sau-hai-ngay-dong-cua-102233882.htm)

Tệp vàng do nhóm cung cấp. Bản báo cáo quý FPT lưu để đối chiếu do chuỗi 50 quý chưa có ngày công bố và phiên bản đầy đủ. Kiểm toán ghi nhận số điều chỉnh sau soát xét của quý II/2025 ở những phiên sớm hơn ngày có bản soát xét. Loại nhóm chỉ tiêu quý khỏi đầu vào giúp bảng chính dùng những nguồn có bằng chứng thời điểm tốt hơn. [Từ điển dữ liệu](../data/README.md) · [Kiểm toán chi tiết](../reports/data_quality_review.json)

### 2.2. Hai nhánh dữ liệu và ý nghĩa các biến

| Nhánh | Nội dung | Số biến |
|---|---|---:|
| 1 · Giá và kỹ thuật FPT | 5 OHLCV hiện tại + 23 chỉ báo + 4 biến nến | 32 |
| 2 · Giá và dữ liệu bổ trợ | 32 biến FPT + 4 biến thị trường + 2 biến WDI | 38 |

Các biến giá mô tả trạng thái giao dịch. Chỉ số, tỷ giá và vàng thay đổi theo ngày. CPI và GDP chỉ được cập nhật khi có bản lưu WDI khả dụng, nên có thể dùng cùng một quan sát qua nhiều phiên.

| Biến bổ trợ | Ý nghĩa/đơn vị | Mục đích thử nghiệm |
|---|---|---|
| `vnindex_return_1d` | Logarithm tỷ số hai mức đóng cửa VN-Index liên tiếp trong nguồn; không có đơn vị | Mô tả hướng chuyển động thị trường gần nhất trong lịch đã đối chiếu |
| `vnindex_volatility_20d` | Độ lệch chuẩn 20 log return thị trường, chia phương sai cho 20 | Mô tả giai đoạn thị trường bình lặng hay biến động mạnh |
| `usd_vnd_rate` | VND để mua một USD; tỷ giá tăng nghĩa là cần nhiều VND hơn | Thử thông tin bối cảnh tỷ giá, có thể liên quan thu nhập/chi phí ngoại tệ |
| `gold_vnd_per_ounce` | XAU/USD nhân USD/VND đã căn thời điểm; VND/ounce vàng quốc tế | Thử thông tin từ một thị trường tài sản khác |
| `cpi_annual_inflation_pct` | Lạm phát CPI cả năm, đơn vị % | Bối cảnh lạm phát trong năm gần nhất đủ điều kiện sử dụng |
| `gdp_usd` | GDP cả năm theo USD hiện hành | Mô tả quy mô kinh tế dài hạn; không thay cho tốc độ tăng GDP thực |

### 2.3. Ngày hiệu lực, dữ liệu thiếu và cửa sổ chung

Mỗi phiên lấy quan sát gần nhất đã khả dụng và còn trong giới hạn độ cũ. Bản WDI giữ giá trị và niên độ riêng của mỗi chỉ tiêu trong tháng lưu tương ứng.

| Nguồn | Ngày khả dụng | Độ cũ tối đa từ ngày khả dụng |
|---|---|---:|
| VN-Index, USD/VND và vàng | Ngày quan sát cộng 1 ngày lịch | 10 ngày |
| CPI và GDP năm | Ngày đầu tháng sau tháng lưu WDI | 550 ngày |

Ngày 30/06/2025 vẫn dùng GDP 2023. GDP 2024 khoảng 476,388 tỷ USD có trong bản WDI tháng 07/2025 và khả dụng theo quy tắc từ 01/08/2025. Bảng bổ trợ lưu tháng phát hành, niên độ và ngày khả dụng. [Hồ sơ các bản WDI](../data/raw/supplemental/wdi_annual_vintages_lineage.json)

Tệp giá lưu 4.671 hàng từ 02/01/2007 đến 30/09/2025. Pipeline bỏ hai ngày HOSE đóng cửa 23–24/01/2018, còn 4.669 phiên. Sau 49 phiên tích lũy cho SMA50, bảng kỹ thuật có 4.620 hàng. Chuỗi ngữ cảnh cố định từ 15/05/2013 có đủ 38 biến. Phiên đầu vào 06/08/2013 có đủ 60 phiên liên tiếp và được gán nhãn bằng ngày mục tiêu 07/08/2013. Bảng chung có 3.032 hàng gồm 3.031 nhãn và đầu vào 30/09/2025 dành cho dự báo.

Hai nhánh và các cấu hình bổ sung dùng cùng ngày. Pipeline kiểm tra tính liên tiếp bằng `session_index` và báo lỗi nếu còn thiếu biến bổ trợ trong ngữ cảnh chung từ 15/05/2013.

### 2.4. EDA: kiểm tra gì, rồi quyết định xử lý thế nào?

Phân tích khám phá dữ liệu (EDA) kiểm tra tính nhất quán, thang đo và những đặc điểm ảnh hưởng đến cách tạo đầu vào.

| Kiểm tra/biểu đồ | Kết quả quan sát | Ý nghĩa đối với xử lý |
|---|---|---|
| Kiểu ngày, sắp xếp, ngày trùng, ô thiếu | 4.669 phiên sau kiểm tra lịch, không có ô thiếu hoặc ngày trùng | Chuẩn hóa ngày, sắp tăng dần và báo lỗi khi đầu vào sai cấu trúc |
| Quan hệ OHLC | 3 hàng bất nhất: 17/08/2007, 10/06/2009, 07/12/2009 | Ghi rõ ngày và giữ nguyên nguồn; nằm trước mẫu thí nghiệm chung |
| Khối lượng bằng 0 và độ lớn | 0 phiên có volume bằng 0 sau lọc lịch; lớn nhất 23.514.300 cổ phiếu | Không coi 0 là ô thiếu; dùng `log(1+volume)` để biến đổi hữu hạn và giảm chênh lệch thang đo |
| Đường giá đóng cửa | Giá từ 1,61525 đến 118,073 nghìn VND | Mức giá thay đổi đáng kể theo giai đoạn; xem thêm tỷ lệ và log return thay vì chỉ độ chênh tuyệt đối |
| Phân phối lợi nhuận đơn giản | Trung bình 0,0644%, độ lệch chuẩn 1,9193%. Phân vị 1% và 99% là −4,9475% và +4,9717%. | Giữ các biến động lớn để phân tích sai số ở đuôi phân phối |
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
| Ridge Regression | 32 biến của phiên hiện tại | 38 biến của phiên hiện tại | StandardScaler + Ridge, thử alpha 10 và 100 |
| XGBoost Regressor | 32 biến của phiên hiện tại | 38 biến của phiên hiện tại | 120 cây, thử độ sâu 2 và 3, tốc độ học 0,04 |
| GRU | Cửa sổ nhiều phiên, 32 biến mỗi phiên | Cùng độ dài cửa sổ, 38 biến mỗi phiên | 1 lớp, 16 nút ẩn, 12 lượt học, thử 20 và 60 phiên |
| Họ ARIMA | ARIMA dùng chuỗi log return FPT | SARIMAX dùng chuỗi log return FPT và 6 biến bổ trợ | Thử bậc (0,0,0) và (1,0,0) cho ARIMA, dùng cùng bậc đã chọn cho SARIMAX |

Ridge chọn `alpha=100` và XGBoost chọn cây sâu 2. XGBoost cố định `subsample=0.85`, `colsample_bytree=0.85`, `min_child_weight=8`, `reg_lambda=3`, seed 42 và một luồng. GRU dùng Adam, tốc độ học 0,001, weight decay 0,0001, lô 64 mẫu và ngưỡng cắt gradient 1. GRU và mô hình thống kê học trên log return nhân 100 rồi quy đổi lại khi dự báo. [Cấu hình chọn trên Train](../reports/experiment_plan.json)

ARIMA và SARIMAX dùng cùng bậc **(1,0,0)**, có hệ số chặn và tắt thành phần mùa vụ. SARIMAX dùng 6 biến bổ trợ làm biến ngoại sinh, tức biến giải thích nằm ngoài chuỗi log return FPT. Các biến này được chuẩn hóa trên Train. Ridge, XGBoost và GRU dùng đủ 32 hoặc 38 biến theo nhánh. Trong mỗi cặp, siêu tham số chung được chọn bằng CV trên Nhánh 1 và áp dụng cho hai lần huấn luyện riêng. Các cặp dùng cùng 2.576 mẫu Train và 455 phiên Test.

## 5. Thiết kế đánh giá

Chia 85%/15% theo ngày mục tiêu, với 2.576 mẫu Train (07/08/2013–29/11/2023) và 455 mẫu Test (30/11/2023–30/09/2025). Mỗi dự báo dùng dữ liệu khả dụng sau khi các thị trường liên quan đã đóng cửa ở phiên liền trước ngày mục tiêu.

1. **Cố định cách so sánh từ Train.** `TimeSeriesSplit(n_splits=5, gap=1)` mở rộng tập học qua 430, 859, 1.288, 1.717 và 2.146 hàng. Mỗi lượt chừa một hàng giữa tập học và 429 hàng kiểm định. Quy đổi dự báo log return về giá rồi chọn theo MAE giá trung bình qua năm lượt. Mọi tham số chuẩn hóa được tính lại từ phần học của từng lượt và từng cấu hình.
2. **Chọn mô hình dự báo và chấm Test.** Xếp hạng các cấu hình trong bảng chính bằng MAE giá trung bình trên năm lượt CV. Huấn luyện từng cấu hình trên toàn bộ Train và giữ tham số đã học trong Test. ARIMA và SARIMAX cập nhật trạng thái khi có giá thực tế của phiên đã dự báo. GRU giữ nguyên trọng số và dùng cửa sổ kết thúc tại phiên phát dự báo.
3. **Tạo dự báo sau snapshot.** Sau khi lưu điểm Test, pipeline huấn luyện lại ARIMA trên các mẫu đã có nhãn đến hết 30/09/2025. Từ giá đóng cửa 82,5400 nghìn đồng/cổ phiếu, mô hình dự báo phiên 01/10/2025 ở mức 82,5994 trên thang giá điều chỉnh. Tệp mô hình này được lưu riêng với mô hình đánh giá đã học trên Train. [Kế hoạch](../reports/experiment_plan.json) · [Dự báo sau phiên 30/09/2025](../reports/latest_prediction.json)

Các độ đo giá dùng đủ 455 phiên Test. Gọi $e_t=\widehat C_t-C_t$ là sai số ở ngày mục tiêu $t$; gọi $\bar C$ là giá thực tế trung bình trong tập được chấm.

- **MAE** là trung bình $|e_t|$ và là tiêu chí chính. MAE 1,10 tương ứng mức lệch tuyệt đối trung bình khoảng 1.100 đồng/cổ phiếu.
- **RMSE** là căn bậc hai của trung bình $e_t^2$. Bình phương làm các phiên có sai số lớn ảnh hưởng mạnh hơn. RMSE và MAE cùng đơn vị nghìn đồng/cổ phiếu.
- **R²** bằng $1-\sum_t e_t^2/\sum_t(C_t-\bar C)^2$. Mẫu số đo độ phân tán của giá thật quanh trung bình của tập được chấm. Trên cùng 455 phiên, mẫu số giống nhau cho mọi mô hình nên RMSE càng thấp thì R² càng cao. Vì các dự báo một bước dùng giá đã quan sát của phiên liền trước để quy đổi về giá, sai số có thể nhỏ so với độ phân tán giá trên cả giai đoạn.

Điểm CV báo trung bình và độ lệch chuẩn mẫu của MAE giá qua năm lượt. Tệp kết quả giữ thêm MAE, RMSE và R² trên log return, MAPE giá và ba ngưỡng dung sai (±0,5%, ±1%, ±2%). Dung sai ±1% là tỷ lệ phiên mà sai số tuyệt đối chia cho giá thực tế không vượt 1%. MAPE lấy trung bình các sai số tương đối đó. Điểm từng lượt CV nằm ở phụ lục C. [Đủ độ đo](../reports/all_test_metrics.csv)

## 6. Kết quả hai nhánh

### 6.1. Đối sánh chính

MAE và RMSE tính bằng nghìn đồng/cổ phiếu theo thang đã điều chỉnh trên cùng 455 phiên Test. Cột ΔMAE lấy chênh lệch từ số liệu chưa làm tròn, theo công thức `(MAE N2 − MAE N1) × 1.000`. Ví dụ, ΔMAE của Ridge là +28,72, nghĩa là sai số tuyệt đối trung bình tăng khoảng 29 đồng trên mỗi cổ phiếu ở Nhánh 2.

| Phương pháp | MAE N1 ↓ | MAE N2 ↓ | RMSE N1 ↓ | RMSE N2 ↓ | R² N1 ↑ | R² N2 ↑ | ΔMAE (đồng/cổ phiếu) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ridge | 1,1229 | 1,1516 | 1,5794 | 1,6054 | 0,98858 | 0,98820 | +28,72 |
| XGBoost | 1,1100 | 1,1158 | 1,5610 | 1,5700 | 0,98885 | 0,98872 | +5,83 |
| GRU (20 phiên) | 1,1131 | 1,1378 | 1,5624 | 1,5869 | 0,98883 | 0,98848 | +24,68 |
| ARIMA / SARIMAX | 1,1105 | 1,1620 | 1,5644 | 1,6173 | 0,98880 | 0,98803 | +51,45 |

Nhánh 2 tăng MAE ở cả bốn cặp. Mức chênh lệch theo thứ tự Ridge, XGBoost, GRU và ARIMA/SARIMAX là **+28,72, +5,83, +24,68 và +51,45 đồng/cổ phiếu**. RMSE tăng và R² giảm ở cả bốn cặp trên 455 phiên này. [Bảng đối sánh ghép cặp](../reports/branch_comparison.csv)

**Chọn theo CV.** ARIMA(1,0,0) đạt MAE giá trung bình thấp nhất trong các cấu hình chính, ở mức 0,266401 nghìn đồng/cổ phiếu. Thiết lập được chọn cho các cặp là Ridge `alpha=100`, XGBoost sâu 2, GRU 20 phiên và ARIMA/SARIMAX bậc (1,0,0).

**Xếp hạng trên Test.** XGBoost Nhánh 1 có MAE thấp nhất, khoảng 1.109,98 đồng/cổ phiếu. Cấu hình này cũng có RMSE thấp nhất và R² cao nhất. Các chỉ số này mô tả kết quả trên 455 phiên Test. Mô hình dự báo sau snapshot được quyết định bằng điểm CV trên Train trước khi chấm Test. [Điểm của 10 cấu hình Test](../reports/all_test_metrics.csv)

![MAE, RMSE và chênh lệch MAE trên Test của hai nhánh](../figures/main_benchmark_metrics.png)

Mỗi điểm trên đồ thị là dự báo một bước có giá đóng cửa phiên trước làm mốc. Bảng sai số cho biết phần khác biệt giữa các đường dự báo vốn nằm gần nhau.

![Giá thực tế và dự báo, toàn Test và phần phóng to](../figures/main_benchmark_prices.png)

Bảng chính gồm 8 cấu hình theo cặp. Hai cấu hình phụ lục đưa tổng số cấu hình được chấm trên Test lên 10. [Danh mục cấu hình](../reports/evaluation_manifest.json)

## 7. Giải thích mô hình và phân tích lỗi

### 7.1. Permutation Importance trên giá

Với XGBoost ở từng nhánh, nhóm xáo trộn một cột đầu vào trên Test 10 lần và đo mức tăng MAE giá. Giá đóng cửa dùng để quy đổi vẫn gắn với phiên ban đầu kể cả khi cột giá trong đầu vào bị tráo. Nhánh 1 có mức tăng MAE trung bình lớn nhất khi tráo `volatility_5d` (0,002648 nghìn đồng/cổ phiếu), còn ở Nhánh 2 là `return_1d` (0,001636). Điểm âm biểu thị MAE giảm sau khi tráo. Các điểm mô tả mức phụ thuộc của XGBoost trong phép thử. [Kết quả Nhánh 1](../reports/permutation_importance.csv) · [Kết quả Nhánh 2](../reports/permutation_importance_market_macro.csv)

![Permutation Importance của XGBoost Nhánh 1](../figures/permutation_importance.png)

![Permutation Importance của XGBoost Nhánh 2](../figures/permutation_importance_market_macro.png)

### 7.2. Ba ca sai số giá lớn nhất

Ba phiên dưới đây có sai số tuyệt đối lớn nhất của ARIMA trên Test. Đây là cấu hình được chọn qua CV trên Train. Giá tính bằng nghìn đồng/cổ phiếu.

| Ngày mục tiêu | Giá phiên trước | Giá thực tế | Giá dự báo | Sai số tuyệt đối |
| --- | ---: | ---: | ---: | ---: |
| 03/04/2025 | 93,3561 | 86,8508 | 93,4428 | 6,5921 |
| 16/04/2025 | 88,7678 | 82,5641 | 88,8696 | 6,3055 |
| 03/02/2025 | 117,3808 | 111,3369 | 117,5037 | 6,1668 |

Phiên 03/04/2025 cho thấy dự báo một bước có thể lệch mạnh khi giá thực tế rời xa mức phiên trước, kể cả khi MAE chung thấp. [Bảng ca lỗi](../reports/error_cases.csv)

## Phụ lục

### A. XGBoost theo ba bộ đầu vào

| Đầu vào XGBoost | MAE ↓ | RMSE ↓ | R² ↑ |
| --- | ---: | ---: | ---: |
| 32 · FPT | 1,1100 | 1,5610 | 0,98885 |
| 36 · Thêm thị trường | 1,1123 | 1,5655 | 0,98878 |
| 38 · Thêm CPI và GDP theo bản WDI | 1,1158 | 1,5700 | 0,98872 |

Ba cấu hình dùng cùng thiết lập XGBoost. Thêm bốn biến thị trường làm MAE Test tăng **2,28 đồng/cổ phiếu**. Thêm CPI và GDP theo bản lưu làm MAE tăng tiếp **3,55 đồng/cổ phiếu**. [Kết quả chi tiết](../reports/ablation.csv)

### B. Cửa sổ GRU

| Cửa sổ Nhánh 1 | MAE CV ↓ | MAE Test ↓ | RMSE Test ↓ | R² Test ↑ |
| --- | ---: | ---: | ---: | ---: |
| 20 phiên | 0,271102 ± 0,208579 | 1,1131 | 1,5624 | 0,98883 |
| 60 phiên | 0,271118 ± 0,209001 | 1,1114 | 1,5618 | 0,98884 |

CV trên Nhánh 1 chọn cửa sổ 20 phiên. Hai nhánh dùng cùng cửa sổ ở đối sánh chính. [Kết quả cửa sổ](../reports/lookback.csv)

### C. Điểm MAE giá từng lượt CV

Mỗi cột là một lượt kiểm định trên Train, theo thứ tự thời gian. Đơn vị là nghìn đồng/cổ phiếu. Bảng trình bày thiết lập được dùng để chấm Test cho từng cấu hình. [Toàn bộ ứng viên CV](../reports/cv_candidate_summary.csv) · [Điểm từng lượt](../reports/cv_fold_metrics.csv) · [Ranh giới trong tệp tổng hợp](../reports/training_summary.json)

| Cấu hình | Lượt 1 | Lượt 2 | Lượt 3 | Lượt 4 | Lượt 5 | Trung bình |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ridge N1 | 0,069968 | 0,142784 | 0,186862 | 0,377534 | 0,588792 | 0,273188 |
| Ridge N2 | 0,070664 | 0,168407 | 0,184849 | 0,558654 | 0,590882 | 0,314691 |
| XGBoost N1 | 0,074660 | 0,142908 | 0,198071 | 0,371439 | 0,598489 | 0,277114 |
| XGBoost N2 | 0,076392 | 0,142694 | 0,198005 | 0,375173 | 0,595387 | 0,277530 |
| GRU 20 phiên N1 | 0,069162 | 0,142998 | 0,185577 | 0,371257 | 0,586514 | 0,271102 |
| GRU 20 phiên N2 | 0,069126 | 0,148073 | 0,184002 | 0,389049 | 0,585815 | 0,275213 |
| ARIMA N1 | 0,069550 | 0,137996 | 0,181956 | 0,364053 | 0,578449 | 0,266401 |
| SARIMAX N2 | 0,070692 | 0,138701 | 0,182337 | 0,363607 | 0,584573 | 0,267982 |
| XGBoost 36 biến | 0,075558 | 0,141830 | 0,198048 | 0,377722 | 0,594974 | 0,277626 |
| GRU 60 phiên N1 | 0,068776 | 0,142696 | 0,185620 | 0,371206 | 0,587289 | 0,271118 |

### D. SHAP và STL

SHAP dùng 100 hàng Train làm dữ liệu nền và giải thích 150 dự báo Test của XGBoost 32 biến.

![SHAP bổ trợ](../figures/appendix_shap.png)

STL mô tả xu thế, dao động theo chu kỳ quy ước 5 phiên và phần dư trên log giá. Chu kỳ quy ước phục vụ khảo sát. Kiểm tra giá trị dự báo của mùa vụ sẽ cần đánh giá một cấu hình mùa vụ trên log return qua các lượt kiểm định trong Train.

![STL bổ trợ](../figures/13_time_series_decomposition.png)

### E. Chẩn đoán log return và độ ổn định

**Khả năng dự báo biến động.** XGBoost Nhánh 1 đạt R² giá **0,988849**, nhưng trên log return, R² là **0,002895**, MAE là **0,012110** và RMSE là **0,017012**. Mức giá cao hay thấp phần lớn đến từ giá đã quan sát tại phiên phát dự báo. Do đó cần đọc sai số trên log return khi đánh giá khả năng dự báo phần biến động. [Điểm của 10 cấu hình](../reports/all_test_metrics.csv)

**Khoảng cách Train–Validation.** Với XGBoost Nhánh 1, R² log return nằm trong **0,118–0,309** trên phần Train và **−0,127 đến −0,038** trên Validation của năm fold. Chênh lệch cùng chiều ở cả năm fold cho thấy mô hình khớp Train tốt hơn rõ rệt. ARIMA có R² log return gần 0 trên cả hai phần. Riêng chênh lệch MAE quy ra đồng còn chịu ảnh hưởng của mặt bằng giá. Bảng ghi MAE, RMSE, R² giá, độ đo log return và MAPE ở từng fold cho đủ tám cấu hình chính. [Độ đo từng fold](../reports/diagnostics/train_validation.csv) · [Chênh lệch Validation − Train](../reports/diagnostics/train_validation_gaps.csv)

**Độ ổn định của so sánh hai nhánh.** Trên tám quý trong Test, XGBoost có một quý ΔMAE âm và GRU có ba quý ΔMAE âm. Khi lấy mẫu lại theo khối 20 phiên, khoảng mô tả phân vị 2,5–97,5% của ΔMAE XGBoost là **−1,50 đến +15,33 đồng/cổ phiếu**. Với GRU, khoảng này là **+0,16 đến +51,43 đồng/cổ phiếu**, sát 0 ở cận dưới. Kết quả theo khối mô tả độ nhạy trên giai đoạn Test đã khảo sát. [ΔMAE theo fold](../reports/diagnostics/paired_cv_delta.csv) · [ΔMAE theo quý](../reports/diagnostics/paired_quarterly_test.csv) · [Độ nhạy theo khối](../reports/diagnostics/paired_block_sensitivity.csv)

**Phiên biến động mạnh.** Trong 455 phiên Test, 23 phiên có độ lớn log return thực tế cao nhất chiếm **42,43%** tổng sai số giá bình phương của XGBoost Nhánh 1. Trên 432 phiên còn lại, MAE vẫn khoảng **937 đồng/cổ phiếu**. [Phân tích các phiên biến động mạnh](../reports/diagnostics/test_shock_concentration.csv)

Chạy `python src/diagnostics.py` sau khi huấn luyện để tái lập. Các phép fit bổ sung chỉ dùng Train của từng fold. Phân tích Test đọc dự báo đã lưu sau khi cấu hình được chọn.

## Giới hạn nghiên cứu & Hướng phát triển

- **Thiết kế.** Test hiện hành nằm trong giai đoạn từng khảo sát ở thiết kế trước. Đánh giá trên một giai đoạn mới sẽ giúp kiểm tra khả năng lặp lại. Siêu tham số cố định giữa hai nhánh giúp đo ảnh hưởng của việc thêm biến trong cùng thiết lập. Một thí nghiệm tối ưu riêng từng nhánh sẽ trả lời một câu hỏi khác. Các chênh lệch cho biết hiệu năng dự báo trên mẫu Test này. Để đánh giá tác động nhân quả của từng biến cần một thiết kế nghiên cứu riêng.
- **Dữ liệu.** Giá lưu đã điều chỉnh. WDI xác định được tháng của bản lưu và áp dụng ngày đầu tháng tiếp theo. Các nguồn giá ngày dùng độ trễ một ngày lịch, chưa được kiểm chứng đầy đủ theo giờ công bố và phiên bản nhà cung cấp. Ba hàng OHLC bất nhất và một ngày FPT chưa khớp lịch chỉ số nằm trước mẫu huấn luyện.
- **Độ ổn định.** GRU mới chạy với một seed và 12 lượt học. Permutation theo cột có thể phá thứ tự thời gian và chia phần đóng góp giữa các biến tương quan. Có thể thử thêm seed, độ dài cửa sổ và xáo trộn theo khối ở lần nghiên cứu kế tiếp.
- **Phạm vi sử dụng.** Đây là thực nghiệm học thuật trên một mã cổ phiếu, không phải khuyến nghị đầu tư. Đánh giá hiệu quả giao dịch cần một mô phỏng riêng có phí, trượt giá và quy tắc ra quyết định.
