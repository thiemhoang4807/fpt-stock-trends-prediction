# Dự báo giá đóng cửa FPT ở phiên kế tiếp

Báo cáo đồ án CS114. Nghiên cứu đo xem dữ liệu thị trường, vĩ mô và tài chính doanh nghiệp có giúp giảm sai số dự báo giá đóng cửa FPT của phiên kế tiếp hay không. Hai nhánh được đối chiếu trên cùng các ngày mục tiêu, với 3.031 mẫu có nhãn từ 07/08/2013 đến 30/09/2025. [Toàn bộ kết quả Test](../reports/all_test_metrics.csv)

## Kết quả chính

- Last-Close đạt **MAE 1,1097 nghìn đồng/cổ phiếu** và **R² 0,9888** trên 455 phiên Test. Đây là mốc trực tiếp để đo phần giá trị tăng thêm khi đã biết giá phiên trước.
- **Huber ở Nhánh 2 tăng 0,947% MAE so với Huber Nhánh 1** (1,1061 → 1,1166 nghìn đồng/cổ phiếu trên Test). Mức cải thiện MAE so với Last-Close của Huber Nhánh 2 là −0,622%.
- **Huber hiệu chỉnh (Nhánh 2)** được chọn bằng MAE giá trung bình thấp nhất qua 5 lượt CV trong Train (0,265568). 0/4 cặp đối chứng truyền thống giảm MAE khi thêm dữ liệu theo quy tắc trễ ban đầu.

## 1. Bài toán

Sau phiên $t$, nhóm dự báo **một giá đóng cửa** cho phiên giao dịch kế tiếp $t+1$. Mô hình ước lượng mức thay đổi tương đối trên thang log rồi quy đổi về mức giá theo đơn vị nghìn đồng/cổ phiếu.

$$r_{t+1}=\ln(C_{t+1}/C_t),\qquad \widehat C_{t+1}=C_t\exp(\widehat r_{t+1}).$$

Ví dụ, nếu giá hôm nay là 100 nghìn đồng/cổ phiếu và log return ước lượng là $\ln(1{,}01)\approx 0{,}00995$, giá dự báo là 101 nghìn đồng/cổ phiếu. Phép quy đổi cho phép các mô hình học sự thay đổi tương đối, rồi chấm sai số trên mức giá người dùng nhìn thấy.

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

Các biến giá mô tả trạng thái giao dịch, biến thị trường mô tả bối cảnh chung và biến tài chính mô tả hoạt động kinh doanh. Tần suất dữ liệu khác nhau giữa các nhóm. Giá, tỷ giá và vàng thay đổi theo ngày, còn các chỉ tiêu kinh doanh giữ nguyên giữa các kỳ công bố.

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
| VN-Index, USD/VND và vàng | Ngày quan sát cộng 1 ngày lịch trong đối sánh chuẩn | 10 ngày |
| Báo cáo tài chính | Cuối quý cộng 45 ngày | 150 ngày |
| CPI và GDP năm | Cuối năm cộng 180 ngày | 550 ngày |

Theo quy tắc này, số liệu CPI và GDP năm 2024 có thể dùng từ phiên 30/06/2025. Một giá trị quý hoặc năm được lặp trên nhiều hàng theo ngày vẫn chỉ đại diện cho một kỳ quan sát. Cặp Huber dùng hai đặc trưng VN-Index căn theo lúc sau đóng cửa, như mô tả trong mục 4.1.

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
| Huber | 32 biến FPT, biến đổi thang đo giá và khối lượng | 42 biến, trong đó hai biến VN-Index dùng dữ liệu đến hết phiên hiện tại | `alpha=50`, `epsilon=1.15`, nhân dự báo log return với `0.25` |

Ridge chọn `alpha=100` và XGBoost chọn cây sâu 2. XGBoost cố định `subsample=0.85`, `colsample_bytree=0.85`, `min_child_weight=8`, `reg_lambda=3`, seed 42 và một luồng. GRU dùng Adam, tốc độ học 0,001, weight decay 0,0001, lô 64 mẫu và ngưỡng cắt gradient 1. GRU và mô hình thống kê học trên log return nhân 100 rồi quy đổi lại khi dự báo. [Cấu hình chọn trên Train](../reports/experiment_plan.json)

ARIMA và SARIMAX dùng cùng bậc, có hệ số chặn và tắt thành phần mùa vụ. SARIMAX dùng 10 biến bổ trợ làm biến ngoại sinh, tức biến giải thích nằm ngoài chuỗi log return FPT. Các biến này được chuẩn hóa trên Train. Ridge, XGBoost và GRU dùng bảng 32 hoặc 42 biến chuẩn. Huber dùng cùng số cột và có bước biến đổi riêng ở mục 4.1. Trong mỗi cặp, siêu tham số được giữ cố định và trọng số được học lại theo dữ liệu đầu vào của từng cấu hình.

### 4.1. Cặp Huber dùng dữ liệu đã biết khi thị trường đóng cửa

Huber là hồi quy tuyến tính có phạt L2. Hàm mất mát gần bậc hai với sai số nhỏ và tăng tuyến tính khi sai số lớn, giúp giảm ảnh hưởng của các phiên biến động mạnh trong lúc học. Hai nhánh cùng biến đổi `open`, `high`, `low` thành log tỷ số so với giá đóng cửa hiện tại, lấy log của `close` và `ln(1 + volume)`. Các chỉ báo kỹ thuật khác được giữ nguyên. Bộ chuẩn hóa học trung bình và độ lệch chuẩn từ phần học của từng lượt. Khi fit Huber trên log return nhân 100, trọng số mỗi mẫu là giá đóng cửa hiện tại chia cho giá đóng cửa trung bình của phần học. Ở biến động nhỏ, cùng một sai lệch log return gây sai số tiền lớn hơn ở phiên có giá cao hơn.

Sau khi Huber ước lượng log return, nhóm giữ một phần tư mức ước lượng rồi quy đổi về giá. Cách này thu dự báo về gần mốc Last-Close. Các thiết lập được định hình từ khảo sát Ridge, Huber và hồi quy phân vị trên Train trước lượt chấm Test của phiên bản này. Đây là khảo sát có phạm vi, với một số cách biến đổi đầu vào và mức regularization, thay vì tìm tối ưu trên toàn bộ tổ hợp.

Ở Nhánh 2, cặp Huber dùng lợi nhuận VN-Index của chính phiên $t$ và độ lệch chuẩn log return chỉ số của 20 phiên tính đến $t$. Mốc phát dự báo của cấu hình này là sau khi cả giá FPT và giá VN-Index của phiên $t$ đã quan sát được. Hai cột này thay cho phiên bản trễ một ngày. Tám biến bổ trợ còn lại giữ quy tắc khả dụng ở mục 2.3. Số cột là 42. Vì vậy, kết quả Huber đo hiệu quả bổ trợ trong cách căn thời điểm của phương pháp này. Các cặp truyền thống ở trên vẫn đánh giá bộ bổ trợ theo quy tắc trễ ban đầu.

## 5. Thiết kế đánh giá

Chia 85%/15% theo ngày mục tiêu, với 2.576 mẫu Train (07/08/2013–29/11/2023) và 455 mẫu Test (30/11/2023–30/09/2025). Mỗi dự báo dùng dữ liệu khả dụng sau khi các thị trường liên quan đã đóng cửa ở phiên liền trước ngày mục tiêu.

1. **Cố định cách so sánh từ Train.** `TimeSeriesSplit(n_splits=5, gap=1)` mở rộng tập học qua 430, 859, 1.288, 1.717 và 2.146 hàng. Mỗi lượt chừa một hàng giữa tập học và 429 hàng kiểm định. Quy đổi dự báo log return về giá rồi chọn theo MAE giá trung bình qua năm lượt. Mọi tham số chuẩn hóa được tính lại từ phần học của từng lượt và từng cấu hình.
2. **Chọn mô hình dự báo và chấm Test.** Xếp hạng các cấu hình trong bảng chính bằng MAE giá trung bình trên năm lượt CV. Huấn luyện từng cấu hình trên toàn bộ Train và giữ tham số đã học trong Test. ARIMA và SARIMAX cập nhật trạng thái khi có giá thực tế của phiên đã dự báo. GRU giữ nguyên trọng số và dùng cửa sổ kết thúc tại phiên phát dự báo.
3. **Tạo dự báo sau snapshot.** Sau khi lưu điểm Test, huấn luyện lại mô hình được CV chọn trên toàn bộ phiên có nhãn. Tệp này được lưu riêng để dự báo sau phiên cuối. [Kế hoạch](../reports/experiment_plan.json) · [Ranh giới từng lượt CV](../reports/training_summary.json) · [Dự báo sau phiên 30/09/2025](../reports/latest_prediction.json)

Các độ đo giá dùng đủ 455 phiên Test. Gọi $e_t=\widehat C_t-C_t$ là sai số ở ngày mục tiêu $t$; gọi $\bar C$ là giá thực tế trung bình trong tập được chấm.

- **MAE** là trung bình $|e_t|$ và là tiêu chí chính. MAE 1,10 tương ứng mức lệch tuyệt đối trung bình khoảng 1.100 đồng/cổ phiếu.
- **RMSE** là căn bậc hai của trung bình $e_t^2$. Bình phương làm các phiên có sai số lớn ảnh hưởng mạnh hơn. RMSE và MAE cùng đơn vị nghìn đồng/cổ phiếu.
- **R²** bằng $1-\sum_t e_t^2/\sum_t(C_t-\bar C)^2$. Mốc trong công thức là dự báo bằng giá trung bình của tập được chấm. Last-Close có thể cho R² cao vì giá của hai phiên liền nhau thường gần nhau.
- **Mức cải thiện MAE so với Last-Close** bằng $100\times(1-\mathrm{MAE}_{\text{mô hình}}/\mathrm{MAE}_{\text{Last-Close}})$. Số dương nghĩa là giảm sai số tuyệt đối so với dùng giá phiên trước. Số âm nghĩa là sai số tăng.

Điểm CV báo trung bình và độ lệch chuẩn mẫu của MAE giá qua năm lượt. Tệp kết quả giữ thêm MAE/RMSE trên log return, MAPE giá và ba ngưỡng dung sai (±0,5%, ±1%, ±2%). Dung sai ±1% là tỷ lệ phiên mà sai số tuyệt đối chia cho giá thực tế không vượt 1%. MAPE lấy trung bình các sai số tương đối đó. [Đủ độ đo](../reports/all_test_metrics.csv) · [Ứng viên CV](../reports/cv_candidate_summary.csv) · [Kết quả từng lượt CV](../reports/cv_fold_metrics.csv)

## 6. Kết quả hai nhánh

### 6.1. Đối sánh chính

MAE và RMSE tính bằng nghìn đồng/cổ phiếu trên 455 phiên Test. Cột chênh lệch MAE bằng điểm Nhánh 2 trừ điểm Nhánh 1. Số âm biểu thị MAE thấp hơn khi thêm dữ liệu.

| Phương pháp | MAE N1 ↓ | MAE N2 ↓ | MAE N2 − N1 | RMSE N1 ↓ | RMSE N2 ↓ | R² N1 ↑ | R² N2 ↑ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Last-Close (mốc chung) | 1,1097 | 1,1097 | 0,0000 | 1,5623 | 1,5623 | 0,9888 | 0,9888 |
| Ridge | 1,1229 | 1,1517 | +0,0288 | 1,5794 | 1,6049 | 0,9886 | 0,9882 |
| XGBoost | 1,1100 | 1,1167 | +0,0067 | 1,5610 | 1,5730 | 0,9888 | 0,9887 |
| GRU (20 phiên) | 1,1131 | 1,1158 | +0,0027 | 1,5624 | 1,5706 | 0,9888 | 0,9887 |
| ARIMA / SARIMAX | 1,1105 | 1,2783 | +0,1679 | 1,5644 | 1,7452 | 0,9888 | 0,9861 |
| Huber hiệu chỉnh | 1,1061 | 1,1166 | +0,0105 | 1,5586 | 1,5674 | 0,9889 | 0,9888 |

Trong bốn cặp đối chứng truyền thống, 0 cặp giảm MAE khi đưa thêm dữ liệu với cách căn trễ của các cặp đó. Với Huber, MAE trên Train CV của Nhánh 1 và Nhánh 2 lần lượt là 0,266021 và 0,265568. Nhánh 2 có MAE thấp hơn ở 4/5 lượt CV. Trên Test, MAE của cặp Huber tăng 0,947% (1,1061 → 1,1166). So với Last-Close, mức cải thiện MAE của Huber Nhánh 2 là −0,622%. [Bảng đối sánh ghép cặp](../reports/branch_comparison.csv) · [Kết quả từng lượt CV](../reports/cv_fold_metrics.csv)

Cấu hình có MAE Test nhỏ nhất trong bảng chính là Huber hiệu chỉnh (Nhánh 1), với 1,1061 nghìn đồng/cổ phiếu. Mô hình dùng để dự báo sau snapshot được quyết định bằng Train CV. R² của Last-Close là 0,9888 trên Test, cho thấy mức nền cao khi đã quan sát giá phiên trước. Chênh lệch nhỏ về MAE cần được đọc theo số tiền và theo đúng giai đoạn chấm.

![MAE giá trong CV, MAE và RMSE giá trên Test của hai nhánh](../figures/main_benchmark_metrics.png)

Mỗi điểm trên đồ thị là dự báo một bước có giá đóng cửa phiên trước làm mốc. Bảng sai số cho biết phần khác biệt giữa các đường dự báo vốn nằm gần nhau.

![Giá thực tế và dự báo, toàn Test và phần phóng to](../figures/main_benchmark_prices.png)

### 6.2. Phân tích bổ sung · XGBoost với 38 biến

| Đầu vào XGBoost | MAE ↓ | RMSE ↓ | R² ↑ | Cải thiện MAE so Last-Close |
| --- | ---: | ---: | ---: | ---: |
| 32 · FPT | 1,1100 | 1,5610 | 0,9888 | −0,024% |
| 38 · Thêm thị trường và vĩ mô | 1,1164 | 1,5707 | 0,9887 | −0,601% |
| 42 · Thêm tài chính FPT | 1,1167 | 1,5730 | 0,9887 | −0,631% |

Ba cấu hình dùng cùng thiết lập XGBoost. Phép đối sánh cho thấy tác động của từng lượt thêm dữ liệu theo nhóm trong cách căn thời điểm chuẩn. [Kết quả chi tiết](../reports/ablation.csv)

### 6.3. Phân tích bổ sung · Cửa sổ GRU

| Cửa sổ | MAE CV ↓ | MAE Test ↓ | RMSE Test ↓ | R² Test ↑ |
| --- | ---: | ---: | ---: | ---: |
| GRU L=20 | 0,271102 ± 0,208579 | 1,1131 | 1,5624 | 0,9888 |
| GRU L=60 | 0,271118 ± 0,209001 | 1,1114 | 1,5618 | 0,9888 |

Nhóm chọn cửa sổ 20 phiên trên Nhánh 1 bằng MAE giá trung bình qua CV. Hai nhánh giữ cùng cửa sổ ở đối sánh chính. [Kết quả cửa sổ](../reports/lookback.csv)

Bảng chính có 11 cấu hình duy nhất. Hai phân tích bổ sung nâng tổng số lên 13 cấu hình Test. Sau khi đánh giá, nhóm học lại Huber hiệu chỉnh (Nhánh 2) trên toàn bộ mẫu có nhãn. Khi quan sát giá 82,5400 ở phiên 30/09/2025, bản học lại cho dự báo phiên kế tiếp 82,5812 nghìn đồng/cổ phiếu. [Danh mục cấu hình](../reports/evaluation_manifest.json) · [Dự báo phiên kế tiếp](../reports/latest_prediction.json)

## 7. Giải thích mô hình và phân tích lỗi

### 7.1. Permutation Importance trên giá

Với XGBoost ở từng nhánh, nhóm xáo trộn một cột đầu vào trên Test 10 lần và đo mức tăng MAE giá. Giá đóng cửa dùng để quy đổi vẫn gắn với phiên ban đầu kể cả khi cột giá trong đầu vào bị tráo. Nhánh 1 có mức tăng MAE trung bình lớn nhất khi tráo `volatility_5d` (0,002648 nghìn đồng/cổ phiếu), còn ở Nhánh 2 là `return_1d` (0,002319). Điểm âm biểu thị MAE giảm sau khi tráo. Các điểm mô tả mức phụ thuộc của XGBoost trong phép thử. [Kết quả Nhánh 1](../reports/permutation_importance.csv) · [Kết quả Nhánh 2](../reports/permutation_importance_financial.csv)

![Permutation Importance của XGBoost Nhánh 1](../figures/permutation_importance.png)

![Permutation Importance của XGBoost Nhánh 2](../figures/permutation_importance_financial.png)

### 7.2. Ba ca sai số giá lớn nhất

Ba phiên dưới đây có sai số tuyệt đối lớn nhất của cấu hình được Train CV chọn (Huber hiệu chỉnh, Nhánh 2). Giá tính bằng nghìn đồng/cổ phiếu.

| Ngày mục tiêu | Giá phiên trước | Giá thực tế | Giá dự báo | Sai số tuyệt đối |
| --- | ---: | ---: | ---: | ---: |
| 03/04/2025 | 93,3561 | 86,8508 | 93,5169 | 6,6661 |
| 16/04/2025 | 88,7678 | 82,5641 | 88,8556 | 6,2915 |
| 08/04/2025 | 86,4691 | 80,4253 | 86,7029 | 6,2776 |

Phiên 03/04/2025 cho thấy dự báo một bước có thể lệch mạnh khi giá thực tế rời xa mức phiên trước. Dùng Last-Close riêng ở phiên này sẽ có sai số 6,5054 nghìn đồng/cổ phiếu. [Bảng ca lỗi](../reports/error_cases.csv)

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
