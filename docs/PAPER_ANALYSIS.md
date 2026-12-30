# Đối chiếu hai bài báo

Nguồn [1] Quang Huy Duong và cộng sự, *Physically Aware Multi-Layer Reoptimization for IP-over-WDM Networks*, bản PDF trong Downloads có tên bắt đầu bằng ATC_2026. Nguồn [2] Anh Duc Vu và cộng sự, *Nondisruptive Multi-Layer Reoptimization for IP-over-WDM Networks Using Deep Reinforcement Learning*, bản PDF trong Downloads có tên bắt đầu bằng Cross_Layer_Optimization. Hai tệp được đọc tại chỗ và lưu trong thư mục papers.

| Nguồn | Công thức hoặc mục | Module |
|---|---|---|
| [1] III, IV (1)–(2), [2] §3 | Hai đồ thị có hướng, ánh xạ φ, chi phí p_trans × số lightpath | simulation/topology.py, optimization/objective.py |
| [1] IV (3)–(7) | Luồng đơn đường, tải IP, y là tổng z | simulation/constraints.py, optimization/milp.py |
| [1] IV (8)–(9), [2] (1) | Một bước sóng liên tục theo tuyến, không trùng trên cùng cung sợi | simulation/wavelength.py, optimization/milp.py |
| [1] IV (10)–(15) | Phép thêm/xóa, hợp tạm thời, ngân sách ρ | simulation/mbb.py, optimization/milp.py |
| [1] V (16)–(17), Thuật toán 1 | Hàm phạt, ba phép lân cận, quy tắc Metropolis | optimization/penalties.py, optimization/sa.py |
| [1] VI, [2] §5.1 | Chọn tuyến IP/quang theo seed, First-Fit | simulation/initializer.py |
| [2] §3 (2)–(4) và N_cap_max | Số cạnh vô hướng đổi active, chênh lệch lớn nhất theo cung, số định danh quang cũ mất, số cung đổi dung lượng | simulation/constraints.py, optimization/milp.py |
| [2] §4.2–4.4 (6)–(19) | 8 + 6D_max + 12KD_max, trọng số động, trial allocation | reinforcement_learning/observations.py, candidates.py |
| [2] §4.5–4.7 (20)–(21) | Stop, mask cấu trúc, repair, grace period, thưởng | reinforcement_learning/environment.py, simulation/repair.py |
| [2] §4.8 (22)–(23) | Shared scorer, critic toàn vector, PPO với mask lúc lấy mẫu và cập nhật | reinforcement_learning/policy.py, train.py |
| [1] VI (18)–(19), [2] §5 | Cải thiện, tải quang, thời gian | metrics/network.py, experiments/benchmark.py |

## Quyết định triển khai

- Hai tài liệu có đoạn dùng thuật ngữ EON. Mô hình dùng đúng một slot mỗi lightpath theo phần công thức. Hệ số tài nguyên có đơn vị tương đối.
- MILP dùng tuyến IP đơn ứng viên để loại chu trình. Chứng nhận tối ưu áp dụng trong tập tuyến IP và tuyến quang được đưa vào mô hình. Dạng ngân sách DRL dùng để tính cận cấu hình cuối. Khả năng chuyển tiếp chỉ được báo khi kiểm chứng được bằng mô phỏng.
- Số cạnh, cấu hình thí nghiệm công bố và dữ liệu đủ để tạo lại bài toán cùng quy mô. Danh sách cạnh, seed, hệ số phạt, giá trị chi tiết ngân sách DRL và grace period được chọn trong dự án.
- Công thức (9)–(10) của DRL dùng mức cải thiện tương đối. Công thức (13) chỉ chuẩn hóa theo ba ngân sách conn, cap, opt. Bộ 12 đặc trưng ứng viên được tái dựng từ đặc tả.
- Quy tắc Stop của dự án hoàn tất grace period bằng các bước thời gian mô phỏng nếu việc giải phóng hợp lệ. Reward chỉ ghi nhận lightpath thật sự mất khỏi cấu hình. Ngân sách được đo từ S0.
