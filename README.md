# Tái lập hai bài báo tái tối ưu IP-over-WDM

Mã nguồn tái lập thực nghiệm của hai bài báo trong [papers/](papers/):

1. *Physically-Aware Multi-Layer Reoptimization for IP-over-WDM*: Simulated Annealing có hàm phạt, chuyển cấu hình Strict MBB với ngân sách ρ. Thêm MILP (HiGHS) làm mốc tối ưu.
2. *Nondisruptive Multi-Layer Reoptimization for IP-over-WDM Networks Using DRL*: MaskablePPO, chuyển cấu hình tuần tự có grace period và bốn ngân sách. So sánh với SA và MILP.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `backend/app/simulation` | Topology, demand, lightpath, First-Fit, sửa mạng, kiểm tra ràng buộc và MBB |
| `backend/app/optimization` | SA, MILP (HiGHS), hàm mục tiêu và hàm phạt |
| `backend/app/reinforcement_learning` | Môi trường Gymnasium, sinh ứng viên, mặt nạ, chính sách shared scorer, reward, huấn luyện và suy luận |
| `backend/app/metrics`, `backend/app/services/datasets.py` | Chỉ số mạng; dựng topology tái lập |
| `backend/tests` | 22 unit test cho mô phỏng, SA, MILP và DRL |
| `scripts/paper1.py` | Thực nghiệm bài [1], Fig. 1–4 |
| `scripts/paper2.py`, `scripts/run_paper2.sh` | Thực nghiệm bài [2], Fig. 2–5 |
| `configs/`, `data/topologies/` | Cấu hình và topology `paper_sa`, `paper_drl` |
| `artifacts/` | Kết quả, biểu đồ và checkpoint đã chạy |

## Chạy

Cách cài và lệnh đầy đủ ở [REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

```bash
export PYTHONPATH=backend
python -m pytest -q backend/tests                                   # 22 test
python scripts/paper1.py --seeds 10 --workers 8 --milp-seconds 30   # bài [1], khoảng 1 giờ
nohup caffeinate -dims scripts/run_paper2.sh > artifacts/experiments/paper_drl/run.log 2>&1 &   # bài [2], khoảng 9 giờ
```

## Kết quả

Kết quả chi tiết và so sánh với hình gốc ở [EXPERIMENT_RESULTS.md](docs/EXPERIMENT_RESULTS.md).

- **Bài [1]:** 310 lượt chạy. SA cải thiện 16–24% ở ρ = 35, xu hướng theo ρ khớp Fig. 4.
- **Bài [2]:** 90 lượt chạy. DRL giảm 4–13% lightpath (SA 4–8%, MILP khoảng 24%), cả ở mức 120 demand chưa gặp khi huấn luyện.

Tài liệu khác: [đối chiếu hai bài báo](docs/PAPER_ANALYSIS.md) · [mô hình toán](docs/MATHEMATICAL_MODEL.md) · [thuật toán](docs/ALGORITHM_EXPLANATION.md) · [giới hạn](docs/PROJECT_LIMITATIONS.md)
