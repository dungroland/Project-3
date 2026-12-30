# Mô hình toán học

Cho hai đồ thị có hướng G_IP và G_Opt, cùng ánh xạ router φ. Demand d có băng thông b_d và chọn đúng một tuyến IP đơn. Với mỗi cung IP, tải L_uv là tổng b_d của các demand trên cung. Dung lượng C_uv bằng số lightpath nhân C_eff. Số lượng cần là ceil(L_uv/C_eff). Ví dụ 150 Gbps cần 2 lightpath dung lượng 80 Gbps hoặc 3 lightpath dung lượng 64 Gbps.

Với mỗi bộ (u,v,p,λ), z là biến nhị phân cấp slot cho tuyến quang p. y_uv,p = ∑λ z_uv^(p,λ) được suy ra khi đọc lời giải. Tổng z trên một cung sợi tại một λ tối đa bằng 1. Tính liên tục đạt bằng cách gán λ cho toàn bộ một tuyến. Ràng buộc này đồng thời giới hạn số lightpath qua cung sợi theo số λ khả dụng.

Hàm mục tiêu J = ∑ y, chi phí tương đối p_trans × J. MILP dùng biến chọn tuyến ứng viên t_d,r. Khi đúng một t được chọn, x_uv^d là tổng t của các tuyến r chứa (u,v). Điều này bảo toàn luồng và triệt tiêu chu trình trong miền tuyến ứng viên.

Strict MBB dùng z_tmp = z_0 + q_plus và z_final = z_tmp − q_minus. Giới hạn ∑(q_plus + q_minus) ≤ ρ được rút gọn bằng hệ số +1 cho biến z mới và −1 cho z cũ giữ lại. Cấu hình tạm chứa tài nguyên cũ ngay cả khi biến z_final tương ứng bằng 0.

Bốn ngân sách của DRL bao gồm số cạnh IP vô hướng active/idle, max chênh lệch số lightpath trên một cung, số lightpath S₀ biến mất theo định danh đầy đủ và số cung thay đổi dung lượng. Cạnh được xem active nếu ít nhất một hướng có lightpath đã cấp. Optical fraction được làm tròn xuống. Bộ kiểm tra đo các ngân sách theo S₀.
