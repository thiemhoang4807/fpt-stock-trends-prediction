# Kịch bản bảo vệ CS114 trong 15 phút

Mười slide chính dùng 14 phút 25 giây. Giữ 35 giây để chuyển người hoặc dừng lại ở một câu hỏi ngắn. Mở sẵn slide, bảng kết quả và biểu đồ giá. Dùng báo cáo và notebook khi giảng viên muốn kiểm tra cách tính hoặc một phiên cụ thể. [Slide PowerPoint](CS114_BAO_VE.pptx) · [Báo cáo thực nghiệm](REPORT.md) · [Notebook chạy toàn bộ](../notebooks/00_RUN_ALL.ipynb)

| Thời gian | Người nói | Slide | Trọng tâm |
|---|---|---:|---|
| 0:00–0:35 | Hoàng | 1 | Giới thiệu câu hỏi nghiên cứu |
| 0:35–1:55 | Hoàng | 2 | Dự báo một phiên sau và mốc Last-Close |
| 1:55–3:15 | Hoàng | 3 | 32 biến FPT và 10 biến bổ trợ |
| 3:15–4:30 | Hoàng | 4 | Thời điểm khả dụng của dữ liệu |
| 4:30–6:10 | Dũng | 5 | Chia theo thời gian và chọn mô hình qua CV |
| 6:10–7:50 | Dũng | 6 | Quy đổi log return về giá và giới thiệu bốn cặp |
| 7:50–9:00 | Dũng | 7 | MAE, RMSE, R² và cải thiện so với Last-Close |
| 9:00–11:00 | Duy | 8 | Đọc bảng so sánh từng cặp |
| 11:00–12:25 | Duy | 9 | Một phiên dự báo sai và cách đọc biểu đồ |
| 12:25–14:25 | Duy | 10 | Trả lời câu hỏi nghiên cứu và nêu giới hạn |
| 14:25–15:00 | Cả nhóm | 10 | Thời gian đệm và chuyển sang vấn đáp |

## Hoàng · Bài toán và dữ liệu

**1.** “Khi đã biết giá FPT đóng cửa hôm nay, nhóm em muốn kiểm tra liệu dữ liệu thị trường và tài chính doanh nghiệp có giúp dự báo giá đóng cửa phiên kế tiếp tốt hơn không. Nhóm đối chiếu hai bộ dữ liệu trên cùng các ngày dự báo.”

**2.** “Ta đã có một cách đơn giản là dùng luôn giá đóng cửa hôm nay làm dự báo. Ví dụ, hôm nay giá là 100 nghìn đồng, cách Last-Close báo 100 nghìn đồng cho phiên kế tiếp. Đó là mốc mà mô hình học máy phải vượt qua. Mỗi điểm trên biểu đồ về sau là một dự báo một bước, dùng thông tin đến cuối phiên trước.”

**3.** “Nhánh 1 dùng giá, khối lượng và các chỉ báo kỹ thuật của FPT. Nhánh 2 có thêm VN-Index, tỷ giá, vàng, CPI, GDP và các chỉ tiêu tài chính quý. Hai nhánh cùng chấm trên một danh sách ngày, nên có thể so sánh trực tiếp sai số của từng cặp.”

**4.** “Một báo cáo quý kết thúc tháng 3 có thể chỉ được biết vài tuần sau. Nếu đưa số đó vào các ngày tháng 3, mô hình đang nhìn trước tương lai. Với các nguồn chưa có ngày công bố đầy đủ, nhóm dùng quy tắc trễ mô phỏng, chẳng hạn cuối quý cộng 45 ngày. Các phép ghép chỉ dùng giá trị đã khả dụng ở phiên đang dự báo.”

*Chuyển lời.* “Sau khi căn thời điểm dữ liệu, Dũng sẽ trình bày cách chia mẫu và cách chấm.”

## Dũng · Huấn luyện và độ đo

**5.** “Nhóm dùng 2.576 mẫu đầu để huấn luyện và 455 mẫu sau theo thời gian để đánh giá. Trong Train có năm lượt kiểm định mở rộng. Mỗi lượt dùng các phiên trước để học và các phiên sau để chấm. Nhóm chọn bằng MAE giá trong các lượt này, sau đó huấn luyện lại trên phần Train đầy đủ để chấm Test.”

**6.** “Từ giá hiện tại 100 nghìn, nếu tỷ số giá dự báo là 1,01 thì giá dự báo là 101 nghìn. Mỗi mô hình ước lượng log của tỷ số rồi nhóm quy đổi về giá để chấm. Ridge, XGBoost và GRU nhận lần lượt 32 hoặc 42 biến, với cùng thiết lập cho hai cấu hình trong mỗi cặp. Cặp ARIMA/SARIMAX dùng chung bậc (1,0,0). SARIMAX đưa thêm 10 biến bổ trợ vào dự báo chuỗi log return.”

**7.** “MAE trả lời câu hỏi trung bình dự báo lệch bao nhiêu tiền trên một cổ phiếu. RMSE nhạy hơn với những phiên dự báo sai nhiều. R² cho biết mô hình giảm bao nhiêu tổng bình phương sai số so với dự báo bằng giá trung bình của tập đánh giá. Mốc giá hôm trước thường sát giá hôm sau nên R² của Last-Close cũng có thể cao. Chênh lệch MAE so với Last-Close cho biết lượng cải thiện thực tế.”

*Chuyển lời.* “Với cùng tập phiên và cùng cách chấm đó, mời Duy đọc kết quả.”

## Duy · Kết quả và kết luận

**8.** “Last-Close được chọn với MAE CV **0,266109**. ARIMA có điểm CV tốt nhất trong nhóm học tham số. Trên Test, Last-Close có MAE **1,109721**, còn XGBoost Nhánh 1 có MAE **1,109982** và dẫn đầu nhóm học tham số. Cột chênh lệch cho thấy Nhánh 2 tăng khoảng **29 đồng** với Ridge, **7 đồng** với XGBoost, **3 đồng** với GRU và **168 đồng/cổ phiếu** với ARIMA/SARIMAX.” Chỉ vào dòng tham chiếu dưới bảng để đối chiếu RMSE và R². Mở slide 11 khi cần giải thích cấu hình bổ sung và slide 12 khi cần giải thích các lượt CV. [Bảng hai nhánh](../reports/branch_comparison.csv)

**9.** “Hình cho thấy giá thực và dự báo XGBoost của hai nhánh ở 15 phiên Test cuối. Các đường thường nằm gần nhau vì dự báo một bước có giá phiên trước làm mốc. Ở ngày **03/04/2025**, giá thật là **86,8508** còn Last-Close dự báo **93,3561**. Sai lệch khoảng **6,5054 nghìn đồng/cổ phiếu**. Phiên này minh họa một sai lệch lớn dù MAE chung của Last-Close thấp.” Chỉ vào ô ca lỗi để đọc số ngày 03/04, ngoài cửa sổ 15 phiên cuối. [Dự báo từng phiên](../reports/test_predictions.csv) · [Ca sai số lớn](../reports/error_cases.csv)

**10.** “Trên 455 phiên này, Nhánh 2 tăng MAE và RMSE, giảm R² ở cả bốn cặp. Last-Close dẫn đầu theo MAE CV và MAE Test. XGBoost Nhánh 1 dẫn đầu theo RMSE và R² trên Test.” Nêu hai giới hạn là ngày công bố quý/năm còn giả định và Test đã xuất hiện ở các phiên bản trước. Kết lời bằng bước kiểm chứng trên một giai đoạn chưa từng dùng để chỉnh dự án.

## Câu hỏi dự phòng

**Vì sao R² gần 1 mà vẫn khó cải thiện?** R² giá dùng giá trung bình làm mốc. Một mô hình biết giá đóng cửa phiên trước thường có lợi thế rất lớn trước mức trung bình. Báo thêm MAE và mức cải thiện so với Last-Close để đo phần giá trị tăng thêm.

**Vì sao giữ Nhánh 2 khi MAE Test cao hơn?** Nhánh 2 trực tiếp kiểm tra câu hỏi nghiên cứu về giá trị dự báo của 10 biến bổ trợ. Bốn cặp cho thấy sai số tăng ở mức khác nhau, từ 2,74 đến 167,85 đồng/cổ phiếu trên giai đoạn này.

**Có rò rỉ dữ liệu không?** Đặc trưng chỉ lấy đến phiên hiện tại, phép chuẩn hóa và lựa chọn cấu hình nằm trong Train, các cửa sổ kiểm định tôn trọng thứ tự thời gian. Giả định ngày công bố và phiên bản lịch sử của dữ liệu nguồn vẫn là giới hạn của đối sánh.

**ARIMA và SARIMAX khác nhau ở đâu?** Cả hai dự báo chuỗi log return. SARIMAX thêm biến ngoại sinh đã khả dụng ở thời điểm dự báo. Trong cặp so sánh, phần mùa vụ được tắt.

**Dự báo của dự án kéo dài bao nhiêu phiên?** Mỗi lần dự báo đúng một phiên kế tiếp. Chuỗi kết quả trên Test ghép nhiều dự báo một bước, mỗi bước có giá phiên trước vừa quan sát được.
