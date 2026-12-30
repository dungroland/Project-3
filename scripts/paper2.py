"""Tái lập phần thực nghiệm (mục 5) của bài báo [2] (DRL MaskablePPO) trên topology paper_drl.

Fig. 2: số lightpath của Initial, SA, DRL, MILP ở {20, 40, 60, 80, 100, 120} demand (120 = Unseen).
Fig. 3: thời gian suy luận DRL so với MILP.
Fig. 4–5: reward và total loss khi huấn luyện, đọc từ training_metrics.csv của checkpoint.

Mọi phương pháp dùng cùng S0 và cùng ngân sách DRL (configs/paper_drl.yaml). MILP giải dạng
cấu hình cuối với ngân sách (mode final_state), DRL chạy tuần tự (sequential), SA giữ nguyên code.
Mỗi tác vụ xong được ghi ngay vào runs.jsonl; chạy lại sẽ bỏ qua tác vụ đã có (tiếp tục được).

Chạy:
  python scripts/paper2.py bench --algorithms sa milp --workers 4
  python scripts/paper2.py bench --algorithms drl --checkpoint artifacts/models/paper_drl/best_model.zip
  python scripts/paper2.py report --checkpoint artifacts/models/paper_drl/best_model.zip
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import pandas as pd
import yaml

from app.metrics.network import metrics
from app.optimization.milp import MILPConfig, solve as milp
from app.optimization.sa import SAConfig, solve as sa
from app.services.datasets import reconstructed, save_json
from app.simulation.constraints import Budget, validate_all
from app.simulation.initializer import initialize
from app.simulation.traffic import generate_demands

SEEDS = [17, 23, 41, 61, 89, 113, 151, 191, 239, 293]
LEVELS = [20, 40, 60, 80, 100, 120]
SEEN = {20, 40, 60, 80, 100}
RAW = yaml.safe_load((ROOT / "configs/paper_drl.yaml").read_text(encoding="utf-8"))
OUTPUT = ROOT / "artifacts/experiments/paper_drl"
SA_RAW = yaml.safe_load((ROOT / "configs/paper_sa.yaml").read_text(encoding="utf-8"))["sa"]
P_TRANS = 1000


def valid_row(row, milp_seconds):
    """Loại các hàng lỗi, hàng SA cũ (p_trans = 1) và hàng MILP bị cắt ngắn.

    Khi máy ngủ, đồng hồ của HiGHS vẫn chạy nên solver dừng "hết giờ" sau vài giây.
    Hàng MILP hết giờ mà runtime < 95% giới hạn được coi là hỏng và sẽ chạy lại.
    """
    if row.get("status") == "error":
        return False
    if row["algorithm"] == "sa" and row.get("sa_p_trans") != P_TRANS:
        return False
    if row["algorithm"] == "milp" and str(row.get("status", "")).startswith("timeout"):
        return (row.get("runtime") or 0) >= 0.95 * row.get("milp_seconds", milp_seconds)
    return True


def build_initial(level, seed):
    topology = reconstructed("paper_drl")
    low, high = RAW["bandwidth"]
    return initialize(topology, generate_demands(topology, level, seed, low, high), seed,
                      ip_k=RAW["training"]["pool"])


def job(task):
    algorithm, level, seed, milp_seconds, checkpoint = task[:5]
    drl_samples = task[5] if len(task) > 5 else 0
    started = perf_counter()
    initial = build_initial(level, seed)
    budget = Budget(**RAW["budget"])
    strict = False
    if algorithm == "milp":
        result = milp(initial, budget, MILPConfig(time_limit=milp_seconds, ip_k=RAW["training"]["pool"],
                                                  optical_k=4, strict=False))
    elif algorithm == "sa":
        # SA của bài [1]: cùng hệ số phạt (paper_sa.yaml) và hiệu chỉnh p_trans như scripts/paper1.py
        # (chia T0, T_min cho p_trans). Dùng chung tập IP ứng viên (pool) với MILP và DRL.
        config = replace(SAConfig(**SA_RAW), ip_k=RAW["training"]["pool"])
        config = replace(config, initial_temperature=config.initial_temperature / P_TRANS,
                         minimum_temperature=config.minimum_temperature / P_TRANS)
        result = sa(initial, budget, config)
        strict = True
    elif algorithm == "drl":
        import torch
        torch.set_num_threads(1)
        from app.reinforcement_learning.inference import solve as drl
        result = drl(initial, checkpoint, budget=budget, deterministic=not drl_samples, samples=max(1, drl_samples))
        algorithm = "drl" if not drl_samples else f"drl_s{drl_samples}"
    else:
        raise ValueError(algorithm)
    row = {"algorithm": algorithm, "demand_level": level, "seed": seed, "unseen": level not in SEEN,
           "status": result.status, "runtime": result.runtime, "wall_seconds": perf_counter() - started,
           "initial_lightpaths": len(initial.lightpaths), "initial_hash": initial.digest,
           "mip_gap": (result.solver or {}).get("mip_gap"), "solver_bound": (result.solver or {}).get("best_bound"),
           "model_loading_seconds": (result.solver or {}).get("model_loading_seconds")}
    if algorithm == "sa":
        row["sa_p_trans"] = P_TRANS
    if algorithm == "milp":
        row["milp_seconds"] = milp_seconds
    if result.state is not None and validate_all(result.state, initial, budget, strict=strict).is_feasible:
        m = metrics(result.state, initial)
        row.update({k: m.get(k) for k in ["lightpath_count", "improvement_percent", "network_load_percent",
                                          "added", "removed", "budget_usage"]})
        row["feasible"] = True
    else:
        row["feasible"] = False
    return row


def load_rows(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def bench(args):
    args.output.mkdir(parents=True, exist_ok=True)
    store = args.output / "runs.jsonl"
    done = {(r["algorithm"], r["demand_level"], r["seed"]) for r in load_rows(store)
            if valid_row(r, args.milp_seconds)}
    checkpoint = str(args.checkpoint) if args.checkpoint else None
    if "drl" in args.algorithms and not checkpoint:
        raise SystemExit("Cần --checkpoint để chạy DRL.")
    name = lambda algo: f"drl_s{args.drl_samples}" if algo == "drl" and args.drl_samples else algo
    tasks = [(algo, level, seed, args.milp_seconds, checkpoint, args.drl_samples)
             for level in args.levels for seed in SEEDS[:args.seeds] for algo in args.algorithms
             if (name(algo), level, seed) not in done]
    # Mức tải nặng chạy trước để tận dụng worker tốt hơn.
    tasks.sort(key=lambda t: -t[1])
    print(f"{len(tasks)} tác vụ cần chạy ({len(done)} đã có).", flush=True)
    started = perf_counter()
    with ProcessPoolExecutor(args.workers) as pool, store.open("a", encoding="utf-8") as handle:
        futures = {pool.submit(job, task): task for task in tasks}
        for i, future in enumerate(as_completed(futures), 1):
            task = futures[future]
            try:
                row = future.result()
            except Exception as exc:  # ghi lỗi, không dừng cả lượt chạy
                row = {"algorithm": name(task[0]), "demand_level": task[1], "seed": task[2], "status": "error",
                       "error": repr(exc), "feasible": False}
            handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            handle.flush()
            print(f"[{i}/{len(tasks)} {perf_counter()-started:6.0f}s] {row['algorithm']:4s} D={row['demand_level']:3d} "
                  f"seed={row['seed']:3d} -> {row.get('initial_lightpaths')}→{row.get('lightpath_count')} "
                  f"{row['status']} {row.get('runtime', 0) or 0:.1f}s", flush=True)


def report(args):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [r for r in load_rows(args.output / "runs.jsonl") if valid_row(r, args.milp_seconds)]
    # Giữ bản ghi mới nhất cho mỗi tác vụ.
    frame = pd.DataFrame(rows).drop_duplicates(["algorithm", "demand_level", "seed"], keep="last")
    frame = frame.sort_values(["algorithm", "demand_level", "seed"])
    frame.to_csv(args.output / "runs.csv", index=False, encoding="utf-8-sig")
    ok = frame[frame.feasible.astype(bool)]
    cols = ["initial_lightpaths", "lightpath_count", "improvement_percent", "runtime"]
    summary = ok.groupby(["algorithm", "demand_level"])[cols].agg(["mean", "std", "count"]).round(3)
    summary.to_csv(args.output / "summary.csv", encoding="utf-8-sig")
    figures = args.output / "figures"
    figures.mkdir(parents=True, exist_ok=True)

    # Fig. 2 – chi phí (số lightpath) Initial / SA / DRL / MILP
    initial = ok.groupby("demand_level").initial_lightpaths.mean()
    table = {"Initial": initial}
    drl_variants = sorted(a for a in ok.algorithm.unique() if a.startswith("drl_s"))
    for algo, label in (("sa", "SA"), ("drl", "DRL"), *[(a, f"DRL (lấy mẫu {a[5:]})") for a in drl_variants],
                        ("milp", "MILP")):
        part = ok[ok.algorithm == algo]
        if not part.empty:
            table[label] = part.groupby("demand_level").lightpath_count.mean()
    cost = pd.DataFrame(table).reindex(LEVELS)
    ax = cost.plot(kind="bar", figsize=(7.5, 4), width=.8, rot=0)
    ax.axvline(len(SEEN) - .5, color="black", linestyle="--", linewidth=1)
    ax.text(len(SEEN) - .45, ax.get_ylim()[1] * .95, "Unseen", fontsize=9)
    ax.text(len(SEEN) - .55, ax.get_ylim()[1] * .95, "Seen", fontsize=9, ha="right")
    ax.set(title="Fig. 2 – Cost comparison", xlabel="Number of demands", ylabel="Number of lightpaths")
    ax.grid(axis="y", alpha=.4); ax.figure.tight_layout(); ax.figure.savefig(figures / "fig2_cost.png", dpi=160)

    # Fig. 3 – thời gian suy luận DRL so với MILP (và SA để tham chiếu)
    fig, ax = plt.subplots(figsize=(6, 4))
    for algo, label, marker in (("drl", "DRL", "o"), *[(a, f"DRL (lấy mẫu {a[5:]})", "D") for a in drl_variants],
                                ("milp", "MILP", "s"), ("sa", "SA", "^")):
        part = ok[ok.algorithm == algo]
        if not part.empty:
            ax.plot(part.groupby("demand_level").runtime.mean(), marker=marker, linewidth=2, label=label)
    ax.set_yscale("log")
    ax.set(title="Fig. 3 – Runtime", xlabel="Number of demands", ylabel="Runtime (s, log)", xticks=LEVELS)
    ax.grid(alpha=.4, which="both"); ax.legend(); fig.tight_layout(); fig.savefig(figures / "fig3_runtime.png", dpi=160)

    # Fig. 4–5 – reward và total loss khi huấn luyện
    training = None
    if args.checkpoint:
        log = Path(args.checkpoint).parent / "training_metrics.csv"
        if log.exists():
            training = pd.read_csv(log)
            for column, name, title in (("mean_reward", "fig4_reward.png", "Fig. 4 – Episode reward"),
                                        ("loss", "fig5_loss.png", "Fig. 5 – Total loss")):
                if column in training and training[column].notna().any():
                    fig, ax = plt.subplots(figsize=(6, 4))
                    ax.plot(training.steps, training[column], linewidth=1, alpha=.4)
                    ax.plot(training.steps, training[column].rolling(10, min_periods=1).mean(), linewidth=2)
                    ax.set(title=title, xlabel="Training steps", ylabel=column)
                    ax.grid(alpha=.4); fig.tight_layout(); fig.savefig(figures / name, dpi=160)
    plt.close("all")
    save_json(args.output / "paper2.json", {
        "paper": "Nondisruptive Multi-Layer Reoptimization for IP-over-WDM Networks Using DRL",
        "topology": "paper_drl (tái dựng: 40 nút quang, 80 sợi, 20 router, 50 link IP, 80 Gbps × 0,8)",
        "budget": RAW["budget"], "levels": LEVELS, "seen": sorted(SEEN),
        "checkpoint": str(args.checkpoint) if args.checkpoint else None,
        "milp_seconds": args.milp_seconds,
        "summary": json.loads(summary.reset_index().to_json(orient="records")),
        "rows": json.loads(frame.to_json(orient="records"))})
    print(summary.to_string())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["bench", "report"])
    parser.add_argument("--algorithms", nargs="+", default=["sa", "milp"], choices=["sa", "milp", "drl"])
    parser.add_argument("--levels", nargs="+", type=int, default=LEVELS)
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--milp-seconds", type=float, default=600)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--drl-samples", type=int, default=0,
                        help="0 = suy luận tất định; N > 0 = lấy mẫu policy N lần, giữ nghiệm tốt nhất (drl_sN).")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    bench(args) if args.command == "bench" else report(args)


if __name__ == "__main__":
    main()
