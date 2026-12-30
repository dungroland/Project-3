# Đặc trưng observation

Vector float32 có kích thước 8 + 6D_max + 12KD_max. Với D_max = 200 và K = 10, vector có 25.208 phần tử và action space có 2.001 vị trí. Các khối padding bằng 0. Các giá trị được chặn trong [−1,1] và có schema phiên bản.

| Khối | Thứ tự và chuẩn hóa |
|---|---|
| Global | D/D_max, offered traffic/(b_max × D_max), cải thiện hiện tại/J₀, cải thiện tốt nhất/J₀, bước/tối đa, max mức dùng ngân sách kết nối/dung lượng/quang, tỷ lệ cung IP mang tải, chỉ báo khả thi |
| Demand | Có demand, băng thông/b_max, chỉ số nguồn và đích/(số router − 1), số hop/(số router − 1), số lightpath có thể bỏ sau khi trừ tải chia số hop |
| Candidate 1–6 | Có candidate, số hop/(số router − 1), trọng số động/(3 × tổng chiều dài cung sợi), số lightpath thêm/J₀, số lightpath đã giải phóng/J₀, thay đổi ròng/J₀ |
| Candidate 7–12 | Mức sử dụng IP cao nhất và trung bình trên tuyến ứng viên, mức dùng sợi cao nhất và phân mảnh trung bình trên sợi bị ảnh hưởng, trial khả thi, mức sử dụng ngân sách dự kiến lớn nhất |

Mẫu số J₀ được chặn dưới bằng 1. Tỷ lệ chiếm dụng phổ quang được tính theo fiber-slot và có trường riêng trong metrics. Bộ 12 feature ứng viên là quyết định tái dựng của dự án. Một lần trial bị từ chối giữ trạng thái cũ và cờ thử cấp phát bằng 0.
