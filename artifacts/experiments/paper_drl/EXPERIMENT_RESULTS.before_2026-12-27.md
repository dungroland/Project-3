# Kết quả thực nghiệm đã chạy

Demo seed 2026, 18 demand có 44 lightpath ở S₀. SA thu về 34, cải thiện 22,73%. HiGHS thu về 23, cải thiện 47,73%, và chứng nhận tối ưu trong tập ứng viên với giới hạn demo 10 giây. Hai phương pháp kiểm tra Strict MBB.

| Chế độ | Thuật toán | 6 demand | 12 demand | 18 demand |
|---|---|---:|---:|---:|
| Strict | Initial | 15,5 | 24,8 | 33,0 |
| Strict | SA | 11,1 | 18,7 | 27,1 |
| Strict | MILP | 8,2 | 13,6 | 18,2 |
| Sequential | Initial | 15,5 | 24,8 | 33,0 |
| Sequential | MaskablePPO (512 bước) | 14,9 | 23,9 | 31,8 |

Mỗi ô là trung bình trên 10 seed. Trong 30 lượt HiGHS giới hạn 2 giây, 17 lượt chứng nhận tối ưu trong tập ứng viên và 13 lượt hết giờ có nghiệm khả thi. Mỗi nhóm có dòng summary, CI 95%, kết quả ghép cặp, và các hàng gốc trong JSON. Bảng Sequential đo trên một checkpoint demo ngắn. Các số liệu thuộc topology demo. [Dữ liệu CSV](../artifacts/experiments/demo/runs.csv) · [JSON](../artifacts/experiments/demo/benchmark.json) · [Biểu đồ](../artifacts/experiments/demo/figures)

## Tái lập thực nghiệm bài báo [1] trên topology paper_sa

Chạy lại: `python scripts/paper1.py --seeds 10 --workers 8 --milp-seconds 30` (khoảng 60 phút trên 8 nhân). Topology tái dựng 10 nút quang, 14 cáp, 6 router, 8 link IP, 70 slot, 80 Gbps. Băng thông 10–100 Gbps. SA dùng T₀ = 1000, T_min = 1, γ = 0,95, 80 vòng mỗi mức nhiệt, ρ = 35. Mỗi điểm là trung bình 10 seed. MILP (HiGHS, 30 giây) được thêm làm mốc tối ưu trong tập tuyến ứng viên. Bài báo không có mốc này.

**Hiệu chỉnh p_trans.** Bài báo không công bố p_trans. Với p_trans = 1, T₀ = 1000 lớn hơn chi phí một lightpath ba bậc, nên SA đi ngẫu nhiên gần hết lịch nhiệt và cải thiện khoảng 0%. Dự án dùng p_trans = 1000. Nhân chi phí và hàm phạt với p_trans tương đương chia T₀ và T_min cho p_trans, nên code SA giữ nguyên.

### Fig. 1–3: theo mức demand, ρ = 35

| Demand | S₀ (lightpath) | SA | Cải thiện SA | SA với p_trans = 1 | MILP | Cải thiện MILP |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 15,6 | 11,8 | 24,0% ± 10,7 | 22,8% | 7,7 | 50,1% |
| 20 | 46,0 | 37,5 | 18,6% ± 8,8 | 0,6% | 24,3 | 47,0% |
| 40 | 85,1 | 71,2 | 16,4% ± 5,3 | 0,1% | 50,6 | 40,6% |
| 70 | 147,9 | 118,6 | 20,0% ± 4,4 | 0,0% | 112,9 | 23,8% |
| 100 | 209,1 | 175,7 | 16,0% ± 1,5 | 0,0% | 174,1 | 16,8% |

Giá trị ± là độ lệch chuẩn giữa các seed. Trong 50 lượt MILP, 46 lượt chứng nhận tối ưu và 4 lượt hết 30 giây với nghiệm khả thi.

| Demand | Thêm (Fig. 2) | Xóa (Fig. 2) | Tải S₀ (Fig. 3) | Tải sau SA (Fig. 3) | Thời gian SA |
|---:|---:|---:|---:|---:|---:|
| 5 | 2,0 | 5,8 | 2,8% | 2,2% | 11 s |
| 20 | 9,3 | 17,8 | 8,3% | 6,7% | 26 s |
| 40 | 10,1 | 24,0 | 15,6% | 13,3% | 125 s |
| 70 | 2,8 | 32,1 | 27,4% | 22,1% | 233 s |
| 100 | 0,8 | 34,2 | 38,2% | 32,3% | 320 s |

Số lightpath bị xóa luôn lớn hơn số được thêm, và tải sau SA luôn thấp hơn S₀. Hai xu hướng này khớp với Fig. 2 và Fig. 3 của bài báo. Ở 70–100 demand, tổng thêm và xóa tiến sát ρ = 35, nên ngân sách cấu hình lại là giới hạn chính. Thời gian đo khi chạy 8 tiến trình song song.

### Fig. 4: ảnh hưởng của ρ

| Demand | ρ = 5 | ρ = 15 | ρ = 25 | ρ = 35 |
|---:|---:|---:|---:|---:|
| 20 | 10,5% ± 1,5 | 16,3% ± 8,3 | 20,8% ± 10,5 | 18,6% ± 8,8 |
| 40 | 5,9% ± 0,5 | 17,0% ± 2,2 | 19,7% ± 4,2 | 16,4% ± 5,3 |
| 60 | 3,9% ± 0,3 | 11,8% ± 0,9 | 17,8% ± 3,1 | 21,9% ± 4,4 |
| 100 | 2,4% ± 0,2 | 7,2% ± 0,5 | 12,0% ± 0,8 | 16,0% ± 1,5 |

Mức cải thiện tăng theo ρ ở mọi mức demand, khớp với Fig. 4 của bài báo. Ở ρ = 35, hình gốc cho khoảng 36%, 30%, 22% và 14% với 20, 40, 60 và 100 demand (đọc từ hình). Tái lập khớp ở 60 và 100 demand, nhưng chỉ bằng khoảng một nửa ở 20 và 40 demand. Ở 60 và 100 demand, số lightpath bị xóa gần bằng ρ (34,2 khi ρ = 35), nên ngân sách cấu hình lại là giới hạn chính. Ở 20 và 40 demand, ρ = 35 cho kết quả thấp hơn ρ = 25. Chênh lệch này nằm trong độ lệch chuẩn giữa các seed: SA dừng ở nghiệm cục bộ trước khi dùng hết ngân sách, trong khi MILP đạt 47% ở 20 demand. Lượt chạy chính mất 59 lượt do một tiến trình con bị hệ điều hành dừng. Các lượt này được chạy lại bằng `--resume` với 4 tiến trình.

[Dữ liệu CSV](../artifacts/experiments/paper_sa/runs.csv) · [Tóm tắt](../artifacts/experiments/paper_sa/summary.csv) · [JSON](../artifacts/experiments/paper_sa/paper1.json) · [Biểu đồ](../artifacts/experiments/paper_sa/figures)

## Tái lập rút gọn bài báo [2] trên topology paper_drl

Huấn luyện: `python -m app.reinforcement_learning.train full --steps 8192 --n-envs 8 --output ../artifacts/models/paper_drl_quick` (chạy trong `backend/`). Lượt chạy được dừng tay ở 5.632 bước vì giới hạn thời gian. Đánh giá dùng `best_model.zip` ở mốc 4.096 bước, khoảng 3% của 150.000 bước trong bài báo. `metadata.json` được dựng lại từ một lượt chạy cùng cấu hình, vì file này chỉ được ghi khi huấn luyện kết thúc bình thường. Tốc độ đo trên Apple M2 là khoảng 0,28 giây mỗi bước với 4 môi trường song song, nên 150.000 bước cần khoảng 10–12 giờ.

Đánh giá: `python scripts/paper2.py --checkpoint artifacts/models/paper_drl_quick/best_model.zip --seeds 3 --workers 6 --milp-seconds 60`. Dùng các seed 7001–7003, không trùng seed huấn luyện. MILP chạy bằng HiGHS ở dạng ràng buộc trạng thái cuối, tối đa 60 giây mỗi lượt, và cả 18 lượt đều hết giờ với nghiệm khả thi.

| Demand | S₀ | DRL | MILP | Cải thiện MILP | Thời gian DRL | Thời gian MILP |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | 91,0 | 91,0 | 65,7 | 27,8% | 0,9 s | 39,8 s |
| 40 | 164,7 | 164,7 | 122,0 | 25,8% | 2,6 s | 60,6 s |
| 60 | 227,7 | 227,7 | 172,7 | 24,2% | 5,0 s | 60,8 s |
| 80 | 295,7 | 295,7 | 223,0 | 24,6% | 8,0 s | 60,6 s |
| 100 | 357,3 | 357,3 | 274,7 | 23,2% | 11,2 s | 65,2 s |
| 120 (chưa gặp) | 425,7 | 425,7 | 339,0 | 20,4% | 15,0 s | 60,4 s |

DRL chưa cải thiện S₀ ở mức nào, nhưng luôn trả về cấu hình khả thi. Reward trung bình giữ quanh −17 suốt 5.632 bước, và khoảng 86% hành động bị mặt nạ chặn. Fig. 4 của bài báo cũng bắt đầu ở −17 đến −20 và chỉ tăng mạnh ở khoảng 15.000–30.000 bước, nên mô hình hiện ở giai đoạn trước khi học. S₀ trên topology tái dựng gần trùng Fig. 2 gốc. [Dữ liệu CSV](../artifacts/experiments/paper_drl/runs.csv) · [Biểu đồ](../artifacts/experiments/paper_drl/figures) · [Log huấn luyện](../artifacts/models/paper_drl_quick/training_metrics.csv)

## Checkpoint PPO

Checkpoint smoke đã chạy 64 bước. Checkpoint demo đã chạy 512 bước. Reward và loss được ghi theo rollout. Kết quả ablation ngắn gồm mask, trọng số route động, shared scorer, curriculum, K, grace và tải ngoài huấn luyện. [Log demo](../artifacts/models/demo/training_metrics.csv) · [Bảng độ nhạy](../artifacts/experiments/sensitivity.json)
