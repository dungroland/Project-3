#!/bin/zsh
# Chạy (hoặc chạy tiếp) toàn bộ thực nghiệm bài báo 2. Chạy lại an toàn: phần đã xong được bỏ qua.
#   nohup caffeinate -i scripts/run_paper2.sh > artifacts/experiments/paper_drl/run.log 2>&1 &
cd "$(dirname "$0")/.."
export PYTHONPATH=$PWD/backend
PY=.venv-mac/bin/python
M=artifacts/models/paper_drl
E=artifacts/experiments/paper_drl
mkdir -p $M $E
echo "$(date) bắt đầu"
if [ ! -f $M/metadata.json ]; then
  # Huấn luyện 30k bước (rút từ 150k của bài báo để xong trong 1 ngày), lưu để tiếp tục mỗi 1024 bước.
  $PY -u -m app.reinforcement_learning.train full --steps 30000 --n-envs 16 --checkpoint-every 1024 --continue --output $M >> $M/train.log 2>&1 &
  T=$!
fi
# SA + MILP không cần checkpoint, chạy song song; tác vụ đã có trong runs.jsonl được bỏ qua.
$PY -u scripts/paper2.py bench --algorithms sa milp --seeds 5 --workers 2 --milp-seconds 600 >> $E/bench_sa_milp.log 2>&1 &
B=$!
[ -n "$T" ] && wait $T
wait $B
[ -f $M/metadata.json ] || { echo "$(date) huấn luyện chưa xong, chạy lại script để tiếp tục"; exit 1; }
echo "$(date) huấn luyện xong, chạy DRL benchmark"
$PY -u scripts/paper2.py bench --algorithms drl --seeds 5 --workers 8 --checkpoint $M/best_model.zip >> $E/bench_drl.log 2>&1
$PY -u scripts/paper2.py report --checkpoint $M/best_model.zip --milp-seconds 600 > $E/report.log 2>&1
echo "$(date) xong, kết quả ở $E"
