"""Tái lập toàn bộ phần thực nghiệm của bài báo [1] (SA nhận biết lớp vật lý) trên topology paper_sa.

Thí nghiệm A (Fig. 1–3): mức demand 5, 20, 40, 70, 100; ρ = 35; so sánh S0 và SA.
Thí nghiệm B (Fig. 4): ρ ∈ {5, 15, 25, 35} × demand 20, 40, 60, 100.

Bài báo không công bố p_trans. Nhân mọi chi phí (Ecost và PEN) với p_trans tương đương
chia T0 và T_min cho p_trans, nên script giữ nguyên code SA và quy đổi lịch nhiệt.
Chạy:  python scripts/paper1.py [--seeds 10] [--workers 8] [--p-trans 1000]
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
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

SEEDS = [17, 23, 41, 61, 89, 113, 151, 191, 239, 293, 331, 373, 419, 457, 499]
LEVELS_A = [5, 20, 40, 70, 100]
LEVELS_B = [20, 40, 60, 100]
RHOS = [5, 15, 25, 35]
RAW = yaml.safe_load((ROOT / "configs/paper_sa.yaml").read_text(encoding="utf-8"))


def job(task):
    experiment, algorithm, level, seed, rho, p_trans, milp_seconds = task
    topology = reconstructed("paper_sa")
    low, high = RAW["bandwidth"]
    initial = initialize(topology, generate_demands(topology, level, seed, low, high), seed, ip_k=5)
    budget = Budget(strict=rho)
    if algorithm == "milp":
        result = milp(initial, budget, MILPConfig(time_limit=milp_seconds, ip_k=5, optical_k=4))
    else:
        scale = 1 if algorithm == "sa_ptrans1" else p_trans
        config = SAConfig(**RAW["sa"])
        config = replace(config, initial_temperature=config.initial_temperature / scale,
                         minimum_temperature=config.minimum_temperature / scale)
        result = sa(initial, budget, config)
    row = {"experiment": experiment, "algorithm": algorithm, "demand_level": level, "seed": seed, "rho": rho,
           "status": result.status, "runtime": result.runtime, "initial_lightpaths": len(initial.lightpaths),
           "initial_load_percent": metrics(initial)["network_load_percent"],
           "mip_gap": result.solver.get("mip_gap") if result.solver else None}
    if result.state is not None and validate_all(result.state, initial, budget, strict=True).is_feasible:
        m = metrics(result.state, initial)
        row.update({k: m[k] for k in ["lightpath_count", "improvement_percent", "network_load_percent",
                                      "added", "removed", "budget_usage", "peak_ip_utilization"]})
        row["feasible"] = True
    else:
        row["feasible"] = False
    return row


def figures(frame, output, p_trans):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    output.mkdir(parents=True, exist_ok=True)
    frame = frame[frame.feasible.astype(bool)]
    a = frame[frame.experiment == "A"]
    sa_ = a[a.algorithm == "sa"].groupby("demand_level")
    style = dict(marker="o", linewidth=2)

    # Fig. 1 – tổng chi phí (số lightpath × p_trans, vẽ theo số lightpath như bài báo)
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    ax.plot(sa_.initial_lightpaths.mean(), "--", label="Initial Allocation", **style)
    ax.plot(sa_.lightpath_count.mean(), "-", marker="s", linewidth=2, label="SA Energy Optimized")
    milp_ = a[a.algorithm == "milp"].groupby("demand_level").lightpath_count.mean()
    if not milp_.empty:
        ax.plot(milp_, ":", marker="^", color="gray", label="MILP (tham chiếu)")
    ax.set(title="Fig. 1 – Initial vs SA", xlabel="Number of Demands", ylabel="Number of Lightpaths")
    ax.grid(alpha=.4); ax.legend(); fig.tight_layout(); fig.savefig(output / "fig1_total_cost.png", dpi=160)

    # Fig. 2 – số lightpath thêm/xóa
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    ax.plot(sa_.added.mean(), "-", label="Added lightpaths", **style)
    ax.plot(sa_.removed.mean(), "--", marker="s", linewidth=2, label="Removed lightpaths")
    ax.set(title="Fig. 2 – Added / Removed", xlabel="Number of Demands", ylabel="Number of Lightpaths")
    ax.grid(alpha=.4); ax.legend(); fig.tight_layout(); fig.savefig(output / "fig2_add_remove.png", dpi=160)

    # Fig. 3 – tải mạng
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    ax.plot(sa_.initial_load_percent.mean(), "--", label="Initial load", **style)
    ax.plot(sa_.network_load_percent.mean(), "-", marker="s", linewidth=2, label="Optimized load")
    ax.set(title="Fig. 3 – Network Load", xlabel="Number of Demands", ylabel="Network Load (%)")
    ax.grid(alpha=.4); ax.legend(); fig.tight_layout(); fig.savefig(output / "fig3_network_load.png", dpi=160)

    # Fig. 4 – ảnh hưởng của ρ
    b = frame[frame.experiment == "B"]
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    for level, group in b.groupby("demand_level"):
        ax.plot(group.groupby("rho").improvement_percent.mean(), marker="o", linewidth=2, label=f"{level} demands")
    ax.set(title="Fig. 4 – Impact of ρ", xlabel="Rho limit", ylabel="Improvement (%)", xticks=RHOS)
    ax.grid(alpha=.4); ax.legend(); fig.tight_layout(); fig.savefig(output / "fig4_rho.png", dpi=160)
    plt.close("all")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--p-trans", type=float, default=1000)
    parser.add_argument("--milp-seconds", type=float, default=30)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/experiments/paper_sa")
    parser.add_argument("--resume", action="store_true", help="giữ các lượt thành công trong runs.csv, chỉ chạy lại lượt thiếu hoặc lỗi")
    args = parser.parse_args()
    seeds = SEEDS[:args.seeds]
    tasks = [("A", algo, level, seed, 35, args.p_trans, args.milp_seconds)
             for level in LEVELS_A for seed in seeds for algo in ("sa", "sa_ptrans1", "milp")]
    tasks += [("B", "sa", level, seed, rho, args.p_trans, args.milp_seconds)
              for level in LEVELS_B for rho in RHOS for seed in seeds]
    started, rows = perf_counter(), []
    if args.resume and (args.output / "runs.csv").is_file():
        done = pd.read_csv(args.output / "runs.csv")
        done = done[done.status != "error"]
        rows = done.astype(object).where(done.notna(), None).to_dict("records")
        finished = {(r["experiment"], r["algorithm"], r["demand_level"], r["seed"], r["rho"]) for r in rows}
        tasks = [t for t in tasks if t[:5] not in finished]
        print(f"Resume: giữ {len(rows)} lượt, chạy lại {len(tasks)} lượt", flush=True)
    with ProcessPoolExecutor(args.workers) as pool:
        futures = {pool.submit(job, task): task for task in tasks}
        for i, future in enumerate(as_completed(futures), 1):
            task = futures[future]
            try:
                row = future.result()
            except Exception as exc:  # ghi lỗi, không dừng cả lượt chạy
                row = {"experiment": task[0], "algorithm": task[1], "demand_level": task[2], "seed": task[3],
                       "rho": task[4], "status": "error", "error": repr(exc), "feasible": False}
            rows.append(row)
            print(f"[{i}/{len(tasks)} {perf_counter()-started:6.0f}s] {row['experiment']} {row['algorithm']:10s} "
                  f"D={row['demand_level']:3d} ρ={row['rho']:2d} seed={row['seed']:3d} -> "
                  f"{row.get('initial_lightpaths')}→{row.get('lightpath_count')} {row['status']}", flush=True)
    frame = pd.DataFrame(rows).sort_values(["experiment", "algorithm", "demand_level", "rho", "seed"])
    args.output.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.output / "runs.csv", index=False, encoding="utf-8-sig")
    ok = frame[frame.feasible.astype(bool)]
    cols = ["initial_lightpaths", "lightpath_count", "improvement_percent", "initial_load_percent",
            "network_load_percent", "added", "removed", "runtime"]
    summary = ok.groupby(["experiment", "algorithm", "demand_level", "rho"])[cols].agg(["mean", "std"]).round(2)
    summary.to_csv(args.output / "summary.csv", encoding="utf-8-sig")
    save_json(args.output / "paper1.json", {
        "paper": "Physically Aware Multi-Layer Reoptimization for IP-over-WDM Networks",
        "topology": "paper_sa (tái dựng: 10 nút quang, 14 cáp, 6 router, 8 link IP, 70 slot, 80 Gbps)",
        "seeds": seeds, "levels_fig1_3": LEVELS_A, "levels_fig4": LEVELS_B, "rhos": RHOS,
        "p_trans": args.p_trans, "milp_seconds": args.milp_seconds, "sa": RAW["sa"],
        "wall_seconds": perf_counter() - started,
        "rows": frame.astype(object).where(frame.notna(), None).to_dict("records")})
    figures(frame, args.output / "figures", args.p_trans)
    print(summary.to_string())


if __name__ == "__main__":
    main()
