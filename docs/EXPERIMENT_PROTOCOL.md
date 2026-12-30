# Giao thức thực nghiệm

Một tổ hợp mức tải và seed sinh đúng một S₀ có hash. Mỗi thuật toán dùng trạng thái đó, capacity và khái niệm ngân sách thống nhất trong chế độ của mình. Bảng Strict gồm Initial, SA và MILP. Bảng Sequential gồm Initial và DRL. MILP cấu hình cuối được đặt trong bảng cận riêng khi dùng profile DRL.

Bài [1] dùng 10 seed, bài [2] dùng 5 seed (17, 23, 41, 61, 89) ở mỗi mức demand. Ghi trạng thái tối ưu, nghiệm khả thi trong giới hạn thời gian, timeout chưa có nghiệm và vô nghiệm bằng nhãn riêng. Chênh lệch đến nghiệm tối ưu chỉ tính với hàng MILP đã được chứng nhận trong cùng bài toán.

Khoảng tin cậy t-Student 95% dùng cho trung bình và chênh lệch ghép cặp khi có ít nhất hai seed. Runtime tính bằng perf_counter, gồm tách thời gian khởi tạo, tối ưu, tải model, kiểm tra và toàn trình. Runtime suy luận gồm sinh ứng viên và repair.

Curriculum của profile DRL dùng các mức train 20, 40, 60, 80, 100. Đánh giá thêm mức 120. Seed train, validation và test nằm ở các dải riêng.
