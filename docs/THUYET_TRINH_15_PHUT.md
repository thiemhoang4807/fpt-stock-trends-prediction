# Kịch bản bảo vệ CS114 trong 15 phút

Mười slide chính dùng 14 phút 25 giây. Giữ 35 giây để chuyển người hoặc dừng lại ở một câu hỏi ngắn. Mở sẵn slide, bảng kết quả và biểu đồ giá. Dùng báo cáo và notebook khi giảng viên muốn kiểm tra cách tính hoặc một phiên cụ thể. [Slide PowerPoint](CS114_BAO_VE.pptx) · [Báo cáo thực nghiệm](REPORT.md) · [Notebook chạy toàn bộ](../notebooks/00_RUN_ALL.ipynb)

| Thời gian | Người nói | Slide | Trọng tâm |
|---|---|---:|---|
| 0:00–0:35 | Hoàng | 1 | Giới thiệu câu hỏi nghiên cứu |
| 0:35–1:55 | Hoàng | 2 | Dự báo một phiên sau khi thị trường đóng cửa |
| 1:55–3:15 | Hoàng | 3 | 32 biến FPT và 6 biến bổ trợ |
| 3:15–4:30 | Hoàng | 4 | Thời điểm khả dụng của dữ liệu |
| 4:30–6:10 | Dũng | 5 | Chia theo thời gian và chọn mô hình qua CV |
| 6:10–7:50 | Dũng | 6 | Quy đổi log return về giá và giới thiệu bốn cặp |
| 7:50–9:00 | Dũng | 7 | Cách đọc MAE, RMSE, R² và ΔMAE |
| 9:00–11:00 | Duy | 8 | Đọc bảng so sánh từng cặp |
| 11:00–12:25 | Duy | 9 | Một phiên dự báo sai và cách đọc biểu đồ |
| 12:25–14:25 | Duy | 10 | Trả lời câu hỏi nghiên cứu và nêu giới hạn |
| 14:25–15:00 | Cả nhóm | 10 | Thời gian đệm và chuyển sang vấn đáp |

## Hoàng · Bài toán và dữ liệu

**1.** “Khi đã biết giá FPT đóng cửa hôm nay, nhóm em muốn kiểm tra liệu dữ liệu thị trường và vĩ mô có giúp dự báo giá đóng cửa phiên kế tiếp tốt hơn không. Nhóm đối chiếu hai bộ dữ liệu trên cùng các ngày dự báo.”

**2.** “Nhóm phát dự báo sau khi FPT đóng cửa mỗi phiên. Đầu ra là giá đóng cửa của phiên giao dịch kế tiếp. Trên biểu đồ, mỗi điểm là một lần dự báo một bước, dùng thông tin đã có ở thời điểm phát dự báo.” Chỉ vào ví dụ trên slide để minh họa giá đầu vào và giá dự báo.

**3.** “Nhánh 1 dùng 32 biến giá, khối lượng và chỉ báo kỹ thuật của FPT. Nhánh 2 có 38 biến, gồm thêm hai chỉ báo VN-Index, tỷ giá, vàng, CPI và GDP. Hai nhánh cùng chấm trên một danh sách ngày, nên có thể so sánh trực tiếp sai số của từng cặp.”

**4.** “Dữ liệu ngày được dùng sau một ngày lịch. Với CPI và GDP, nhóm lưu lại dữ liệu theo từng bản WDI có tại thời điểm đó. Ví dụ, GDP 2024 trong bản lưu tháng 07/2025 được dùng từ 01/08/2025. Nhóm giữ báo cáo quý để đối chiếu vì còn thiếu bằng chứng đầy đủ về phiên bản công bố.”

*Chuyển lời.* “Sau khi căn thời điểm dữ liệu, Dũng sẽ trình bày cách chia mẫu và cách chấm.”

## Dũng · Huấn luyện và độ đo

**5.** “Nhóm dùng 2.576 mẫu đầu để huấn luyện và 455 mẫu sau theo thời gian để đánh giá. Trong Train có năm lượt kiểm định mở rộng. Mỗi lượt dùng các phiên trước để học và các phiên sau để chấm. Nhóm chọn bằng MAE giá trong các lượt này, sau đó huấn luyện lại trên phần Train đầy đủ để chấm Test.”

**6.** “Từ giá hiện tại 100 nghìn, nếu tỷ số giá dự báo là 1,01 thì giá dự báo là 101 nghìn. Mỗi mô hình ước lượng log của tỷ số rồi nhóm quy đổi về giá để chấm. Ridge, XGBoost và GRU nhận 32 hoặc 38 biến, với cùng thiết lập cho hai cấu hình trong mỗi cặp. Cặp ARIMA/SARIMAX dùng chung bậc (1,0,0). SARIMAX đưa thêm sáu biến bổ trợ vào dự báo chuỗi log return.”

**7.** “MAE cho biết trung bình dự báo lệch bao nhiêu tiền trên một cổ phiếu. RMSE nhạy hơn với những phiên dự báo sai nhiều. R² so sai số bình phương với mốc dùng giá trung bình của tập Test. Nhóm đọc ΔMAE để nhìn chênh lệch giữa hai nhánh bằng đồng trên một cổ phiếu.”

*Chuyển lời.* “Với cùng tập phiên và cùng cách chấm đó, mời Duy đọc kết quả.”

## Duy · Kết quả và kết luận

**8.** “ARIMA được chọn để dự báo phiên kế tiếp vì có MAE CV thấp nhất, **0,266401** nghìn đồng/cổ phiếu. Trên Test, XGBoost Nhánh 1 có MAE thấp nhất, **1,109982**. Cột chênh lệch cho thấy Nhánh 2 tăng khoảng **29 đồng** với Ridge, **6 đồng** với XGBoost, **25 đồng** với GRU và **51 đồng/cổ phiếu** với ARIMA/SARIMAX.” Mở slide 11 khi cần giải thích cấu hình bổ sung và slide 12 khi cần giải thích các lượt CV. [Bảng hai nhánh](../reports/branch_comparison.csv)

**9.** “Hình cho thấy giá thực và dự báo XGBoost của hai nhánh ở 15 phiên Test cuối. Các đường thường nằm gần nhau vì dự báo một bước có giá phiên trước làm mốc. Ở ngày **03/04/2025**, giá thật là **86,8508** còn XGBoost Nhánh 1 dự báo **93,3919**. Sai lệch khoảng **6,5411 nghìn đồng/cổ phiếu**. Gặp phiên giảm mạnh, mô hình vẫn có thể dự báo lệch nhiều dù MAE chung khoảng 1,11 nghìn đồng.” Chỉ vào ô ca lỗi để đọc số ngày 03/04, ngoài cửa sổ 15 phiên cuối. [Dự báo từng phiên](../reports/test_predictions.csv)

**10.** “Trên 455 phiên này, Nhánh 2 tăng MAE và RMSE ở cả bốn cặp. XGBoost Nhánh 1 có R² giá khoảng 0,99, nhưng R² trên phần biến động log return chỉ khoảng 0,0029. Các phiên Test đã xuất hiện ở các phiên bản trước, nên nhóm trình bày đây là kết quả hồi cứu. Bước tiếp theo là chốt cách làm rồi kiểm tra trên một giai đoạn mới.”

## Câu hỏi dự phòng

**Vì sao R² gần 1?** Giá hai phiên liền nhau thường gần nhau, trong khi mức giá trên cả tập Test dao động rộng quanh trung bình. Vì dự báo lấy giá phiên trước để quy đổi về giá, sai số có thể nhỏ so với mức dao động đó. MAE và ΔMAE cho biết sai số và chênh lệch hai nhánh tính bằng tiền.

**Vì sao giữ Nhánh 2 khi MAE Test cao hơn?** Nhánh 2 trực tiếp kiểm tra câu hỏi nghiên cứu về sáu biến bổ trợ. Sai số tăng từ 5,83 đến 51,45 đồng/cổ phiếu trên giai đoạn này. Riêng khoảng mô tả khi lấy mẫu lại theo khối của XGBoost còn chứa 0, nên chênh lệch nhỏ cần được kiểm tra thêm.

**Nhóm kiểm soát rò rỉ dữ liệu thế nào?** Đặc trưng chỉ lấy đến phiên hiện tại, chuẩn hóa và lựa chọn cấu hình nằm trong Train. CPI và GDP lấy theo bản WDI lưu lịch sử. Nguồn ngày áp dụng độ trễ một ngày lịch và còn giới hạn về bằng chứng giờ công bố và các lần sửa của nhà cung cấp.

**ARIMA và SARIMAX khác nhau ở đâu?** Cả hai dự báo chuỗi log return. SARIMAX thêm biến ngoại sinh đã khả dụng ở thời điểm dự báo. Trong cặp so sánh, phần mùa vụ được tắt.

**Dự báo của dự án kéo dài bao nhiêu phiên?** Mỗi lần dự báo đúng một phiên kế tiếp. Chuỗi kết quả trên Test ghép nhiều dự báo một bước, mỗi bước có giá phiên trước vừa quan sát được.
