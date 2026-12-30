# Thuật toán

## Khởi tạo và repair

NetworkX sinh tuyến đơn ngắn. Bộ khởi tạo chọn tuyến IP theo seed, xáo trộn tuyến quang ứng viên rồi lấy chỉ số bước sóng còn trống nhỏ nhất trên tuyến. Nếu thất bại, toàn bộ lượt thử được bỏ và lần thử sau sinh lại tuyến. Repair tạo lightpath mới trên tài nguyên tạm, chuyển tải, rồi giữ lightpath dư theo số bước grace. Lightpath được sử dụng lại sẽ hủy lịch giải phóng.

## SA và MILP

SA thử đổi tuyến IP, thêm hoặc bỏ lightpath. Giá trị cost gồm số lightpath và năm nhóm phạt. Nhiệt độ giảm hình học. Cấu hình hiện tại có thể chưa khả thi, trong khi biến best chỉ cập nhật khi kiểm tra trạng thái cuối, ngân sách và Strict MBB đều đạt. Demo dashboard dùng nhiệt độ 1, hệ số phạt dung lượng 0,4. Profile bài báo và benchmark có cấu hình YAML riêng.

MILP dùng SciPy với HiGHS. Một bộ ma trận ràng buộc chung cũng có adapter Gurobi. Nếu thời hạn kết thúc, API trả trạng thái phân biệt trường hợp có incumbent và trường hợp chưa có nghiệm. Khi chọn cận cấu hình cuối, bộ giải tính nghiệm mục tiêu và ngân sách tại trạng thái cuối. Replay cần chuỗi chuyển tiếp đã kiểm chứng.

## MaskablePPO

Một bước chọn demand và tuyến IP ứng viên. Trọng số động của sợi là length × (1 + utilization + fragmentation). Candidate được xếp theo trial allocation và thay đổi lightpath ròng. Mask giữ Stop và các vị trí có demand, candidate tồn tại và tuyến khác hiện tại. Actor dùng shared scorer 26 → 256 → 256 → 1, cùng đầu Stop riêng. Critic xử lý toàn bộ vector theo kích thước 512 → 512 → 1.

Reward hợp lệ là 10 × (J_t − J_next)/max(J_0,1) − 0,01. Hành động bị từ chối nhận −0,25. Stop kết thúc episode và thử hoàn tất grace trong thời gian mô phỏng. Trạng thái trả về là tốt nhất đã kiểm tra, có chuỗi sự kiện dẫn đến chính trạng thái đó.
