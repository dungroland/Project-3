# Tái lập

## Môi trường

Đã chạy trên Apple M2 (8 nhân, 16 GB) với Python 3.13 và torch 2.7.1 trong `.venv-mac`. Phiên bản thư viện chính ghim trong `backend/requirements.txt`.

```bash
python3 -m venv .venv-mac
.venv-mac/bin/pip install -r backend/requirements.txt
export PYTHONPATH=backend
```

Mọi lệnh bên dưới chạy từ thư mục gốc dự án với `PYTHONPATH=backend`.

## Bài [1]: SA trên topology paper_sa

```bash
python scripts/paper1.py --seeds 10 --workers 8 --milp-seconds 30            # khoảng 1 giờ
python scripts/paper1.py --seeds 10 --workers 4 --milp-seconds 30 --resume   # chạy tiếp các lượt còn thiếu
```

Kết quả ghi vào `artifacts/experiments/paper_sa/`: runs.csv, summary.csv, paper1.json và figures/.

## Bài [2]: MaskablePPO trên topology paper_drl

```bash
nohup caffeinate -dims scripts/run_paper2.sh > artifacts/experiments/paper_drl/run.log 2>&1 &
```

Script chạy lần lượt các bước sau. Bị ngắt thì chạy lại đúng lệnh trên. Huấn luyện tiếp từ `latest_model.zip`, còn benchmark bỏ qua các lượt đã có.

1. Huấn luyện 30.000 bước, 16 môi trường song song, mất khoảng 6,6 giờ: `python -m app.reinforcement_learning.train full --steps 30000 --n-envs 16 --checkpoint-every 1024 --continue --output artifacts/models/paper_drl`.
2. Chạy SA và MILP (HiGHS, 600 giây) ở 6 mức demand × 5 seed: `python scripts/paper2.py bench --algorithms sa milp --seeds 5 --milp-seconds 600`.
3. Chạy DRL với `best_model.zip`, khoảng 1,3 giờ với 8 worker: `python scripts/paper2.py bench --algorithms drl --seeds 5 --workers 8 --checkpoint artifacts/models/paper_drl/best_model.zip`.
4. Xuất báo cáo: `python scripts/paper2.py report --checkpoint artifacts/models/paper_drl/best_model.zip --milp-seconds 600`.

Tùy chọn `--drl-samples N` lấy mẫu N lần và giữ nghiệm tốt nhất, thay cho chọn hành động có xác suất cao nhất. Kết quả ghi với tên thuật toán `drl_sN`.

## Lưu ý

- Mac ngủ khi gập máy, và đồng hồ của HiGHS vẫn chạy trong lúc ngủ. Lượt MILP hết giờ mà runtime < 95% giới hạn bị coi là hỏng (`valid_row`) và được chạy lại.
- MILP giới hạn bằng thời gian thực nên có thể dừng ở nghiệm khác trên phần cứng khác. So khớp bằng seed, hash S₀, gap và trạng thái solver.
- Thời gian DRL trong benchmark bị kéo dài vì 8 worker tranh 4 nhân hiệu năng cao. Thời gian đo riêng lẻ ở `artifacts/experiments/paper_drl/solo_timing/`.
