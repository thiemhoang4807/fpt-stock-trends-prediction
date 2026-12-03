# Cẩm nang hiểu và thuyết trình dự án FPT

Mỗi mô hình trả về **giá đóng cửa FPT cho phiên giao dịch kế tiếp**. Ở bên trong, mô hình học biến động tương đối dưới dạng log return rồi quy đổi về giá. Thí nghiệm kiểm tra dữ liệu thị trường, vĩ mô và tài chính quý có giúp giảm sai số giá so với chỉ dùng dữ liệu FPT hay không.

Phần 0–2 giải thích đường đi từ dữ liệu gốc đến đặc trưng. Phần 3–6 giải thích cách học và chấm điểm. Phần 7–9 theo dõi một phiên thật, phân tích ca lỗi và ôn vấn đáp. Các ví dụ giả định dùng số tròn, còn kết quả thực nghiệm lấy từ `reports/`. [Sổ tay dữ liệu](../data/README.md) · [EDA và đặc trưng](EDA_VA_DAC_TRUNG.md)

## Tài liệu thuyết trình

Kịch bản chia 15 phút cho Hoàng, Dũng và Duy. Mở sẵn biểu đồ đối sánh và bảng kết quả để dùng trong phần vấn đáp. Notebook 04 minh họa phép tính trên một phiên, notebook 05 giải thích cách chia mẫu. [Kịch bản 15 phút](THUYET_TRINH_15_PHUT.md) · [Sơ đồ pipeline](../figures/00_two_branch_pipeline.png) · [Bảng điểm hai nhánh](../reports/branch_comparison.csv)

## 0. Học máy ở đây thật sự học điều gì?

Một hàng dữ liệu giống một phiếu bài tập. “Đầu vào” là những số đã biết khi hôm nay đóng cửa; “nhãn” là đáp án của ngày sau, chỉ biết khi ngày sau đã diễn ra. Máy xem nhiều phiếu quá khứ để tìm quy tắc, rồi dùng quy tắc đó cho một phiếu mới.

`t` là phiên hôm nay; `t+1` là phiên giao dịch kế tiếp. `C_t` là giá đóng cửa hôm nay. Dấu mũ như `r̂` nghĩa là dự báo chứ không phải số thật.

    r(t+1) = ln[C(t+1) / C(t)]

`ln` là logarithm tự nhiên. Không cần nhẩm logarithm để sử dụng mô hình: máy tính tính được. Tỷ số bằng 1 cho ln bằng 0; lớn hơn 1 cho ln dương; nhỏ hơn 1 cho ln âm. Phép `exp` đảo ngược `ln`.

Ví dụ giá hôm nay 100, mai thật sự 101:

    Tỷ số = 101/100 = 1,01
    Simple return = 1,01 − 1 = 0,01 = 1%
    Log return = ln(1,01) ≈ 0,00995033
    Đảo lại: 100 × exp(0,00995033) ≈ 101

Dự báo `r̂ = 0,00995033` cho giá 101. Dự báo `ln(0,99) ≈ −0,01005034` cho giá 99. Dự báo 0 cho giá 100. Phép exp luôn dương nên giá dự báo cũng dương khi giá hiện tại dương.

## Phần 1. Dữ liệu và tài chính cho người mới

### 1.1. Sáu cột giao dịch FPT

Một phiên là một ngày thị trường có giao dịch. “Phiên kế tiếp” không nhất thiết là ngày lịch tiếp theo: sau thứ sáu có thể là thứ hai, và còn có ngày nghỉ lễ.

Nguồn giá là Vietcap (VCI), được lấy qua `vnstock` bằng `Quote(symbol="FPT", source="VCI").history(..., interval="1D")`. Khi chạy lại thí nghiệm, dùng `python src/fetch_data.py --verify` để đối chiếu bản giá đã lưu. Script cũng có thể chuẩn hóa CSV xuất từ nhà cung cấp. Khả năng truy vấn trực tuyến phụ thuộc phiên bản `vnstock` và kết nối của nguồn. [Hướng dẫn dữ liệu](../data/README.md)

File chuẩn là data/raw/fpt/fpt_historical_price.csv:

| Cột | Đọc bằng ngôn ngữ đời thường | Kiểu/đơn vị | Ví dụ thật 29/09/2025 |
|---|---|---|---:|
| time | Ngày của phiên giao dịch | Ngày YYYY-MM-DD | 2025-09-29 |
| open | Giá mở cửa của phiên | Nghìn VND/cổ phiếu | 86,79750 |
| high | Giá cao nhất trong phiên | Nghìn VND/cổ phiếu | 86,79750 |
| low | Giá thấp nhất trong phiên | Nghìn VND/cổ phiếu | 84,75625 |
| close | Giá đóng cửa của phiên | Nghìn VND/cổ phiếu | 84,75625 |
| volume | Số cổ phiếu được giao dịch trong phiên theo nguồn | Cổ phiếu | 10.430.900 |

Close 84,75625 tương đương 84.756,25 đồng trên thang giá lịch sử của snapshot. Volume 10.430.900 là hơn mười triệu cổ phiếu, không phải số tiền giao dịch.

Snapshot lưu 4.671 hàng giá, từ 02/01/2007 đến 30/09/2025. Kiểm toán ghi nhận:

- Không có ô thiếu và không có ngày trùng.
- Hai hàng volume bằng 0 rơi vào ngày HOSE đóng cửa 23–24/01/2018. Pipeline loại hai ngày này trước khi tính biến và nhãn.
- Có 3 dòng OHLC bất nhất: 17/08/2007, 10/06/2009, 07/12/2009. Chúng được giữ và liệt kê trong audit, không âm thầm sửa bằng suy đoán.
- Có 4.668 cặp phiên liền nhau sau khi loại hai ngày HOSE đóng cửa. Sau khi đủ lịch sử chỉ báo, còn 4.619 hàng có đáp án. Hàng cuối giữ riêng để dự báo.
- Trung bình lợi nhuận ngày khoảng 0,0644%, độ lệch chuẩn khoảng 1,9193%.

“Bất nhất OHLC” chẳng hạn là high thấp hơn close hoặc low cao hơn open. Việc một dòng có số dương không bảo đảm các mối quan hệ giữa bốn giá đều đúng. Audit cho người đọc thấy điều này. Cohort thực nghiệm chung bắt đầu năm 2013 nên ba dòng lỗi cũ này không đi vào phần Train/Test hiện tại.

### 1.2. Giá lịch sử có thể đã được điều chỉnh

Các nguồn có thể điều chỉnh lại giá quá khứ khi công ty chia cổ phiếu thưởng, trả cổ tức bằng cổ phiếu hoặc có sự kiện doanh nghiệp. Ví dụ một cổ phiếu bị chia thành hai cổ phiếu không đồng nghĩa tài sản của cổ đông bỗng mất một nửa; chuỗi giá thường cần được điều chỉnh để dễ so sánh.

Dự án giữ thang giá của VCI. Archive lịch sử từng được căn cùng thang với một đoạn giá mới bằng hệ số 0,8875 trên các ngày chồng lấn; volume không nhân hệ số này. Vì vậy không nên gọi dữ liệu đang dùng là “giá khớp lệnh chưa điều chỉnh của thời điểm lịch sử”. Những số lẻ ở giá cũ có thể là hệ quả của điều chỉnh, không có nghĩa sàn đã cho khớp lệnh tại đúng mọi mức lẻ đó.

reports/data_lineage.json lưu nguồn, các bước điều chỉnh và mã băm. Mã băm là chuỗi nhận diện nội dung file: cùng nội dung tạo cùng mã, giúp kiểm tra có đang dùng đúng bản dữ liệu hay không.

Một giới hạn quan trọng: dùng các cột đúng thời điểm vẫn chưa tự động phục dựng được “bản dữ liệu mà nhà đầu tư thực sự nhìn thấy vào năm đó”. Giá và GDP có thể đã được nhà cung cấp sửa lại sau này. Tài liệu phải phân biệt chống nhìn trước bằng cách ghép ngày với việc có đủ mọi phiên bản công bố lịch sử.

### 1.3. Tại sao không còn chỉ dùng close và volume?

Nhánh 1 dùng cả năm trường OHLCV. Nhánh 2 kế thừa các trường và chỉ báo của Nhánh 1 trước khi bổ sung dữ liệu. Tổ hợp dành cho Ridge, XGBoost và GRU như sau.

| Nhánh | Đầu vào | Số biến |
|---|---|---:|
| Nhánh 1 — Giá và khối lượng FPT | 23 chỉ báo từ close/volume + 4 đặc trưng nến + 5 số OHLCV hiện tại | 32 |
| Nhánh 2 — Thêm dữ liệu bổ trợ | Toàn bộ 32 biến giá/kỹ thuật + 6 biến thị trường/vĩ mô + 4 chỉ tiêu tài chính quý FPT | 42 |

Năm cột giá hiện tại được đặt tên current_open, current_high, current_low, current_close, current_volume. Chúng là dữ liệu phiên t, đã biết khi phiên t đóng cửa. Bốn đặc trưng nến giúp mô hình đọc hình dạng của phiên: dao động rộng hay hẹp, đóng cửa cao hay thấp so với mở cửa, có nhảy giá khi mở cửa không, đóng cửa nằm gần đỉnh hay đáy.

Phụ lục XGBoost dùng thêm mốc 38 biến. Mốc này chỉ cộng 6 biến thị trường/vĩ mô vào Nhánh 1, giúp tách bước bổ sung vĩ mô khỏi bước bổ sung tài chính quý.

### 1.4. Thị trường, vĩ mô, tài chính doanh nghiệp và kỹ thuật khác nhau ra sao?

Hãy hình dung bốn nhóm thông tin:

- Thị trường chung là những gì đang xảy ra trên sàn nói chung, được mô tả ở đây bằng VN-Index.
- Vĩ mô là điều kiện của cả nền kinh tế: giá cả, quy mô sản xuất, tỷ giá.
- Vi mô/cơ bản doanh nghiệp là hoạt động kinh doanh và cấu trúc vốn của riêng FPT.
- Kỹ thuật là những gì rút ra trực tiếp từ đường giá và khối lượng giao dịch.

| Biến | Ý nghĩa đơn giản | Đừng nhầm với |
|---|---|---|
| USD/VND | Cần bao nhiêu VND để đổi 1 USD | Lợi nhuận của FPT |
| CPI | Chỉ số giá của một giỏ hàng hóa/dịch vụ tiêu dùng | Mức giá cổ phiếu |
| CPI YoY | Giá tiêu dùng tăng bao nhiêu phần trăm so với cùng kỳ năm trước | CPI gốc hoặc mức tăng tháng này so với tháng trước |
| GDP danh nghĩa bằng USD | Tổng giá trị sản phẩm/dịch vụ của nền kinh tế tính theo giá hiện hành, quy đổi USD | Tốc độ tăng GDP thực theo phần trăm |
| Vàng quy đổi VND | Giá vàng quốc tế USD/ounce nhân tỷ giá VND/USD | Giá vàng miếng SJC hoặc giá một lượng vàng trong nước |
| VN-Index | Chỉ số phản ánh biến động chung của nhóm cổ phiếu trong chỉ số trên HOSE, có đơn vị điểm | Giá của một cổ phiếu hoặc số tiền VND |
| Doanh thu thuần | Tiền bán hàng/dịch vụ sau các khoản giảm trừ doanh thu | Tiền lãi ròng |
| Lợi nhuận gộp | Doanh thu thuần trừ chi phí trực tiếp tạo sản phẩm/dịch vụ | Lợi nhuận cuối cùng sau mọi chi phí |
| EBIT | Lợi nhuận trước chi phí lãi vay và thuế | Lợi nhuận sau thuế hoặc mặc nhiên bằng dòng “lợi nhuận hoạt động” |
| LNST cổ đông công ty mẹ | Phần lãi sau thuế thuộc về cổ đông của công ty mẹ | Toàn bộ lãi hợp nhất gồm cả phần cổ đông không kiểm soát |
| Cổ phiếu lưu hành | Số cổ phiếu thuộc cổ đông, loại cổ phiếu quỹ theo định nghĩa nguồn | Volume giao dịch trong một ngày |

Ví dụ doanh thu thuần 100 đồng, giá vốn 60 đồng thì lợi nhuận gộp là 40 đồng. Nếu tiếp tục chi 20 đồng cho bán hàng/quản lý, 3 đồng lãi vay và 4 đồng thuế thì tiền lãi cuối cùng khác rất nhiều 40 đồng ban đầu. Mỗi dòng báo cáo trả lời một câu hỏi khác nhau.

Trong code hiện tại, EBIT được tính theo định nghĩa:

    EBIT = Lợi nhuận trước thuế + trị tuyệt đối chi phí lãi vay

Nguồn lưu chi phí lãi vay dưới dạng số âm, nên cần lấy trị tuyệt đối trước khi cộng. Với quý II/2025:

    3.141.032.584.460 + 216.761.295.705
    = 3.357.793.880.165 VND

Đó là fpt_ebit_vnd. Không lấy nguyên lợi nhuận hoạt động rồi gắn nhãn EBIT.

### 1.5. Dữ liệu bổ trợ từ đâu?

| Nguồn | Phạm vi và quan sát | Cách dùng |
|---|---|---|
| FPT OHLCV, Vietcap qua vnstock | 4.671 hàng lưu, 2007–30/09/2025 | 4.669 phiên sau lọc lịch HOSE. Giá nghìn VND/cổ phiếu, khối lượng tính bằng cổ phiếu. |
| VN-Index, DNSE và CafeF | 4.668 giá đóng cửa sau bổ sung 33 phiên và sửa 16 mức giá | Tính log return và độ biến động 20 phiên. |
| USD/VND, Investing.com | 4.893 quan sát, 2007–30/09/2025 | VND trên một USD. |
| XAU/USD, bản xuất Investing.com | 4.858 giá ngày, 01/01/2007–30/09/2025 | Nhân với tỷ giá để có VND mỗi ounce vàng quốc tế. |
| CPI năm, World Bank WDI `FP.CPI.TOTL.ZG` | 20 năm 2005–2024 | Tỷ lệ lạm phát cả năm, đơn vị %. |
| GDP năm, World Bank WDI `NY.GDP.MKTP.CD` | 20 năm 2005–2024 | GDP danh nghĩa cả năm, USD hiện hành. |
| Kết quả kinh doanh FPT, Vietcap qua vnstock | 50 quý liên tục 2013Q1–2025Q2 trong phạm vi dùng | Doanh thu thuần, lợi nhuận gộp, EBIT và lợi nhuận sau thuế của cổ đông công ty mẹ. |

Số cổ phiếu lưu hành trong tệp hiện có chỉ bắt đầu khả dụng từ năm 2018, muộn hơn mốc bắt đầu nghiên cứu. Bốn chỉ tiêu kết quả kinh doanh có chuỗi đủ dài để đưa vào bộ 42 biến.

### 1.6. Máy được biết thông tin lúc nào?

Giá VN-Index, USD/VND và vàng được dùng sau một ngày lịch, tối đa 10 ngày từ lúc khả dụng. Báo cáo tài chính dùng theo giả định cuối quý cộng 45 ngày, giữ tối đa 150 ngày. CPI và GDP dùng theo giả định cuối năm cộng 180 ngày, giữ tối đa 550 ngày. Ví dụ số 2024 dùng từ phiên 30/06/2025 theo quy tắc này. Ghép lùi theo thời điểm khả dụng. Số CPI 3,6211 được hiểu là 3,6211%. Các ngày công bố và phiên bản số liệu lịch sử chưa xác minh đầy đủ.

Ví dụ quý II/2025 kết thúc 30/06. Máy vẫn dùng báo cáo quý trước vào 13/08 nếu còn hạn. Từ 14/08 mới được chuyển sang số quý II theo giả định. Một số báo cáo được giữ trên nhiều hàng theo ngày, nhưng vẫn chỉ có một con số của quý đó. Các biến năm cũng hoạt động như vậy.

### 1.7. Từng cột dùng làm gì?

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

Ví dụ nếu XAU/USD là 3.833,93 USD/ounce và USD/VND là 26.421 VND/USD thì giá quy đổi là 3.833,93 × 26.421 = 101.296.264,53 VND/ounce. Hai cột đều phải có hiệu lực ở phiên dự báo. Nếu doanh thu thuần là 100 và giá vốn là 70 thì lợi nhuận gộp là 30. Nếu lợi nhuận trước thuế là 20 và lãi vay là 2 thì EBIT theo định nghĩa dự án là 22.

### 1.8. Độ phủ và mốc 2013

Tệp giá lưu 4.671 hàng từ 02/01/2007 đến 30/09/2025. Pipeline bỏ hai ngày HOSE đóng cửa 23–24/01/2018, còn 4.669 phiên. Sau 49 phiên tích lũy cho SMA50, bảng kỹ thuật có 4.620 hàng. Chuỗi chung đủ 42 biến từ 15/05/2013. Phiên đầu vào 06/08/2013 có đủ 60 phiên liên tiếp và được gán nhãn bằng ngày mục tiêu 07/08/2013. Bảng chung có 3.032 hàng gồm 3.031 nhãn và đầu vào 30/09/2025 dành cho dự báo.

Đối chiếu lịch từ năm 2013 cho thấy DNSE thiếu 33 phiên có giao dịch FPT. Dùng giá đóng cửa CafeF cho các phiên thiếu và 16 mức khác nhau trong các khoảng đối chiếu năm 2020. Báo cáo phiên của các công ty chứng khoán xác nhận các mức CafeF được kiểm tra chéo, như 869,91 điểm ngày 15/07/2020 và 903,98 điểm ngày 29/09/2020. Sau hiệu chỉnh, các phiên FPT trong phạm vi từ 2013 đều có giá đóng cửa VN-Index. Hai ngày HOSE đóng cửa được loại khỏi lịch phiên trước khi tính nhãn. [Lịch sử CafeF](https://cafef.vn/du-lieu/lich-su-giao-dich-vnindex-1.chn) · [Bản tin Funan](https://funan.com.vn/en/diem-tin-giao-dich-15072020.409463) · [Xác nhận lịch HOSE](https://baochinhphu.vn/hose-giao-dich-tro-lai-sau-hai-ngay-dong-cua-102233882.htm)

Ngày 30/09/2025 là hàng đầu vào dự báo cuối. Hàng này dùng CPI 2024 là 3,6211%, GDP 2024 khoảng 476,325 tỷ USD và báo cáo FPT quý II/2025. Giá vàng đóng cửa được dùng là 3.833,93 USD/ounce của 29/09. Có thể đối chiếu trực tiếp bằng bảng `data/processed/fpt_multisource_features.csv` và dữ liệu nguồn.

Các tệp gốc, độ trễ và từng bước kiểm tra lỗi được mô tả trong [sổ tay dữ liệu](../data/README.md) và [hướng dẫn kiểm tra trước khi bổ sung](HUONG_DAN_KIEM_TRA_VA_BO_SUNG_DU_LIEU.md).

## Phần 2. Từ giá và volume tạo ra 32 đặc trưng

### 2.1. Ký hiệu trước khi đọc công thức

P(t) là close phiên hiện tại t; P(t−1) là close phiên trước. V(t) là volume. N là số phiên trong một cửa sổ. Dấu chia “/”, cộng “+”, trừ “−”, nhân “×” có ý nghĩa thông thường.

Return 0,02 là tỷ lệ tương ứng mức tăng 2%. Nhân tỷ lệ với 100 để viết theo phần trăm. Riêng cột `cpi_annual_inflation_pct` đã lưu theo đơn vị %, ví dụ 3,6211 tương ứng lạm phát 3,6211%.

Đặc trưng là con số mô hình được nhìn. Nhãn/target là đáp án đúng mô hình cần học. Có đáp án trong bảng để chấm không có nghĩa được đưa đáp án đó vào đầu vào.

### 2.2. Đủ 23 cột kỹ thuật và công thức

| STT | Cột trong code | Công thức/ý nghĩa |
|---:|---|---|
| 1 | return_1d | P(t)/P(t−1) − 1: thay đổi từ phiên trước |
| 2 | return_2d | P(t)/P(t−2) − 1: thay đổi sau 2 phiên |
| 3 | return_5d | P(t)/P(t−5) − 1 |
| 4 | return_10d | P(t)/P(t−10) − 1 |
| 5 | return_20d | P(t)/P(t−20) − 1 |
| 6 | sma_5_ratio | P(t)/SMA5(t) − 1 |
| 7 | sma_10_ratio | P(t)/SMA10(t) − 1 |
| 8 | sma_20_ratio | P(t)/SMA20(t) − 1 |
| 9 | sma_50_ratio | P(t)/SMA50(t) − 1 |
| 10 | ema_5_ratio | P(t)/EMA5(t) − 1 |
| 11 | ema_10_ratio | P(t)/EMA10(t) − 1 |
| 12 | ema_20_ratio | P(t)/EMA20(t) − 1 |
| 13 | ema_50_ratio | P(t)/EMA50(t) − 1 |
| 14 | rsi_14 | RSI14/100; mức tăng gần đây so với mức giảm gần đây |
| 15 | macd_ratio | (EMA12 − EMA26)/P(t) |
| 16 | macd_signal_ratio | EMA9 của đường MACD, sau đó chia P(t) |
| 17 | macd_histogram_ratio | (MACD − đường Signal)/P(t) |
| 18 | bollinger_percent_b_20 | (P(t) − dải dưới)/(dải trên − dải dưới) |
| 19 | bollinger_width_20 | (dải trên − dải dưới)/SMA20 |
| 20 | volatility_5d | Độ lệch chuẩn của 5 return một phiên gần nhất |
| 21 | volatility_20d | Độ lệch chuẩn của 20 return một phiên gần nhất |
| 22 | log_volume_change_1d | log(1+V(t)) − log(1+V(t−1)) |
| 23 | log_volume_zscore_20d | [log(1+V(t)) − trung bình log-volume 20 phiên]/độ lệch chuẩn log-volume 20 phiên |

“Lag return” trong bảng này là thay đổi giữa hiện tại và N phiên trước, không phải nhãn return của tương lai và cũng không nhất thiết là cột return hôm trước được dịch nguyên sang hôm nay.

SMA là trung bình cộng giá trong N phiên gần nhất, gồm phiên t. Ratio dương nghĩa giá hiện tại ở trên mức trung bình, âm nghĩa ở dưới. Ví dụ ratio −0,02 là thấp hơn mức trung bình khoảng 2%.

EMA là trung bình có trọng số ưu tiên giá mới. Nó vẫn chỉ dùng quá khứ và hiện tại. Với chu kỳ N, tỷ trọng cho giá mới là 2/(N+1); phần còn lại cho trung bình cũ. Đây là ý nghĩa của alpha, không phải tham số bí ẩn.

RSI so sánh độ lớn các lần tăng và giảm gần đây. RSI cao nghĩa phần tăng đang mạnh hơn trong lịch sử gần; RSI thấp nghĩa phần giảm đang mạnh hơn. “Quá mua” thường được gọi khi RSI trên 70 và “quá bán” khi dưới 30. Hai mốc này là quy ước mô tả, không bảo đảm phiên kế tiếp đảo chiều. Trong dữ liệu mô hình, 70 được lưu thành 0,70 và 30 thành 0,30.

MACD lấy một đường EMA ngắn trừ một đường EMA dài. Đường Signal là trung bình EMA tiếp theo của chính đường MACD. Histogram là chênh giữa MACD và Signal; dương khi MACD nằm trên Signal. Chia cả ba cho close làm chúng bớt lệ thuộc vào việc cổ phiếu đang có giá 10 hay 100.

Bollinger tạo một “hành lang” quanh SMA20:

    Dải trên = SMA20 + 2 × độ lệch chuẩn của 20 giá close
    Dải dưới = SMA20 − 2 × độ lệch chuẩn của 20 giá close

%B cho biết giá nằm ở đâu trong hành lang. 0 là tại dải dưới, 0,5 ở giữa, 1 tại dải trên. Nó có thể nhỏ hơn 0 hoặc lớn hơn 1 nếu giá ra ngoài dải. Bandwidth đo hành lang rộng bao nhiêu so với trung bình, không đo trực tiếp xác suất giá tăng.

Volatility là độ phân tán của return. Chuỗi giá tăng đều mỗi ngày có thể có volatility nhỏ, dù xu hướng tăng rõ. Chuỗi lúc tăng mạnh lúc giảm mạnh có volatility lớn. Volatility không mang sẵn dấu Tăng/Giảm của ngày sau.

Logarithm, viết log, nén những con số rất lớn lại. Tăng volume từ một triệu lên hai triệu và từ hai triệu lên bốn triệu cùng là nhân đôi; log giúp biểu diễn hai bước này gần nhau về độ lớn. Dùng log(1+V) thay vì log(V) để volume 0 không gây lỗi.

Z-score trả lời “giá trị hiện tại cách mức bình thường bao nhiêu độ lệch chuẩn?”. Nếu trung bình là 100, độ lệch chuẩn 5, giá trị 110 thì z-score = (110−100)/5 = 2. Trong code thực tế áp trên log-volume, không phải trực tiếp 110 cổ phiếu của ví dụ này.

### 2.3. Bốn biến nến và năm biến gốc

| Biến | Công thức | Hiểu bằng hình ảnh |
|---|---|---|
| candle_range_pct | (high−low)/close | Trong ngày giá quét qua khoảng rộng hay hẹp |
| candle_body_pct | (close−open)/open | Từ mở cửa tới đóng cửa tăng hay giảm bao nhiêu |
| overnight_gap_pct | open(t)/close(t−1)−1 | Mở cửa hôm nay đã khác close hôm qua bao nhiêu |
| close_location_in_range | (close−low)/(high−low) | Close nằm gần đáy 0 hay gần đỉnh 1 |
| current_open | open(t) | Giá mở cửa hiện tại |
| current_high | high(t) | Giá cao nhất hiện tại |
| current_low | low(t) | Giá thấp nhất hiện tại |
| current_close | close(t) | Giá đóng cửa hiện tại |
| current_volume | volume(t) | Khối lượng hiện tại |

Nếu high = low, không thể chia cho 0 trong biến vị trí close. Code gán vị trí 0,5, nghĩa trung tính: cả phiên chỉ có một mức giá nên không có “gần đáy” hay “gần đỉnh” khác nhau.

Nhánh 1 có 23 + 4 + 5 = 32 cột. Nhánh 2 có 32 + 6 + 4 = 42 cột. Trong bảng huấn luyện, `current_close` thuộc đầu vào đã biết, còn `next_close` là giá phiên mục tiêu để tính nhãn và chấm điểm.

### 2.4. Tự làm tính với năm ngày giả định

Các con số dưới đây là ví dụ học toán, không phải dữ liệu FPT. Năm điểm không đủ tính đầy đủ RSI14, EMA26 hay SMA50 thật. Vì thế ví dụ dùng cửa sổ ngắn để nhìn được phép tính; code mô hình vẫn dùng đúng các cửa sổ đã ghi trong tên cột.

| Ngày giả định | Close | Volume | Chênh close với hôm trước |
|---:|---:|---:|---:|
| 1 | 10 | 100 | Chưa có |
| 2 | 12 | 120 | +2 |
| 3 | 11 | 90 | −1 |
| 4 | 14 | 150 | +3 |
| 5 | 13 | 130 | −1 |

#### Return: phần tăng/giảm chia cho giá ban đầu

Ngày 2:

    (12−10)/10 = 2/10 = 0,20 = 20%

Ngày 3:

    (11−12)/12 = −1/12 ≈ −0,08333 = −8,333%

Ngày 4:

    (14−11)/11 = 3/11 ≈ 0,27273 = 27,273%

Ngày 5:

    (13−14)/14 = −1/14 ≈ −0,07143 = −7,143%

Return 2 phiên ở ngày 5 là 13/11−1 = 2/11 ≈ 18,182%. Không lấy return ngày 4 cộng return ngày 5 để mặc nhiên được return gộp; tỷ lệ tăng/giảm theo các mẫu số khác nhau cần được ghép đúng.

#### SMA3: cộng ba giá rồi chia ba

Ngày 3:

    (10+12+11)/3 = 33/3 = 11

Ngày 4 bỏ ngày 1 ra, thêm ngày 4:

    (12+11+14)/3 = 37/3 ≈ 12,3333

Ngày 5:

    (11+14+13)/3 = 38/3 ≈ 12,6667

Ratio ở ngày 5 là 13/12,6667−1 ≈ 0,02632, tức close cao hơn SMA3 khoảng 2,632%.

#### EMA3: nửa giá mới, nửa trung bình cũ

Chu kỳ N=3 nên tỷ trọng mới = 2/(3+1)=0,5. Bắt đầu EMA đầu tiên bằng 10:

    Ngày 1: EMA = 10
    Ngày 2: 0,5×12 + 0,5×10 = 6+5 = 11
    Ngày 3: 0,5×11 + 0,5×11 = 11
    Ngày 4: 0,5×14 + 0,5×11 = 7+5,5 = 12,5
    Ngày 5: 0,5×13 + 0,5×12,5 = 6,5+6,25 = 12,75

Tại ngày 5, EMA3 ratio = 13/12,75−1 ≈ 1,961%. EMA và SMA khác nhau vì EMA ưu tiên giá mới hơn.

Code dùng adjust=False, nghĩa là tính đệ quy như các phép tính trên. min_periods=N nghĩa là dù nội bộ đã có phép tính từ đầu, chỉ xuất kết quả sau khi đủ N quan sát.

#### RSI rút gọn 2 thay đổi: so phần tăng với phần giảm

Ta dùng chu kỳ 2 để học phép tính. Dãy thay đổi là +2, −1, +3, −1. Tách mỗi thay đổi thành hai cột:

| Chuyển tiếp | Phần tăng | Phần giảm, lấy độ lớn dương |
|---|---:|---:|
| 10 → 12 | 2 | 0 |
| 12 → 11 | 0 | 1 |
| 11 → 14 | 3 | 0 |
| 14 → 13 | 0 | 1 |

Giống cách đệ quy code dùng với chu kỳ rút gọn, khởi đầu từ thay đổi đầu tiên: tăng bình quân = 2, giảm bình quân = 0. Chu kỳ 2 cho tỷ trọng mới 1/2:

    Sau thay đổi −1:
    Tăng bình quân = 0,5×0 + 0,5×2 = 1
    Giảm bình quân = 0,5×1 + 0,5×0 = 0,5
    RS = 1/0,5 = 2
    RSI = 100 − 100/(1+2)
        = 100 − 33,3333 = 66,6667

Sau thay đổi +3:

    Tăng bình quân = 0,5×3 + 0,5×1 = 2
    Giảm bình quân = 0,5×0 + 0,5×0,5 = 0,25
    RS = 2/0,25 = 8
    RSI = 100 − 100/9 ≈ 88,8889

Sau thay đổi −1:

    Tăng bình quân = 0,5×0 + 0,5×2 = 1
    Giảm bình quân = 0,5×1 + 0,5×0,25 = 0,625
    RS = 1/0,625 = 1,6
    RSI = 100 − 100/2,6 ≈ 61,5385

Code thật dùng chu kỳ 14. Mỗi bước giữ 13/14 phần mức bình quân cũ và thêm 1/14 phần biến động mới. “Wilder smoothing” chính là quy tắc giữ phần cũ nhiều hơn này; không cần học thuộc tên để hiểu phép cộng và chia. Với `ewm(adjust=False)`, code khởi tạo từ biến động đầu tiên như ví dụ; `min_periods=14` chỉ trì hoãn hiển thị tới khi có đủ 14 thay đổi, không có nghĩa khởi tạo bằng trung bình cộng của 14 thay đổi đầu. Vì vậy kết quả đầu chuỗi có thể khác phần mềm dùng cách khởi tạo khác. Kết quả chia 100 trước khi đưa vào mô hình. Nếu chỉ có tăng và không có giảm, code xử lý riêng để RSI bằng 100; nếu không tăng cũng không giảm thì dùng 50.

#### MACD rút gọn: trừ hai EMA

Ví dụ dùng EMA nhanh 2, EMA chậm 3. Với EMA2, tỷ trọng mới là 2/(2+1)=2/3. EMA3 là dãy vừa tính.

    EMA2 ngày 2 = (2/3)×12 + (1/3)×10 ≈ 11,3333
    EMA2 ngày 3 = (2/3)×11 + (1/3)×11,3333 ≈ 11,1111
    EMA2 ngày 4 = (2/3)×14 + (1/3)×11,1111 ≈ 13,0370
    EMA2 ngày 5 = (2/3)×13 + (1/3)×13,0370 ≈ 13,0123

Trừ EMA nhanh cho EMA chậm:

| Ngày | EMA2 | EMA3 | MACD rút gọn |
|---:|---:|---:|---:|
| 1 | 10,0000 | 10,0000 | 0,0000 |
| 2 | 11,3333 | 11,0000 | 0,3333 |
| 3 | 11,1111 | 11,0000 | 0,1111 |
| 4 | 13,0370 | 12,5000 | 0,5370 |
| 5 | 13,0123 | 12,7500 | 0,2623 |

Đường Signal rút gọn dùng EMA2 của dãy MACD:

    Signal ngày 1 = 0
    Ngày 2: (2/3)×0,3333 + (1/3)×0 ≈ 0,2222
    Ngày 3: (2/3)×0,1111 + (1/3)×0,2222 ≈ 0,1481
    Ngày 4: (2/3)×0,5370 + (1/3)×0,1481 ≈ 0,4074
    Ngày 5: (2/3)×0,2623 + (1/3)×0,4074 ≈ 0,3107

Histogram ngày 5 = 0,2623−0,3107 ≈ −0,0484. Bản thật thay 2/3/2 của ví dụ bằng 12/26/9, có kiểm tra đủ lịch sử, rồi chia MACD, Signal, Histogram cho close.

#### Bollinger Bands: dựng hành lang quanh trung bình

Dùng ba giá ngày 1–3 là 10,12,11 để tính nhẩm:

    Trung bình = (10+12+11)/3 = 11
    Sai lệch với trung bình: −1, +1, 0
    Bình phương sai lệch: 1, 1, 0
    Trung bình bình phương = (1+1+0)/3 = 2/3
    Độ lệch chuẩn = căn(2/3) ≈ 0,8165

Căn bậc hai ở đây là phép đảo của bình phương. Số 0,8165 khi bình phương trở lại xấp xỉ 0,6667.

    Dải trên = 11 + 2×0,8165 = 12,6330
    Dải dưới = 11 − 2×0,8165 = 9,3670
    %B ngày 3 = (11−9,3670)/(12,6330−9,3670)
               = 1,6330/3,2660 = 0,5
    Bandwidth = 3,2660/11 ≈ 0,2969 = 29,69%

Trong code, ddof=0 nghĩa là ở bước trung bình bình phương, chia cho đúng số điểm N: ví dụ này chia 3. Một cách thống kê khác chia N−1 để ước lượng từ mẫu; code đã chọn rõ cách chia N. Bản mô hình dùng 20 close, không dùng ba close.

#### Volatility: giá dao động có đều không?

Dùng ba return đầu: 0,20; −0,083333; 0,272727.

    Trung bình return
    = (0,20−0,083333+0,272727)/3 ≈ 0,129798

Lấy từng return trừ trung bình rồi bình phương:

    (0,20−0,129798)^2 ≈ 0,004928
    (−0,083333−0,129798)^2 ≈ 0,045425
    (0,272727−0,129798)^2 ≈ 0,020429

Sau đó:

    Trung bình bình phương
    = (0,004928+0,045425+0,020429)/3 ≈ 0,023594
    Căn(0,023594) ≈ 0,153603 = 15,3603%

Đây là độ dao động của ví dụ có biến động rất lớn, không phải dự báo ngày mai tăng 15,36%. Bản thật dùng cửa sổ 5 và 20 return.

#### Log-volume: không cần tính tay logarithm để hiểu vai trò

Từ volume 100 lên 120:

    log(1+120)−log(1+100)
    = log(121)−log(101)
    ≈ 0,1807

Máy tính thực hiện log. Điều cần hiểu là giá trị dương khi volume tăng, âm khi volume giảm, và số cực lớn bị nén bớt. Để tạo z-score, máy tính lấy trung bình và độ lệch chuẩn của 20 log-volume gần nhất rồi tính khoảng cách chuẩn hóa như ví dụ 110,100,5 ở trên.

### 2.5. Vì sao mất 49 hàng đầu?

SMA50 cần 50 phiên mới có kết quả. Ở phiên 1 chỉ có một giá, không thể có trung bình 50 giá thật. 49 hàng đầu vì vậy chưa đủ đầu vào và bị bỏ khỏi bảng đặc trưng hoàn chỉnh.

Đoạn cần tích lũy lịch sử này gọi là warm-up, tức thời gian “khởi động” của chỉ báo. Không lấy 49 giá tương lai điền ngược để giữ đủ hàng.

Sau bước này, bảng kỹ thuật có 4.620 hàng. Phần 1.8 giải thích vì sao khi ghép dữ liệu bổ trợ và yêu cầu lịch sử liên tiếp, tập so sánh chung thu hẹp còn 3.032 hàng.

### 2.6. Tại sao dùng những công thức đó, thay vì đưa nguyên cả bảng giá?

Một hàng OHLCV chỉ mô tả một phiên. Nó chưa nói trực tiếp phiên đó khác mức thường gặp trong tháng ra sao. Tạo đặc trưng là **viết lại lịch sử thành các câu hỏi bằng con số**, để mô hình không phải tự tìm lại mọi phép tính từ đầu.

| Nhóm công thức | Vấn đề muốn biểu diễn | Vì sao tính như vậy? | Khi đọc cần nhớ |
|---|---|---|---|
| Return 1/2/5/10/20 phiên | Giá vừa đi theo hướng nào, trong bao lâu? | Chia giá hiện tại cho giá k phiên trước để đo thay đổi tương đối; từ 10 lên 11 và từ 100 lên 110 đều là 10% | Return 5 phiên là một thay đổi tích lũy 5 phiên, không phải trung bình 5 return |
| Close/SMA − 1 | Hôm nay cao/thấp bao nhiêu so với mức trung bình gần đây? | Trung bình giảm ảnh hưởng của một phiên; tỷ lệ đặt các giai đoạn giá khác nhau vào thang gần nhau | Chu kỳ 5 phản ứng nhanh, 50 chậm; “trên trung bình” chưa quyết định ngày mai |
| Close/EMA − 1 | Giá mới đang lệch khỏi một mức nền ưu tiên thông tin gần đây thế nào? | EMA cho giá mới trọng số lớn hơn nhưng vẫn giữ thông tin cũ | Nhanh hơn không đồng nghĩa chính xác hơn; chọn nhiều chu kỳ để thử các khoảng nhìn |
| RSI | Những lần tăng đang mạnh hơn hay những lần giảm đang mạnh hơn? | Tách phần tăng/phần giảm, làm trung bình có trọng số rồi đưa về thang 0–100 | Không đo xác suất tăng; dự án chia 100 để lưu 0–1 |
| MACD/Signal/Histogram | Xu hướng ngắn đang tách xa hay quay lại xu hướng dài? | EMA12 − EMA26 đo chênh; EMA9 của chênh tạo mức nền; histogram đo chênh so với nền này | Chia cho close làm giảm lệ thuộc mức giá tuyệt đối; ba cột liên quan nhau nên không phải ba nguồn thông tin độc lập |
| Bollinger %B | Giá nằm thấp/cao trong hành lang dao động gần đây? | Dùng trung bình ± 2 độ lệch chuẩn, rồi đo vị trí tương đối trong hành lang | Dải là cách mô tả, không phải khoảng chắc chắn 95% cho giá ngày mai |
| Bollinger width | Giai đoạn vừa qua đang co hẹp hay mở rộng mức dao động giá? | Độ rộng dải chia cho SMA giúp so các giai đoạn giá 10 và 100 | Độ rộng tăng chưa cho biết hướng tăng hay giảm |
| Volatility 5/20 | Lợi nhuận các phiên đang đều hay thất thường? | Độ lệch chuẩn đo mức lệch khỏi trung bình, không bị các dấu dương/âm triệt tiêu như khi chỉ lấy trung bình | Volatility của FPT dùng simple return; của VN-Index dùng log return theo code hiện tại |
| Log-volume change | Mức giao dịch hôm nay tăng/giảm tương đối ra sao? | Hiệu hai log gần với log của tỷ số, nén khoảng chênh khối lượng rất lớn | `+1` giúp nhận volume bằng 0; không biến khối lượng thành tiền |
| Log-volume z-score | Hôm nay có giao dịch bất thường so với 20 phiên gần nhất không? | Trừ mức nền rồi chia độ lệch chuẩn, quy đổi thành số “bước dao động thường gặp” | Đây là chuẩn hóa cuốn chiếu từng ngày, khác `StandardScaler` học trên Train |
| Biên độ nến | Phiên hiện tại dao động rộng đến đâu? | `(high−low)/close` biến khoảng giá thành tỷ lệ | Giá giảm mạnh và tăng mạnh đều có thể tạo biên độ lớn |
| Thân nến | Từ lúc mở đến đóng cửa, giá tăng/giảm bao nhiêu? | `(close−open)/open` chỉ đo đoạn trong phiên | Khác return đóng cửa–đóng cửa vì chưa gồm nhảy giá khi mở cửa |
| Overnight gap | Giá vừa mở phiên có chênh khỏi đóng cửa phiên trước không? | `open/previous_close−1` tách riêng biến động giữa hai phiên | “Overnight” có thể kéo dài cuối tuần/ngày lễ, không luôn là đúng một đêm |
| Vị trí close | Phiên đóng gần đầu trên hay đầu dưới khoảng giá? | `(close−low)/(high−low)` dùng toàn khoảng ngày làm thước | Khi high=low, không có khoảng để đo; code dùng 0,5 |
| Năm số OHLCV hiện tại | Mức giá, khối lượng và hình dạng hiện tại là bao nhiêu? | Giữ dữ liệu gốc bên cạnh các tỷ lệ để mô hình có cả mức và thay đổi | Nhiều số cùng phản ánh close nên có tương quan; thêm cột không tự thêm thông tin độc lập |

Ví dụ `close=102`, SMA5=100 cho ratio `102/100−1=0,02`. Mô hình nhìn thấy “cao hơn nền 2%”, thay vì phải phân biệt 102 nghìn và 100 nghìn một cách tuyệt đối. Nhưng nếu đưa thêm USD/VND=26.421, doanh thu hơn 16 nghìn tỷ và RSI=0,6 vào một mô hình tuyến tính, các thang số rất khác nhau; lúc đó cần chuẩn hóa phù hợp ở bước mô hình, được giải thích tại phần 4.3.

Tại sao giữ cả SMA, EMA và MACD dù chúng liên quan? Đó là một tập ứng viên nhỏ, dễ giải thích cho ba góc nhìn mức nền, phản ứng nhanh và chênh xu hướng. Sau đó dùng đối sánh và permutation để kiểm tra mô hình phụ thuộc chúng ra sao. Không tuyên bố mỗi công thức là một tín hiệu tài chính độc lập đã được chứng minh có khả năng sinh lợi.

### 2.7. EDA: xem gì trong từng hình và kiểm tra để làm gì?

EDA viết đầy đủ là *Exploratory Data Analysis*, nghĩa là xem xét dữ liệu trước khi kết luận về mô hình. Nó giống kiểm tra nguyên liệu và dụng cụ trước khi nấu: dữ liệu sai đơn vị hay sai ngày có thể tạo điểm số đẹp nhưng không có ý nghĩa.

**Bước 1 — Kiểm tra bảng có thể dùng được.** `load_price_data` đổi ngày, đổi số, kiểm tra ô thiếu, trùng ngày, giá không dương, khối lượng âm và số vô hạn. Những lỗi này khiến chương trình báo lỗi thay vì đoán số thay thế. Một bản giá bị trùng ngày làm `shift(1)` không còn nghĩa “phiên trước”; một close bằng 0 làm tỷ số và log mất ý nghĩa. Dữ liệu hiện tại có 0 ô thiếu và 0 ngày trùng trong 6 cột gốc.

**Bước 2 — Kiểm tra quan hệ giữa các số.** Giá trong một phiên hợp lý cần `low ≤ min(open, close)`, `high ≥ max(open, close)` và `low ≤ high`. Audit tìm 3 phiên vi phạm ở 2007–2009. Code ghi lại, giữ snapshot để đối chiếu, không âm thầm đổi high thành close. Có 2 phiên volume=0 nhưng 0 là một số quan sát, không phải ô trống. Hai loại kiểm tra này khác nhau: đúng kiểu số chưa đủ để đúng logic thị trường.

**Bước 3 — Đọc đường giá.** Mở [01_fpt_close.png](../figures/01_fpt_close.png). Trục ngang là ngày, trục đứng là close nghìn VND/cổ phiếu. Giá thấp nhất 1,61525 và cao nhất 118,073 trên chuỗi close cho thấy thang giá thay đổi lớn. Hình giúp nhận ra xu thế dài hạn, đoạn biến động mạnh và mức giá giữa các giai đoạn. Nhìn đường giá đi lên không đủ để kết luận phiên ngày mai sẽ tăng.

**Bước 4 — Đọc khối lượng.** Sau khi lọc hai ngày HOSE đóng cửa, khối lượng từ 1.820 tới 23.514.300 cổ phiếu. Trục `symlog` nén vùng số lớn để thấy các mức thấp hơn. Thang này chỉ chỉnh cách hiển thị, còn `ln(1+volume)` được tính trên số gốc để tạo hai đặc trưng. [Biểu đồ khối lượng](../figures/02_fpt_volume.png)

**Bước 5 — Đọc phân phối lợi nhuận.** Mở [03_daily_return_distribution.png](../figures/03_daily_return_distribution.png). Mỗi cột đếm số phiên có simple return nằm trong một khoảng. Đường tại 0 ngăn tăng và giảm. Toàn snapshot có trung bình khoảng 0,0644%/phiên, độ lệch chuẩn mẫu khoảng 1,9193%; lợi nhuận nhỏ nhất −6,9896%, lớn nhất 6,9922%. Phân vị 1% khoảng −4,9473% và 99% khoảng 4,9716%: một phần nhỏ phiên có biên độ rất khác phần giữa. “Phân vị 1%” nghĩa khoảng 1% quan sát ở mức đó hoặc thấp hơn, không phải xác suất được bảo đảm cho tương lai.

**Bước 6 — Kiểm tra nguồn bổ trợ trước khi ghép.** CPI và GDP mỗi nguồn có 20 kỳ năm. So ngày khả dụng và hạn tuổi với lịch FPT. Đủ số năm trong tệp vẫn cần kiểm tra đủ biến trên từng phiên.

EDA toàn bộ snapshot nhằm mô tả chất lượng dữ liệu; kiểm định chuỗi thời gian phục vụ phân tích chính dùng lịch sử đến cuối Train như phần 3. Không nhìn toàn bộ đường Test rồi đổi chỉ báo/siêu tham số để làm đẹp kết quả. Tệp kiểm toán có thể mở trực tiếp tại [data_audit.json](../reports/data_audit.json); cách đọc công thức và đối chiếu từng hình có thêm trong [EDA và đặc trưng](EDA_VA_DAC_TRUNG.md).

### 2.8. Dữ liệu bất thường, dữ liệu thiếu và chuẩn hóa được xử lý khác nhau

**Bất thường không đồng nghĩa sai.** Một phiên giảm rất mạnh có thể là sự kiện thị trường thật. Pipeline hiện tại không tự xóa các phiên lợi nhuận lớn, không kéo mọi giá trị về một ngưỡng phần trăm và không ép phân phối thành hình chuông. Xóa các ngày khó dự báo sẽ làm bài toán dễ giả tạo. Ba bất nhất OHLC được ghi rõ để người đọc phân biệt với biến động giá thật; chúng nằm trước cửa sổ so sánh chung hiện tại.

**Thiếu lịch sử tính toán và thiếu quan sát nguồn được phát hiện riêng.** SMA50 cần đủ 50 giá. Độ lệch chuẩn bằng 0 có thể làm z-score không xác định. Trong nguồn thị trường, một phiên không có bản ghi cần được đối chiếu trước khi tính return.

Bảng giữ `session_index` của từng phiên sau khi kiểm tra lịch HOSE. Cửa sổ 60 phiên phải có đủ 42 biến và chỉ số đầu–cuối cách đúng 59 phiên.

Ba cấp dữ liệu dùng cùng 3.031 nhãn. Nhờ vậy, khi thêm cột trong thí nghiệm XGBoost, giai đoạn chấm giữ nguyên.

**Đổi cách biểu diễn khác với học tham số chuẩn hóa.** Tính return hay tỷ lệ SMA chỉ dùng cửa sổ đã quan sát đến phiên t, có thể làm trước chia tập. `StandardScaler` cần học trung bình và độ lệch chuẩn, vì vậy chỉ fit phần Train tương ứng. Cùng cột doanh thu, số “2 độ lệch chuẩn” phải được hiểu theo mốc chuẩn của Train, không theo mốc tính cả những năm chưa đến. Chi tiết phép tính `z=(x−trung bình Train)/độ lệch chuẩn Train` nằm ở phần 4.3.

**Ngữ cảnh thống kê có một xử lý riêng:** ARIMA/SARIMAX giữ các phiên lịch sử trung gian để chuỗi không bị nén đứt đoạn. Các ô ngoại sinh còn thiếu trong ngữ cảnh SARIMAX được điền median học từ Train, rồi chuẩn hóa theo Train; không lấy trung vị từ Test. “Median” là số ở giữa khi sắp các quan sát theo độ lớn. Cách điền này không khiến một báo cáo chưa công bố bỗng xuất hiện; đó chỉ là giá trị thay thế kỹ thuật để mô hình xử lý ngữ cảnh thiếu và phải được phân biệt với các ngày đủ đầu vào trong tập so sánh.

---


## Phần 3. Hiểu chuỗi thời gian mà không học thuộc thuật ngữ

### 3.1. Tính dừng: quy luật có giữ tương đối ổn định không?

Hình dung đo nhiệt độ ở một phòng giữ điều hòa 25°C. Có lúc 24,8, có lúc 25,3, nhưng mức trung tâm không đi mãi lên. Dãy này gợi hình ảnh một chuỗi ổn định quanh một mức. Ngược lại, đo chiều cao của một đứa trẻ qua nhiều năm có xu hướng tăng: trung bình giai đoạn đầu khác giai đoạn cuối.

“Dừng yếu” thường đòi trung bình và phương sai ổn định theo thời gian, còn mức liên hệ giữa hai điểm phụ thuộc khoảng cách giữa chúng. Đây là tính chất thống kê, không có nghĩa mọi giá trị bằng nhau. “Dừng chặt” là yêu cầu mạnh hơn đối với toàn bộ phân phối; KPSS trong dự án không chứng minh tính chất đó.

Giá cổ phiếu có thể từ vùng 10 sang vùng 100; việc học trực tiếp mức giá dễ bị ảnh hưởng bởi thay đổi thang. Tăng 1 đồng từ 10 lên 11 là 10%, còn từ 100 lên 101 chỉ là 1%. Log return diễn tả tỷ lệ nên phân biệt được hai trường hợp.

### 3.2. ADF và KPSS: đọc hai câu hỏi, không học mẹo “p nhỏ là tốt”

`p-value` cho biết: nếu giả thuyết gốc đúng và các điều kiện kiểm định phù hợp, kết quả cực đoan như đang thấy có hiếm không? p nhỏ làm ta nghi ngờ giả thuyết gốc. p không phải xác suất giả thuyết đúng và cũng không phải độ chính xác mô hình.

| Kiểm định | Tên đầy đủ | Giả thuyết gốc | Nếu p < 0,05 |
|---|---|---|---|
| ADF | Augmented Dickey–Fuller | Chuỗi có nghiệm đơn vị, một dạng không dừng | Bác bỏ giả thuyết nghiệm đơn vị |
| KPSS | Kwiatkowski–Phillips–Schmidt–Shin | Chuỗi dừng mức quanh hằng số trong cấu hình hiện tại | Bác bỏ giả thuyết dừng mức |

“Nghiệm đơn vị” có thể hiểu sơ bộ là một cú thay đổi không nhanh chóng bị kéo về mức trung tâm, như đi bộ ngẫu nhiên. Không cần giải phương trình đa thức để đọc kết quả đồ án.

| Chuỗi, lịch sử đến 29/11/2023 | ADF p | KPSS p | Điều được phép nói |
|---|---:|---:|---|
| Close | 0,9991 | < 0,01 | ADF chưa bác bỏ nghiệm đơn vị, KPSS bác bỏ dừng mức |
| Log return | khoảng 5,63 × 10⁻¹⁷ | 0,0338 | ADF bác bỏ nghiệm đơn vị, nhưng KPSS vẫn bác bỏ dừng mức |

Hai kết quả của log return không phải máy bị lỗi: các giả thuyết khác nhau và các kiểm định nhạy với đặc điểm khác nhau. Thay đổi chế độ hoặc cấu trúc còn lại có thể cần phân tích thêm. Không suy ra “log return đã dừng hoàn toàn”; cũng không suy ra KPSS đã chứng minh cụm biến động. Muốn nghiên cứu cụm biến động cần xem chuỗi bình phương return và kiểm định phù hợp riêng.

Có 4.214 mức giá và 4.213 log return trong lịch sử này, nhiều hơn 2.576 hàng Train học máy vì kiểm định dùng giá trước ngày kết thúc Train, còn cohort ML cần đủ các nguồn bổ trợ. Tài liệu chính thức: [ADF](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.adfuller.html), [KPSS](https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.kpss.html).

### 3.3. ACF và PACF nhìn như thế nào?

ACF là *Autocorrelation Function*, tự tương quan. Cột độ trễ 1 hỏi hôm nay có đi cùng hôm qua không; độ trễ 5 hỏi hôm nay có đi cùng năm phiên trước không. Tương quan gần +1 gợi liên hệ cùng chiều, gần −1 gợi liên hệ ngược chiều, gần 0 gợi liên hệ tuyến tính yếu.

PACF là *Partial Autocorrelation Function*, tự tương quan riêng phần. Khi nhìn độ trễ 2, nó tách liên hệ trực tiếp với hai phiên trước khỏi phần có thể giải thích qua phiên liền trước. Ví dụ A liên quan B, B liên quan C: ACF có thể thấy A liên quan C, còn PACF hỏi liên hệ ấy còn bao nhiêu sau khi tính đến B.

Trong `figures/12_acf_pacf.png`, mỗi hàng là một chuỗi, mỗi cột là ACF/PACF. Vùng tô là dải tham chiếu 95% cho từng độ trễ. Vài cột vượt dải chưa đủ khẳng định chắc chắn có tín hiệu dự báo hữu ích, đặc biệt khi xem nhiều cột. Không chọn mô hình chỉ bằng cách đếm các cột đẹp.

### 3.4. Vì sao log return giúp thiết kế gọn hơn?

Mô hình cây chia đầu vào thành nhóm và dự báo từ giá trị đã học trong các nhóm. Nếu học trực tiếp giá ở vùng thấp rồi phải đoán mức chưa từng thấy, khả năng ngoại suy thường bị hạn chế. Với log return, cây dự báo mức biến động tương đối; giá hôm nay được nhân trở lại ở bước cuối.

    Quy tắc dự báo tăng khoảng 1%:
    Hôm nay giá 10:  dự báo 10 × 1,01 = 10,1
    Hôm nay giá 100: dự báo 100 × 1,01 = 101

Đổi mục tiêu không khiến thông tin chưa biết tự xuất hiện. Thí nghiệm hiện tại không chạy đối chứng mới với mục tiêu giá trực tiếp, nên không đo riêng được “bao nhiêu cải thiện do đổi mục tiêu”.

STL là *Seasonal and Trend decomposition using Loess*: tách chuỗi thành xu thế, thành phần chu kỳ và phần dư. Bản này dùng chu kỳ quy ước 5 phiên trên log(close), đặt ở phụ lục `13_time_series_decomposition.png`; không đưa các thành phần vào đầu vào và không nói đã chứng minh mùa vụ tuần.

## Phần 4. Học, chọn và kiểm tra theo đúng dòng thời gian

### 4.1. Vì sao không trộn ngẫu nhiên các ngày?

Làm bài thi năm 2020 nhưng đã luyện từ dữ liệu năm 2024 có thể cho điểm đẹp mà không phản ánh điều làm được khi thật sự ở năm 2020. Chia theo thời gian giúp câu hỏi gần thực tế hơn: học quá khứ, dự báo phần đến sau.

Train là phần học; Test là phần chấm sau khi lựa chọn đã cố định. Không có Validation rời ở cấp ngoài, nhưng vẫn có các đoạn kiểm định bên trong Train để chọn cấu hình. “Không có Validation rời” không đồng nghĩa “không có kiểm định”.

**Train 2.576 mẫu (07/08/2013–29/11/2023)** và **Test 455 mẫu (30/11/2023–30/09/2025)**. Chia 85%/15% theo ngày mục tiêu. Cả hai nhánh dùng đầy đủ 455 mẫu để chấm sai số giá.

Trong Train dùng `TimeSeriesSplit(n_splits=5, gap=1)`. Năm fold lần lượt có 430, 859, 1.288, 1.717 và 2.146 hàng học, mỗi fold có 429 hàng kiểm định. Chừa một hàng giúp tách nhãn gần ranh giới theo thời gian.

**Chọn cấu hình bằng MAE giá trong Train.** Mỗi lượt CV ước lượng log return, quy đổi về giá rồi chấm sai số. Một cấu hình có MAE thấp hơn khi dự báo gần giá thật hơn tính theo số tiền trên một cổ phiếu. Trọng số và tham số chuẩn hóa được học riêng trên phần huấn luyện tương ứng.

Hệ thống ghi lựa chọn vào `experiment_plan.json`, huấn luyện trên toàn bộ Train rồi chấm Test. Cấu hình được chọn theo điểm CV được học lại trên toàn bộ giai đoạn có nhãn để dự báo sau phiên cuối. Tệp học lại và các tệp chấm Test lưu riêng.

### 4.2. Một fold là gì? Gap 1 giúp gì?

Một *fold* là một lượt học/chấm nhỏ trong Train. CV viết tắt *Cross-Validation*, kiểm định chéo. Với chuỗi thời gian, mỗi lượt học một đoạn quá khứ rồi chấm đoạn kế tiếp. TimeSeriesSplit tạo các chỉ số hàng theo quy tắc đó.

Ví dụ giả định:

    Lượt 1: học hàng 1–4; chừa hàng 5; chấm 6–7
    Lượt 2: học hàng 1–6; chừa hàng 7; chấm 8–9
    Lượt 3: học hàng 1–8; chừa hàng 9; chấm 10–11

Đây chỉ là hình dung, không phải số hàng thật. Gap 1 chừa một hàng giữa phần học và phần chấm của mỗi fold, tạo khoảng đệm cho nhãn một bước tới. GRU vẫn được phép nhìn các phiên ngữ cảnh quá khứ đã biết; gap không buộc nó phải quên lịch sử quan sát hợp lệ.

### 4.3. StandardScaler nằm trong Pipeline nghĩa là gì?

Volume hàng triệu, RSI khoảng 0–1, tỷ giá hàng chục nghìn: các cột có thang khác nhau. StandardScaler đổi mỗi giá trị bằng:

    z = (giá trị − trung bình Train) / độ lệch chuẩn Train

Ví dụ Train có 10, 12, 14:

    Trung bình = (10+12+14)/3 = 12
    Sai lệch = −2, 0, 2; bình phương = 4, 0, 4
    Độ lệch chuẩn = căn[(4+0+4)/3] ≈ 1,633
    Giá trị 14 thành (14−12)/1,633 ≈ 1,225

Test có 20 thì vẫn dùng trung bình 12 và độ lệch chuẩn 1,633: `(20−12)/1,633 ≈ 4,899`. Không tính lại trung bình gồm Test, vì quá khứ sẽ học được thông tin phân phối tương lai.

Pipeline là dây chuyền ghép các bước: với Ridge là **chuẩn hóa → hồi quy**. Khi gọi `fit` trên Train, scaler lẫn Ridge chỉ học Train đó. Khi gọi `predict` trên Test, scaler áp công thức đã học. XGBoost không cần scaler cho ngưỡng cây; GRU và ngoại sinh SARIMAX có scaler riêng nhưng vẫn chỉ fit phía Train.

`fit` là học tham số; `predict` là áp mô hình xuất dự báo; `transform` chỉ chuyển đổi bằng quy tắc có sẵn; `fit_transform` vừa học quy tắc vừa chuyển đổi, chỉ dùng ở phía Train tương ứng.

### 4.4. Tại sao có mô hình học toàn bộ dữ liệu sau khi chấm?

Mô hình trong `models/evaluation/` chỉ học Train để chấm Test. `models/best_regressor.joblib` là bản phương pháp được CV chọn, học lại mọi nhãn biết đến 30/09/2025 để dự báo phiên kế tiếp. Không lấy bản học lại quay về chấm Test và gọi là ngoài mẫu. `predict.py` dùng bản học lại; `explain.py` đọc bản đánh giá Train-only.

## Phần 5. Các phương pháp trong bảng hai nhánh

### 5.1. Last-Close Baseline: luôn trả lời “giữ nguyên”

Baseline là mốc đơn giản để biết mô hình phức tạp có thật sự tốt hơn một quy tắc dễ hay không.

    r̂ = 0
    Giá dự báo = C(t) × exp(0) = C(t)

Quy tắc này chỉ cần giá đóng cửa hôm nay. Nếu hôm nay là 100, Last-Close dự báo 100 cho phiên mai. Nếu giá thật là 100,3 thì sai số tuyệt đối là 0,3.

### 5.2. Ridge: cộng tín hiệu, kiểm soát độ lớn trọng số

Ridge là hồi quy tuyến tính có phạt bình phương trọng số, còn gọi phạt L2:

    r̂ = b + w1×x1 + w2×x2 + ...

Ví dụ giả định x1=1, x2=−0,5 sau chuẩn hóa; w1=0,002, w2=−0,001, b=0,0002:

    r̂ = 0,0002 + 0,002×1 + (−0,001)×(−0,5)
       = 0,0002 + 0,002 + 0,0005 = 0,0027

Máy tìm trọng số để sai số nhỏ, đồng thời chịu phạt khi trọng số lớn. Alpha điều khiển mức phạt, không phải độ chính xác. Nó hạn chế bám nhiễu khi nhiều chỉ báo tương quan. Repo thử alpha 10 và 100; CV chọn **100**. Đây không phải ARIMA bậc 100.

### 5.3. XGBoost: nhiều cây nhỏ lần lượt sửa sai

Cây quyết định giống chuỗi câu hỏi: return 5 phiên có vượt ngưỡng không? Giá dưới SMA không? Đi đến một ô cuối chứa dự báo số. Boosting ghép nhiều cây; cây sau sửa phần mà tổ hợp trước chưa tốt.

Ví dụ minh họa:

    Dự báo đầu = 0
    Cây sau đề xuất sửa +0,0100
    Learning rate 0,04 chỉ nhận 4% phần sửa
    Dự báo mới = 0 + 0,04×0,0100 = 0,0004

Repo dùng 120 cây, learning rate 0,04; thử độ sâu 2/3, CV chọn **2**. Độ sâu là số tầng câu hỏi, không phải số phiên nhớ. Cây đọc một hàng chứa chỉ báo tóm tắt quá khứ, không đọc tuần tự 60 hàng như GRU.

Bản 42 biến và bản phụ 38 biến dùng độ sâu cùng các siêu tham số của bản 32 biến. Mỗi bản học cây riêng từ dữ liệu Train của mình.

### 5.4. ARIMA: lịch sử lợi nhuận của chính cổ phiếu

ARIMA là *AutoRegressive Integrated Moving Average*. Bộ `(p,d,q)` gồm:

- p: số độ trễ chuỗi trong phần tự hồi quy.
- d: số lần lấy sai phân của chuỗi đang mô hình hóa.
- q: số độ trễ sai số dự báo trong phần trung bình trượt; khác đường chỉ báo SMA.

Dự án dùng chuỗi log return từ giá đóng cửa FPT. Nhóm thử bậc (0,0,0) và (1,0,0), đều có hằng số. Khi `p=1`, quy luật học được có thể dùng lợi nhuận của phiên gần nhất.

CV theo MAE giá chọn **ARIMA(1,0,0)**. Phần tự hồi quy dùng log return đã quan sát gần nhất. Ví dụ, nếu trung bình là 0,1%, hệ số trễ là 0,2 và log return mới nhất là 1,1%, thì dự báo minh họa bằng `0,1% + 0,2 × (1,1% − 0,1%) = 0,3%`. Giá dự báo được tính bằng `close × exp(log return dự báo)`. Bậc `(0,0,0)` dùng một hằng số học trong Train.

**Khi nào dùng SARIMA?** SARIMA thêm phần mùa vụ, ví dụ để học một quy luật lặp theo chu kỳ 5 phiên. Chu kỳ 5 phiên trong đồ thị STL của dự án là lựa chọn để khảo sát log giá. Muốn dùng mùa vụ trong dự báo, cần kiểm chứng thêm chu kỳ trong log return và lợi ích dự báo qua CV trên Train. Đối sánh hiện tại giữ thiết lập không mùa vụ trên cả hai nhánh để tập trung vào dữ liệu bổ trợ.

### 5.5. GRU: đọc một đoạn lịch sử, học nên giữ gì

GRU là *Gated Recurrent Unit*, mạng thần kinh có bộ nhớ và cổng điều khiển thông tin. Hình dung đọc nhật ký 60 phiên: sau mỗi phiên cập nhật một bản tóm tắt, chọn giữ bao nhiêu thông tin cũ và nhận bao nhiêu mới.

Ví dụ chỉ để hiểu cách trộn: bộ nhớ cũ 0,4, ứng viên mới 0,8; giữ 75% cũ, nhận 25% mới:

    Bộ nhớ mới = 0,75×0,4 + 0,25×0,8 = 0,3+0,2 = 0,5

Trong GRU thật, cổng là các số được học; còn có cổng reset tác động lên ứng viên. Ví dụ này không phải toàn bộ công thức mạng mà minh họa nhớ có chọn lọc.

Với cửa sổ 20 phiên được CV chọn, một mẫu của Nhánh 1 có kích thước 20 × 32 và một mẫu của Nhánh 2 có kích thước 20 × 42. Code kiểm tra `session_index` để mọi phiên trong cửa sổ thực sự liền nhau. Cửa sổ 60 phiên được thử bổ sung trên Nhánh 1.

Một lớp GRU 16 nút ẩn, 12 epoch. Epoch là một lượt qua mẫu học; batch 64 là nhóm tối đa 64 mẫu trước một lần cập nhật trọng số. Learning rate 0,001 là độ lớn bước cập nhật; Adam là thuật toán điều chỉnh bước. Seed 42 cố định khởi tạo để tái lập. Nhãn nhân 100 khi tối ưu, chia lại 100 khi xuất, không đổi thang báo cáo.

60 phiên chứa nhiều ngữ cảnh hơn nhưng có thể thêm nhiễu hoặc khó học; không mặc định tốt hơn. Ta kiểm tra 20/60 thay vì khẳng định trước.

### 5.6. SARIMAX: thêm điều kiện bên ngoài vào mô hình chuỗi

SARIMAX là *Seasonal AutoRegressive Integrated Moving Average with eXogenous regressors*. Exogenous ở đây là đầu vào ngoài chuỗi return FPT: VN-Index, tỷ giá, vàng, CPI, GDP, tài chính. Không hàm ý chúng đã được chứng minh ngoại sinh theo nghĩa nhân quả kinh tế lượng.

    r̂ = phần từ chuỗi FPT
         + trọng số × tỷ giá đã chuẩn hóa
         + trọng số × thị trường đã chuẩn hóa + ...

Bản SARIMAX dùng cho Nhánh 2 kế thừa bậc **(1,0,0)** do CV chọn cho ARIMA ở Nhánh 1. Hai mô hình chạy với mùa vụ tắt. SARIMAX kết hợp 10 biến bổ trợ với sai số còn lại có cấu trúc phụ thuộc một phiên. Chữ X trong tên chỉ nhóm biến bên ngoài chuỗi lợi nhuận FPT.

Nếu thiếu ngoại sinh trong ngữ cảnh thống kê, pipeline dùng trung vị và tham số chuẩn hóa học từ Train. Trong cửa sổ đánh giá hiện tại, cả 10 biến bổ trợ đều có đủ giá trị. Mô hình thêm một cột toàn số 1 để học hệ số chặn.

ARIMA và SARIMAX nằm cùng hàng trong bảng chính. Chúng học trên cùng chuỗi lợi nhuận FPT và SARIMAX nhận thêm 10 biến bổ trợ. Ridge, XGBoost, GRU và Huber dùng lần lượt 32 và 42 cột khi so hai nhánh.

### 5.7. Huber: giảm ảnh hưởng của lỗi lớn khi học

Hình dung một phiên biến động mạnh và một phiên thông thường. Nếu phạt mọi sai số theo bình phương, một vài phiên đặc biệt có thể chi phối cách mô hình học. Huber dùng phạt gần bình phương cho lỗi nhỏ rồi chuyển sang phạt tuyến tính ở ngoài ngưỡng. Cả hai bản Huber có cùng `alpha=50` và `epsilon=1.15`. Khi học, trọng số bằng giá hiện tại chia giá trung bình của phần học. Phiên có giá cao hơn nhận trọng số lớn hơn, vì cùng một sai lệch theo tỷ lệ có thể tương ứng mức lệch tiền lớn hơn.

Hai bản Huber biểu diễn giá mở, cao và thấp bằng log tỷ số với giá đóng cửa hiện tại, dùng log của giá đóng cửa và log của 1 cộng khối lượng. Huber giữ một phần tư log return mà mô hình ước lượng trước khi nhân trở lại giá hôm nay. Ví dụ, nếu ước lượng 0,04 thì đầu ra log return dùng để quy đổi là 0,01. Từ giá 100, dự báo là `100 × exp(0,01) ≈ 101,005`.

Huber Nhánh 2 giữ số lượng 42 biến. Hai biến VN-Index dùng lợi nhuận của phiên hiện tại và mức dao động trong 20 phiên tính đến hiện tại, vì thời điểm phát dự báo là sau khi cả hai chuỗi đã có giá đóng cửa. Những dữ liệu bổ trợ khác giữ quy tắc độ trễ cũ. [Thiết kế trong báo cáo](REPORT.md#41-cặp-huber-dùng-dữ-liệu-đã-biết-khi-thị-trường-đóng-cửa)

## Phần 6. Đọc bảng điểm bằng phép tính đơn giản

### 6.1. Các độ đo và cách so hai nhánh

Gọi sai số giá phiên `i` là `e_i = giá dự báo − giá thực tế`.

- **MAE** là trung bình `|e_i|`, dễ đọc thành số tiền lệch trên một cổ phiếu. **RMSE** bằng căn bậc hai của trung bình `e_i²`. Bình phương khiến các lỗi lớn ảnh hưởng mạnh hơn. Cả hai tính bằng nghìn đồng/cổ phiếu.
- **R²** bằng `1 − SSE/SST`, trong đó `SSE` là tổng bình phương sai số của mô hình và `SST` là tổng bình phương chênh lệch giữa giá thật với giá trung bình của chính tập được chấm. R² bằng 1 khi dự báo khớp hoàn toàn, bằng 0 khi tổng bình phương sai số bằng mốc trung bình và có thể âm.
- **Cải thiện MAE so với Last-Close** bằng `100 × (1 − MAE_mô_hình / MAE_Last-Close)`. Dương nghĩa là mô hình lệch ít tiền hơn mốc giá hôm qua. Âm nghĩa là lệch nhiều hơn.
- **Dung sai ±1%** là tỷ lệ phiên thỏa `|e_i| / giá thực tế ≤ 0,01`. Các độ đo giá dùng đủ 455 phiên Test.

CSV giữ thêm MAE và RMSE của log return, MAPE giá và dung sai ±0,5% và ±2%. MAPE dùng giá thật làm mẫu số. Nhìn cùng lúc MAE và RMSE để biết mô hình xử lý ngày điển hình và những ngày sai nhiều ra sao. R² giá có thể cao ngay với Last-Close vì giá hôm trước thường gần giá hôm sau. Vì vậy, đặt điểm số cạnh Last-Close để đọc phần cải thiện thực tế.


### 6.2. Nhẩm MAE, RMSE và dung sai trước khi đọc số thật

Giả sử hôm nay giá 62, ngày mai thật sự 63 và dự báo 63,2 (nghìn đồng):

    Sai số giá: 63,2 − 63 = +0,2 nghìn đồng = 200 đồng.
    Sai số tương đối: 0,2/63 × 100 = 0,31746%.
    0,31746% ≤ 0,5%, ≤ 1%, ≤ 2% → đạt cả ba ngưỡng.

Last-Close dự báo 62. Sai số tuyệt đối bằng 1 nghìn đồng, tương đương 1,59% giá thật. Trong ví dụ một phiên này, R² không có ý nghĩa vì chỉ có một giá thật. Tính R² trên nhiều phiên có biến thiên giá.

Với ba sai số tuyệt đối 1, 2, 3:

    MAE = (1+2+3)/3 = 2.
    Bình phương sai số: 1, 4, 9.
    Trung bình bình phương = (1+4+9)/3 = 14/3 = 4,6667.
    RMSE = căn(4,6667) ≈ 2,1602.

RMSE lớn hơn vì lỗi 3 bị phạt mạnh. Nếu bốn phiên có sai số tương đối 0,4%, 0,8%, 1,5%, 3%: dung sai ±0,5% đạt 1/4 = 25%; ±1% đạt 2/4 = 50%; ±2% đạt 3/4 = 75%. Dung sai càng rộng, tỷ lệ đạt không thể giảm.

Ví dụ tính R² với ba giá thật là 90, 100 và 110, tương ứng ba giá dự báo 91, 98 và 112. Giá thật trung bình là 100. Ta có `SSE = 1² + (−2)² + 2² = 9` và `SST = (90−100)² + (100−100)² + (110−100)² = 200`. R² bằng `1 − 9/200 = 0,955`. Nếu MAE của Last-Close trên cùng ba phiên là 2 thì mô hình có MAE `5/3 ≈ 1,667`, giảm khoảng 16,67% so với Last-Close.

### 6.3. Kết quả trên Test của hai nhánh

Mỗi hàng đọc từ Nhánh 1 sang Nhánh 2. MAE tính bằng nghìn đồng/cổ phiếu trên cùng 455 phiên Test.

| Cặp đối sánh | MAE Nhánh 1 | MAE Nhánh 2 | R² Nhánh 1 | R² Nhánh 2 |
|---|---:|---:|---:|---:|
| Last-Close dùng chung | 1,1097 | 1,1097 | 0,98883 | 0,98883 |
| Ridge | 1,1229 | 1,1517 | 0,98858 | 0,98821 |
| XGBoost | 1,1100 | 1,1167 | 0,98885 | 0,98868 |
| GRU 20 phiên | 1,1131 | 1,1158 | 0,98883 | 0,98871 |
| ARIMA / SARIMAX | 1,1105 | 1,2783 | 0,98880 | 0,98606 |
| Huber hiệu chỉnh | 1,1061 | 1,1166 | 0,98888 | 0,98876 |

Huber Nhánh 2 có MAE CV thấp nhất, **0,265568**, so với **0,266021** của Huber Nhánh 1, và tốt hơn ở 4/5 lượt. Trên Test, Huber Nhánh 1 có MAE thấp nhất, giảm 0,32% so với Last-Close. Huber Nhánh 2 có MAE cao hơn Huber Nhánh 1 khoảng 0,95%. Cả năm cặp mở rộng đều tăng MAE trên 455 phiên này. Mô hình dùng để trình diễn dự báo phiên sau snapshot được chọn theo CV, nên vẫn là Huber Nhánh 2. [Bảng hai nhánh](../reports/branch_comparison.csv) · [Dự báo từng phiên](../reports/test_predictions.csv)

### 6.4. Phụ lục XGBoost 38 biến

Với cùng thiết lập XGBoost, thêm 6 biến thị trường và vĩ mô làm MAE tăng từ **1,1100 lên 1,1164** nghìn đồng/cổ phiếu. Thêm tiếp tài chính quý đưa MAE lên **1,1167**. Mức chênh này mô tả kết quả của nhóm biến trên giai đoạn Test đã chọn. [Bảng XGBoost 32 → 38 → 42](../reports/ablation.csv)

### 6.5. Phụ lục GRU 20 và 60 phiên

| Cửa sổ | MAE giá CV | MAE giá Test | RMSE giá Test | Dung sai ±1% |
|---|---:|---:|---:|---:|
| GRU L=20 | 0,271102 ± 0,208579 | 1,1131 | 1,5624 | 56,26% |
| GRU L=60 | 0,271118 ± 0,209001 | 1,1114 | 1,5618 | 55,16% |

CV trên Nhánh 1 chọn L=20 vì 0,271102 < 0,271118. Cả hai nhánh dùng L=20 ở bảng chính. Trên Test ở Nhánh 1, L=60 đạt MAE thấp hơn khoảng 1,69 đồng/cổ phiếu. Hai chênh lệch nhỏ nên kết quả cần được kiểm tra trên giai đoạn khác để đánh giá độ ổn định. [So sánh hai cửa sổ](../reports/lookback.csv)

## Phần 7. Theo một dòng dữ liệu thật qua từng file

Phiên đầu vào **2025-09-29**, phiên mục tiêu **2025-09-30**. Ví dụ dùng bản Huber Nhánh 2 huấn luyện trên Train để chấm Test.

| Cột raw | Giá trị |
|---|---:|
| open | 86.79750 |
| high | 86.79750 |
| low | 84.75625 |
| close | 84.75625 |
| volume | 10,430,900 |

1. `fetch_data.py` kiểm tra schema/ngày/số/hash; `--verify` không sửa giá.
2. `eda.py` dùng hàng này trong thống kê và hình; không dạy mô hình.
3. `features.py` tạo `return_1d = -0.02051282`, `sma_5_ratio = -0.02251791`, `rsi_14 = 0.35085516` cùng các cột khác từ quá khứ đến phiên t. RSI lưu thang 0–1, nhân 100 để đọc thang quen thuộc.
4. `prepare.py` ghép nguồn có hiệu lực, giữ chỉ số phiên và cửa sổ hợp lệ. Hàng thuộc Test vì ngày mục tiêu sau 29/11/2023.
5. Nhãn sau khi có kết quả thật: `ln(82.54000/84.75625) = -0.026496466`. Không đưa nhãn vào đầu vào.
6. `train.py` dùng Huber Nhánh 2 dự báo log return `0.003710812`, suy ra giá `84.75625 × exp(0.003710812) ≈ 85.07135`. Sai số tuyệt đối là `85.07135 − 82.54 ≈ 2.53135` nghìn đồng/cổ phiếu.
7. `predict.py` dùng bản Huber Nhánh 2 học lại trên mọi hàng có nhãn để dự báo sau phiên 30/09/2025. Từ giá 82,54 và log return dự báo khoảng 0,000498836, giá đóng cửa ước lượng là **82,58118** nghìn đồng/cổ phiếu. [Dự báo Test theo phiên](../reports/test_predictions.csv) · [Dự báo sau snapshot](../reports/latest_prediction.json)

### 7.1. Bản đồ hàm chính

| Module / hàm | Đầu vào và xử lý | Đầu ra |
|---|---|---|
| fetch_data: normalize_ohlcv, audit_ohlcv, verify_snapshot | Giá nguồn → schema; kiểm tra thứ tự, số, hash | OHLCV và kiểm định |
| fetch_supplemental: release_aware_asof, run_from_cache | Đọc bộ dữ liệu nghiên cứu đã chuẩn hóa, lấy số có hiệu lực gần nhất và kiểm tra tuổi dữ liệu | Bảng bổ trợ và kiểm toán |
| features: load_price_data, _rsi, build_feature_table | Cutoff trước nhãn; tính chỉ báo từ quá khứ | Đặc trưng, nhãn và hàng cuối chưa có nhãn |
| prepare: merge_supplemental, build_experiment_table, feature_groups | Ghép cột khai báo, lọc cửa sổ, định nghĩa hai nhánh và bộ 38 biến phụ lục | Cohort và ngữ cảnh |
| train: _chronological_splits, cv_splits | Chia ngày mục tiêu và 5 fold có gap | Chỉ số hàng, ranh giới |
| train: make_estimator, fit_candidate, _search | Tạo thuật toán; fit fold và tính điểm | Dự báo log return, artefact, CV |
| train: select_main_ids, run_training | Chọn bằng CV trước Test, chấm từng cặp và học lại bản dự báo | CSV so sánh hai nhánh, mô hình, kế hoạch |
| sequence_models: _windows, fit_predict_sequence | Lấy L phiên liền nhau, scaler Train, học GRU | Trọng số/scaler và dự báo |
| sequence_models: fit_predict_statistical, _statistical_roll | Fit thống kê; dự báo trước cập nhật trạng thái | Dự báo từng bước, hội tụ |
| price_refinement: fit_refinement, predict_refinement | Chuẩn hóa trong Train, học Huber và điều chỉnh log return | Mô hình Huber và mức hiệu chỉnh |
| metrics: restore_price, evaluate_returns | Quy đổi log return về giá rồi tính sai số | MAE, RMSE, R² và chênh lệch so với Last-Close |
| plots: draw_experiments | Bảng điểm và dự báo → đồ thị | figures/ |
| time_series_analysis: stationarity, run_analysis | Giá/return → kiểm định, ACF/PACF, STL | CSV/JSON và hình |
| explain: explain, error_cases | Tráo cột XGBoost sau khi chấm, giải thích SHAP và xem 3 lỗi lớn | Importance hai nhánh, hình, ca lỗi |
| predict: predict_latest | Bản học lại và hàng mới nhất | latest_prediction.json |

### 7.2. Tests bảo vệ điều gì?

Kiểm thử bao phủ đơn vị giá, mốc cắt dữ liệu, thứ tự phiên, thời điểm công bố, chuẩn hóa trong Train và quy đổi log return về giá. Bộ kiểm tra thực nghiệm đối chiếu điểm với từng dự báo, kiểm tra cặp mô hình dùng cùng thiết lập và xác nhận các tệp mô hình tương ứng với bảng kết quả.

Chạy `python -m pytest -q` để kiểm tra các quy tắc trên. Mở notebook bằng kernel mới rồi chạy các ô từ đầu để kiểm tra tính tái lập. [Notebook tổng hợp](../notebooks/00_RUN_ALL.ipynb)

## Phần 8. Giải thích mô hình và ba ca lỗi thật

### 8.1. Permutation Importance: tráo thông tin để thử mức phụ thuộc

Giả sử MAE giá gốc là 1,110. Giữ mô hình, tráo giá trị cột SMA5 ratio giữa các phiên, giữ các cột và đáp án khác. Giá phiên hiện tại dùng để quy đổi sang giá dự báo cũng được giữ cố định. Nếu MAE thành 1,115:

    Mức tăng lỗi = 1,115 − 1,110 = 0,005 nghìn đồng/cổ phiếu.

Ở Nhánh 1, tráo `volatility_5d` làm MAE giá của XGBoost tăng trung bình khoảng 0,002648 qua 10 lần. Ở Nhánh 2, `return_1d` đứng đầu với mức tăng 0,002319. Mức tăng cho biết mô hình phụ thuộc vào cột đó trong phép thử. Đọc chênh lệch MAE ở bảng hai nhánh để đánh giá lợi ích dự báo của cả nhóm 10 biến. [Bảng Nhánh 1](../reports/permutation_importance.csv) · [Bảng Nhánh 2](../reports/permutation_importance_financial.csv)

Giá trị âm nghĩa tráo làm lỗi giảm. Có thể cột gây nhiễu, mô hình dùng chưa đúng hoặc ngẫu nhiên mẫu; không tự xóa cột sau xem Test. Hai cột tương quan có thể thay thế nhau, làm tráo một cột ít tác động. Tráo cũng có thể tạo tổ hợp phi thực tế theo thời gian. Đây là công cụ giải thích có giới hạn.

### 8.2. SHAP là phần bổ trợ

Dự báo nền 0,001, đóng góp +0,002 và −0,0015 → tổng 0,0015. SHAP chia chênh lệch dự báo so với nền theo một quy tắc phân bổ. Khác permutation: SHAP chia đầu ra, permutation đo lỗi tăng.

Hình SHAP dùng XGBoost Nhánh 1, lấy 100 hàng Train làm nền và giải thích 150 hàng Test. Mỗi chấm là một hàng. Trục ngang cho biết đóng góp vào log return dự báo, bên phải đẩy dự báo lên và bên trái kéo xuống. Màu hiển thị giá trị đặc trưng cao hoặc thấp. [Hình SHAP](../figures/appendix_shap.png)

### 8.3. Ba ca sai số lớn nhất của Huber Nhánh 2

| Ngày mục tiêu | Giá hôm trước | Giá thực tế | Giá dự báo | Sai số tuyệt đối | FPT thực tế | VN-Index cùng phiên |
|---|---:|---:|---:|---:|---:|---:|
| 2025-04-03 | 93,3561 | 86,8508 | 93,5169 | 6,6661 | −6,97% | −6,68% |
| 2025-04-16 | 88,7678 | 82,5641 | 88,8556 | 6,2915 | −6,99% | −1,42% |
| 2025-04-08 | 86,4691 | 80,4253 | 86,7029 | 6,2776 | −6,99% | −6,43% |

Cả ba phiên FPT giảm mạnh còn dự báo lệch ít so với giá phiên trước. Ngày 03/04/2025, Last-Close cũng lệch hơn 6,5 nghìn đồng/cổ phiếu. Huber Nhánh 2 dùng VN-Index tại phiên đầu vào t. Mức thay đổi của VN-Index ở phiên mục tiêu t+1 trong bảng dùng để mô tả bối cảnh sau khi đã biết kết quả. [Ba ca lỗi](../reports/error_cases.csv)

## Phần 9. Mười câu vấn đáp

**1. Đầu ra của dự án là gì?** Giá đóng cửa ở phiên giao dịch kế tiếp. Mô hình học log return để ước lượng tỷ lệ thay đổi, rồi lấy giá phiên hiện tại nhân exp của log return dự báo để quy đổi sang tiền.

**2. Vì sao có hai nhánh?** Nhánh 1 dùng giá và khối lượng FPT. Nhánh 2 thêm thị trường, vĩ mô và tài chính. Trên cùng ngày, các cặp Ridge, XGBoost và GRU cho thấy kết quả thay đổi ra sao khi đưa thêm 10 biến vào. Cặp ARIMA/SARIMAX hỏi điều tương tự với mô hình thống kê chuỗi lợi nhuận.

**3. Vì sao dùng Last-Close khi đã có R²?** R² chấm so với giá trung bình trên tập đánh giá. Last-Close dùng giá đóng cửa mới nhất, nên bản thân nó đã đạt R² 0,98883. So MAE với Last-Close cho biết phần giá trị mô hình mang lại ngoài thông tin về giá phiên trước.

**4. Vì sao không thêm LSTM/Transformer?** GRU đã đại diện học sâu tuần tự, phù hợp dữ liệu/tài nguyên. Nhóm kiểm tra có kiểm soát bộ nhớ 20/60; thêm mạng chỉ hữu ích khi có câu hỏi riêng và đủ thời gian phân tích.

**5. Khi thêm dữ liệu, kết quả đổi thế nào?** Trong cặp Huber, Nhánh 2 giảm MAE trên CV khoảng 0,17%, rồi tăng MAE trên Test khoảng 0,95% so với Nhánh 1. Bốn cặp còn lại cũng tăng MAE trên Test. GDP năm và báo cáo quý có thể cung cấp ít tín hiệu mới cho một phiên kế tiếp. Đó là giả thuyết để kiểm tra tiếp, vì kết quả hiện tại chỉ đo đầu ra của các cấu hình đã thử.

**6. Chống leakage thế nào?** Đặc trưng chỉ đến t; nguồn bổ trợ sau hiệu lực; scaler Train từng fold; chia thời gian có gap; cửa sổ giữ phiên gốc. Nguồn điều chỉnh và ngày công bố giả định vẫn là giới hạn phải nêu.

**7. ADF p nhỏ chứng minh mô hình tốt chưa?** Chưa. ADF bác bỏ nghiệm đơn vị nhưng KPSS vẫn bác bỏ dừng mức. Hiệu quả dự báo phải được đo riêng, không suy từ một kiểm định.

**8. Vì sao mô hình trình diễn là Huber Nhánh 2?** Nhóm chọn theo MAE giá trung bình thấp nhất trong Train CV, trước khi chạy Test ở phiên bản này. Đổi sang Huber Nhánh 1 sau khi xem Test sẽ biến tập Test thành dữ liệu chọn mô hình.

**9. Giảm 0,32% MAE so với Last-Close là bao nhiêu?** Huber Nhánh 1 giảm từ 1,10972 xuống 1,10615 nghìn đồng/cổ phiếu, tức khoảng 3,57 đồng/cổ phiếu trung bình. Đây là chênh lệch nhỏ trên cửa sổ Test đã xem ở các phiên bản trước. Cần một giai đoạn mới để đánh giá độ ổn định.

**10. SHAP/permutation có xác định nguyên nhân kinh tế?** Không. Chúng giải thích hành vi mô hình: một bên phân bổ đầu ra, một bên đo lỗi tăng khi tráo thông tin. Cần thiết kế khác để nói nhân quả.

## Phần 10. Từ điển nhanh và cách học

| Từ | Nghĩa đơn giản |
|---|---|
| Snapshot | Bản dữ liệu cố định để dùng lại |
| Feature / target | Số máy nhìn / đáp án cần học |
| Train / Test | Phần học / phần kiểm tra sau chọn |
| CV / fold | Nhiều lượt học quá khứ rồi chấm đoạn sau / một lượt |
| Gap | Hàng chừa giữa học và kiểm định |
| Hyperparameter | Cài đặt chọn trước fit, như độ sâu cây |
| Fit / predict | Học quy tắc / dùng quy tắc dự báo |
| Scaler / Pipeline | Bộ đổi thang số / chuỗi bước gắn với mô hình |
| Cohort | Tập ngày đủ điều kiện giữ chung |
| Lookback / sliding window | Số phiên nhìn lại / đoạn lịch sử trượt theo ngày |
| Epoch / batch / seed | Một lượt học / nhóm mẫu mỗi lần cập nhật / số cố định ngẫu nhiên |
| Regularization | Phạt độ phức tạp để bớt bám nhiễu |
| Exog / state update | Biến ngoài chuỗi FPT / cập nhật bộ nhớ sau quan sát |
| Artefact | Tệp mô hình, scaler hoặc kết quả lưu lại |
| Point-in-Time / vintage | Thông tin biết tại thời điểm dự báo / phiên bản số liệu đã công bố |
| Look-ahead / leakage | Vô tình cho máy nhìn tương lai |
| Ablation | Giữ cách học, thay nhóm dữ liệu để đo đóng góp |
| MAE / RMSE / MAPE | Sai số tuyệt đối trung bình / bình phương rồi căn / sai số phần trăm trung bình |
| R² | Mức giảm tổng bình phương sai số so với dự báo bằng giá trung bình trong tập đánh giá |
| Tolerance | Ngưỡng lệch giá được chấm đạt |
| ACF / PACF | Liên hệ với trễ / liên hệ sau kiểm soát trễ trung gian |
| Residual | Phần chưa được mô hình hoặc phân rã giải thích |
| Permutation / SHAP | Tráo cột đo mức phụ thuộc / chia đóng góp vào dự báo |

Học nhanh: đọc phần 0 → 4 → 5 → 6 trước, rồi phần dữ liệu/chỉ báo để hiểu từng cột. Mở notebook 00 để chạy toàn bộ, hoặc 01–09 để học từng bước; chạy từ trên xuống. Khi đổi dữ liệu phải chạy lại đặc trưng, CV, Test và giải thích. Không dùng số cũ cho phiên bản mới.

Giới hạn nghiên cứu và hướng kiểm chứng tiếp tập hợp ở cuối `docs/REPORT.md`. Không học thuộc một con số như quy luật của thị trường.
