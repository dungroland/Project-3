# Kết quả thực nghiệm đã chạy

Kết quả tái lập hai bài báo. Lệnh chạy lại ở [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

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

## Tái lập bài báo [2] trên topology paper_drl

Chạy lại toàn bộ: `scripts/run_paper2.sh`. Script huấn luyện MaskablePPO, chạy SA/MILP và DRL trên seed chưa gặp, rồi vẽ Fig. 2–5. Script chạy tiếp được nếu bị ngắt. Huấn luyện: `PYTHONPATH=backend python -m app.reinforcement_learning.train full --steps 30000 --n-envs 16 --checkpoint-every 1024 --continue --output artifacts/models/paper_drl`. Đánh giá: `python scripts/paper2.py bench --algorithms drl --seeds 5 --workers 8 --checkpoint artifacts/models/paper_drl/best_model.zip` rồi `python scripts/paper2.py report --checkpoint artifacts/models/paper_drl/best_model.zip --milp-seconds 600`.

**Thiết lập.** Topology tái dựng có 40 nút quang, 80 sợi, 20 router và 50 link IP. Ngân sách: connectivity 12, capacity 4, optical 35%, changed links 25. Grace period là 2 bước. Mỗi mức demand chạy 5 seed (17, 23, 41, 61, 89), không trùng seed huấn luyện và validation. Mức 120 demand không xuất hiện khi huấn luyện. SA dùng cấu hình bài [1] với p_trans = 1000 và 10 tuyến ứng viên. MILP chạy bằng HiGHS, giới hạn 600 giây.

**Khác bài báo.** Mọi khác biệt đều có lý do đo được:

| Mục | Bài báo | Tái lập | Lý do |
|---|---|---|---|
| Số bước huấn luyện | 150.000 | 30.208 (≈ 20%) | 6,6 giờ trên Apple M2. Reward đã bão hòa ở khoảng +0,9 từ bước 25.000 |
| Mặt nạ hành động | Theo cấu trúc | Theo cấu trúc, và che cả ứng viên không gán được bước sóng (`physical_mask`) | Lượt 1: 86% hành động bị từ chối (−0,25), entropy về 0, chính sách luôn chọn Stop |
| Phạt mỗi bước | Không nêu | 0 (`step_cost`) | Lượt 2: phạt 0,01 × 96 bước lớn hơn lợi ích nhỏ và đến muộn của việc đổi tuyến dưới grace period. Xác suất Stop lên 57% ở bước 7.000 |
| Môi trường song song | Không nêu | 16 | Tăng tốc. Sinh ứng viên đã được tối ưu nhưng giữ đúng kết quả (cùng hash quỹ đạo) |
| Mức validation | 20–100 | 20, 40, 60 | Validation 6 mức mất khoảng 3 giờ mỗi lần. Đánh giá đủ 6 mức do `paper2.py` làm |

Hai checkpoint của hai lượt bị sụp được giữ ở `artifacts/models/paper_drl_collapsed_structural_mask` và `artifacts/models/paper_drl_collapsed_step_cost`. `best_model.zip` là checkpoint có điểm validation cao nhất, ở cuối giai đoạn 1 của curriculum. Mô hình cuối có điểm validation thấp hơn ở 20 và 60 demand.

**Kết quả** (trung bình 5 seed, số lightpath, mức giảm so với S₀):

| Demand | S₀ | SA | DRL | MILP | Giảm SA | Giảm DRL | Giảm MILP |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 82,8 | 76,6 | 71,8 | 60,0 | 7,7% | 13,2% ± 5,0 | 27,5% |
| 40 | 152,0 | 143,8 | 138,4 | 115,4 | 5,4% | 9,0% ± 3,5 | 24,1% |
| 60 | 221,4 | 209,2 | 206,4 | 167,4 | 5,5% | 6,8% ± 2,7 | 24,4% |
| 80 | 287,2 | 274,0 | 269,8 | 215,2 | 4,6% | 6,1% ± 1,3 | 25,1% |
| 100 | 347,2 | 329,0 | 330,2 | 261,0 | 5,3% | 4,9% ± 2,5 | 24,8% |
| 120 (chưa gặp) | 402,4 | 385,8 | 385,4 | 308,2 | 4,1% | 4,2% ± 1,1 | 23,4% |

Cả 90 lượt đều khả thi. DRL giảm lightpath ở cả 30/30 lượt, kể cả 120 demand chưa gặp. DRL nằm giữa S₀ và MILP, đúng thứ tự trong Fig. 2 của bài báo. So với SA, DRL tốt hơn rõ ở 20–80 demand và ngang SA ở 100–120 demand. MILP vẫn tốt nhất, giảm khoảng 24%.

Mức giảm của DRL thấp dần khi demand tăng. Số lightpath bị xóa gần như không đổi, 20–25 mỗi lượt, và 10/30 lượt dùng hết ngân sách 25 link thay đổi. Như vậy ở tải cao, ngân sách cấu hình lại là giới hạn chính, giống ảnh hưởng của ρ ở bài [1]. MILP chịu cùng ngân sách nhưng chọn đúng tổ hợp thay đổi có lợi nhất.

**Thời gian.** Trong benchmark, 8 lượt chạy song song trên 4 nhân hiệu năng cao, nên thời gian DRL bị kéo dài: 100 giây ở 20 demand, 2.878 giây ở 120 demand. Đo riêng lẻ, mỗi lần 1 lượt (seed 17, `solo_timing/`), DRL mất 29,5 giây ở 20 demand, 173 giây ở 60 demand và 1.004 giây ở 120 demand. Kết quả trùng với lượt trong benchmark. MILP mất 28 giây ở 20 demand và chạm giới hạn 600 giây từ 40 demand trở lên. Như vậy DRL chỉ nhanh hơn MILP ở 60 demand trở xuống. Thời gian DRL tăng nhanh theo số demand, vì mỗi bước sinh lại khoảng D × K tuyến ứng viên bằng Python. Đây là khác biệt lớn nhất so với Fig. 3 của bài báo, nơi DRL nhanh hơn MILP một đến hai bậc. Bản cài đặt ở đây chưa tối ưu tốc độ suy luận. MILP chạm giới hạn 600 giây ở mọi mức từ 40 demand trở lên, nên chưa chứng minh tối ưu.

**Huấn luyện (Fig. 4–5).** Reward trung bình tăng từ −0,93 lên +0,87 theo dạng chữ S, tăng mạnh trong khoảng 9.000–20.000 bước, cùng dạng với Fig. 4 gốc. Thang reward khác bài báo vì bỏ phạt mỗi bước. Sau khi bật mặt nạ vật lý, tỉ lệ hành động bị từ chối là 0%. Total loss chỉ dao động trong khoảng −0,05 đến 0,06, chủ yếu do số hạng entropy. Fig. 5 gốc có một đỉnh loss rồi mới giảm. Ở đây không có đỉnh đó, vì reward nhỏ nên value loss cũng nhỏ.

**So với hình gốc.** Số liệu bài báo đọc từ Fig. 2–5 trang 11 nên chỉ là xấp xỉ.

| Demand | S₀ gốc / tái lập | DRL giảm, gốc / tái lập | MILP giảm, gốc / tái lập | SA giảm, gốc / tái lập |
|---:|---:|---:|---:|---:|
| 20 | ~78 / 82,8 | ~20% / 13,2% | ~36% / 27,5% | ~10% / 7,7% |
| 40 | ~177 / 152,0 | ~16% / 9,0% | ~28% / 24,1% | ~1% / 5,4% |
| 60 | ~225 / 221,4 | ~12% / 6,8% | ~22% / 24,4% | ~0% / 5,5% |
| 80 | ~296 / 287,2 | ~10% / 6,1% | ~17% / 25,1% | ~0% / 4,6% |
| 100 | ~377 / 347,2 | ~6% / 4,9% | ~13% / 24,8% | ~0% / 5,3% |
| 120 | ~423 / 402,4 | ~6% / 4,2% | ~11% / 23,4% | ~1% / 4,1% |

Khớp: S₀ gần trùng hình gốc. Thứ tự S₀ > DRL > MILP đúng ở mọi mức. DRL cải thiện cả ở mức chưa gặp, và mức giảm thấp dần khi tải tăng. Reward có dạng tăng nhanh rồi đi ngang như Fig. 4.

Lệch: DRL đạt khoảng 50–70% mức giảm của DRL gốc. Tính theo phần MILP giảm được, bài báo đạt khoảng 55%, tái lập chỉ đạt 20–48%. MILP tái lập giữ khoảng 24% ở mọi mức, trong khi MILP gốc giảm dần từ 36% xuống 11%, có thể do topology và tập ứng viên khác nhau. SA tái lập tốt hơn SA gốc nhờ hiệu chỉnh p_trans của bài [1]. Fig. 3 không tái lập được: DRL gốc mất 3,5–27 giây, nhanh hơn MILP một đến hai bậc, còn bản cài đặt này mất 30–1.000 giây. Fig. 5 gốc có đỉnh loss khoảng 10⁴ quanh bước 20.000, loss tái lập không có đỉnh.

Reward bão hòa từ khoảng bước 25.000, và mô hình cuối không tốt hơn checkpoint ở cuối giai đoạn 1. Huấn luyện thêm vì thế khó thu hẹp khoảng cách với bài báo.

[Dữ liệu CSV](../artifacts/experiments/paper_drl/runs.csv) · [Tóm tắt](../artifacts/experiments/paper_drl/summary.csv) · [JSON](../artifacts/experiments/paper_drl/paper2.json) · [Biểu đồ](../artifacts/experiments/paper_drl/figures) · [Log huấn luyện](../artifacts/models/paper_drl/training_metrics.csv) · [Validation/test](../artifacts/models/paper_drl/evaluation_metrics.csv)
