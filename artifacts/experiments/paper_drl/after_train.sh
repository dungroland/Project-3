#!/bin/zsh
# Đợi huấn luyện (pid 68271) và benchmark SA/MILP (pid 68272) xong, rồi chạy DRL benchmark + report.
cd "/Users/nguyenhuudung/SLIDE HUST/Pr3/DEADLINEDUNG_FULL"
while kill -0 68271 2>/dev/null || kill -0 68272 2>/dev/null; do sleep 60; done
echo "$(date) bắt đầu DRL benchmark"
CK=artifacts/models/paper_drl/best_model.zip
.venv-mac/bin/python -u scripts/paper2.py bench --algorithms drl --seeds 5 --workers 4 --checkpoint $CK
# Chạy lại tác vụ SA/MILP lỗi (nếu có) rồi viết báo cáo.
.venv-mac/bin/python -u scripts/paper2.py bench --algorithms sa milp --seeds 5 --workers 4 --milp-seconds 600
.venv-mac/bin/python -u scripts/paper2.py report --checkpoint $CK --milp-seconds 600
echo "$(date) xong"
