# Giới hạn

- Topology hai bài báo là cấu hình tái dựng theo quy mô công bố. Danh sách cạnh và seed gốc không có trong PDF. Profile DRL sử dụng ngân sách và grace period do dự án chọn.
- Cấp phát đúng một bước sóng mỗi lightpath, cùng bước sóng xuyên tuyến. Phạm vi mô hình là dung lượng, kết nối logic, phổ và trình tự MBB. Độ trễ thiết bị, OSNR, BER và packet loss ngoài phạm vi mô phỏng.
- MILP chứng nhận tối ưu trong miền tuyến ứng viên. Kích thước MILP và chi phí sinh ứng viên tăng theo số demand, số slot và số tuyến.
- Hủy SA và DRL phối hợp ở biên bước. SciPy HiGHS kết thúc lượt giải hoặc chạm thời hạn trước khi worker lưu trạng thái hủy. Giải Gurobi cần giấy phép, chưa được chạy trong workspace này.
- Thực nghiệm bài báo [1] (Fig. 1–4) đã chạy trên topology paper_sa với 10 seed bằng scripts/paper1.py. Bài báo không công bố p_trans. Dự án chọn p_trans = 1000, vì với p_trans = 1 lịch nhiệt T₀ = 1000 khiến SA chỉ cải thiện khoảng 0%. Mốc demand và ρ được đọc từ trục các hình trong bài báo. Mật độ tải mạng (19) được tính trên số cung sợi có hướng, nên giá trị tuyệt đối có thể lệch so với hình gốc.
- Bài báo [2] được huấn luyện 30.208 bước thay vì 150.000, với mặt nạ vật lý và không phạt mỗi bước. Hai lượt theo đúng thiết kế đều sụp về hành động Stop. DRL đạt khoảng 50–70% mức giảm của bài báo. Suy luận chậm hơn bài báo (30–1.000 giây) vì sinh ứng viên bằng Python ở mỗi bước.
