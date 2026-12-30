import argparse
import csv
from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path
from time import perf_counter

import torch
import yaml
from sb3_contrib import MaskablePPO
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import SubprocVecEnv, VecMonitor

from app.services.datasets import ROOT, build_demo, reconstructed, save_json
from app.simulation.constraints import Budget
from app.simulation.initializer import AllocationError, initialize
from app.simulation.traffic import generate_demands

from .environment import EnvConfig, OpticalNetworkEnv
from .observations import FEATURE_SCHEMA
from .policy import OpticalPolicy


@dataclass(frozen=True)
class TrainingConfig:
    profile: str = "demo"
    steps: int = 256
    d_max: int = 24
    k: int = 4
    pool: int = 5
    max_episode_steps: int = 12
    grace: int = 2
    learning_rate: float = 0.0003
    rollout: int = 64
    batch_size: int = 32
    epochs: int = 5
    gae_lambda: float = 0.95
    entropy: float = 0.01
    clip: float = 0.2
    curriculum: tuple = ((4, 6), (6, 9, 12))
    evaluation_levels: tuple = (6, 12, 18)
    actor_width: int = 256
    critic_width: int = 512
    seed: int = 2026
    dynamic: bool = True
    shared_scorer: bool = True
    use_masking: bool = True
    use_curriculum: bool = True
    n_envs: int = 1
    physical_mask: bool = False
    step_cost: float = 0.01

    def env_config(self):
        return EnvConfig(self.d_max, self.k, self.pool, self.max_episode_steps, self.grace, dynamic=self.dynamic,
                         physical_mask=self.physical_mask, step_cost=self.step_cost)


class EpisodeSource:
    """Nguồn S0 có thể pickle, dùng cho môi trường chạy trong tiến trình con (n_envs > 1)."""

    def __init__(self, profile, levels, low, high, pool, optical_k, seed):
        self.profile, self.levels, self.low, self.high = profile, tuple(levels), low, high
        self.pool, self.optical_k, self.seed = pool, optical_k, seed
        self._topology = None

    def __getstate__(self):
        return self.__dict__ | {"_topology": None}

    @property
    def topology(self):
        if self._topology is None:
            self._topology = build_demo() if self.profile == "demo" else reconstructed("paper_drl")
        return self._topology

    def __call__(self, rng):
        for _ in range(12):
            count = int(rng.choice(self.levels))
            seed = int(rng.integers(0, 1_000_000)) + self.seed * 1_000_000
            try:
                return initialize(self.topology, generate_demands(self.topology, count, seed, self.low, self.high),
                                  seed, ip_k=self.pool, optical_k=self.optical_k)
            except AllocationError:
                continue
        raise AllocationError("Không thể sinh episode khả thi trong profile training.")


def make_env(source, env_config, budget):
    return lambda: OpticalNetworkEnv(source, env_config, budget, record_events=False)


def write_csv(path, rows):
    if rows:
        fields = list(dict.fromkeys(k for row in rows for k in row))
        temp = path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        temp.replace(path)


def training_profile(mode):
    if mode == "full":
        raw = yaml.safe_load((ROOT / "configs/paper_drl.yaml").read_text(encoding="utf-8"))
        return TrainingConfig(profile="paper_drl", **raw["training"]), Budget(**raw["budget"])
    if mode == "smoke":
        return TrainingConfig(steps=64, rollout=32, batch_size=16, max_episode_steps=6,
                              curriculum=((4,), (6,)), evaluation_levels=(4, 6)), Budget(strict=35)
    return TrainingConfig(), Budget(strict=35)


def save_checkpoint(model, path):
    temp = path.with_name(path.stem + ".tmp.zip")
    model.save(temp)
    temp.replace(path)


def run_episode(model, initial, env_config, budget, deterministic, use_masking):
    env = OpticalNetworkEnv(initial, env_config, budget, record_events=False)
    obs, _ = env.reset(seed=initial.seed % (2**32))
    total = 0.0
    while not env.finished:
        action, _ = model.predict(obs, deterministic=deterministic,
                                  action_masks=env.action_masks() if use_masking else None)
        obs, reward, *_ = env.step(int(action))
        total += reward
    return {"initial": len(initial.lightpaths), "best": len(env.best.lightpaths), "reward": total,
            "invalid_action_rate": env.invalid / env.steps, "feasible_action_rate": 1 - env.invalid / env.steps}


class TrainingLogger(BaseCallback):
    def __init__(self, callback, cancelled, path, start, config):
        super().__init__()
        self.callback = callback
        self.cancelled = cancelled
        self.path = path
        self.start = start
        self.config = config
        self.rows = []
        self.invalid = self.sample_count = 0
        self.on_checkpoint = None
        self.checkpoint_every = 0
        self.last_checkpoint = start

    def _on_step(self):
        for info in self.locals.get("infos", []):
            self.invalid += int(not info.get("valid", True))
            self.sample_count += 1
        return not (self.cancelled and self.cancelled())

    def _on_rollout_end(self):
        logged = self.model.logger.name_to_value
        elapsed_steps = self.num_timesteps - self.start
        episodes = list(self.model.ep_info_buffer)
        row = {
            "steps": self.num_timesteps, "progress": min(1, elapsed_steps / self.config.steps),
            "episode_reward": episodes[-1]["r"] if episodes else None,
            "mean_reward": sum(ep["r"] for ep in episodes)/len(episodes) if episodes else None,
            "invalid_action_rate": self.invalid / max(1, self.sample_count),
            "feasible_action_rate": 1 - self.invalid / max(1, self.sample_count),
        }
        for key in ("policy_gradient_loss", "value_loss", "entropy_loss", "loss", "learning_rate",
                    "explained_variance", "approx_kl"):
            if f"train/{key}" in logged:
                row[key] = float(logged[f"train/{key}"])
        self.rows.append(row)
        write_csv(self.path / "training_metrics.csv", self.rows)
        if self.callback:
            self.callback(row)
        if self.on_checkpoint and self.checkpoint_every and \
                self.num_timesteps - self.last_checkpoint >= self.checkpoint_every:
            self.on_checkpoint()
            self.last_checkpoint = self.num_timesteps


RESUME_STATE = "resume_state.json"
LATEST = "latest_model.zip"


def train(config, budget, output, resume=None, progress=None, cancelled=None, checkpoint_every=0, continue_run=False):
    """checkpoint_every > 0: cứ sau ngần ấy bước lưu latest_model.zip + resume_state.json.
    continue_run=True: tiếp tục đúng chỗ đã lưu (giai đoạn curriculum, log, điểm best) trong output."""
    if min(config.steps, config.rollout, config.batch_size, config.epochs) < 1 or (
        not 1 < config.batch_size <= config.rollout or config.rollout % config.batch_size
    ):
        raise ValueError("Batch size phải chia hết rollout và nằm trong khoảng [2, rollout].")
    if not config.curriculum or any(not stage or min(stage) < 1 or max(stage) > config.d_max for stage in config.curriculum):
        raise ValueError("Các mức curriculum phải nằm trong [1, D_max].")
    if not config.evaluation_levels or min(config.evaluation_levels) < 1 or max(config.evaluation_levels) > config.d_max:
        raise ValueError("Các mức đánh giá phải nằm trong [1, D_max].")
    if config.profile not in ("demo", "paper_drl"):
        raise ValueError("Profile training phải là demo hoặc paper_drl.")
    torch.set_num_threads(1)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    topology = build_demo() if config.profile == "demo" else reconstructed("paper_drl")
    low, high = (10, 75) if config.profile == "demo" else (20, 100)
    stages = list(config.curriculum) if config.use_curriculum else [sorted({n for levels in config.curriculum for n in levels})]
    stage_index = 0
    env_config = config.env_config()

    def initial_at(count, seed):
        return initialize(topology, generate_demands(topology, count, seed, low, high), seed,
                          ip_k=config.pool, optical_k=env_config.optical_k)

    def source(rng):
        for _ in range(12):
            count = int(rng.choice(stages[stage_index]))
            seed = int(rng.integers(0, 1_000_000)) + config.seed * 1_000_000
            try:
                return initial_at(count, seed)
            except AllocationError:
                continue
        raise AllocationError("Không thể sinh episode khả thi trong profile training.")
    if config.rollout % config.n_envs:
        raise ValueError("Rollout phải chia hết cho n_envs.")
    n_steps = config.rollout // config.n_envs

    def stage_source(index):
        return EpisodeSource(config.profile, stages[index], low, high, config.pool, env_config.optical_k, config.seed)
    if config.n_envs == 1:
        env = Monitor(OpticalNetworkEnv(source, env_config, budget, record_events=False))
    else:
        # Mỗi tiến trình con chạy một môi trường; tổng bước mỗi rollout vẫn là config.rollout.
        env = VecMonitor(SubprocVecEnv([make_env(stage_source(0), env_config, budget)
                                        for _ in range(config.n_envs)]))
    state_path = Path(output) / RESUME_STATE
    saved = None
    if continue_run and state_path.exists() and (Path(output) / LATEST).exists():
        saved = json.loads(state_path.read_text(encoding="utf-8"))
        if saved["n_envs"] != config.n_envs:
            # Tổng rollout giữ nguyên config.rollout; chỉ số bước mỗi môi trường thay đổi.
            print(f"Đổi số môi trường {saved['n_envs']} → {config.n_envs} (rollout vẫn {config.rollout}).", flush=True)
        if saved["steps"] != config.steps:
            # Cho phép đổi tổng số bước khi giai đoạn curriculum đầu chưa kết thúc; nếu đã qua mốc mới
            # thì giai đoạn đầu dừng ngay ở bước hiện tại.
            if saved["completed"] > 0 or saved["num_timesteps"] - saved["base_steps"] >= config.steps:
                raise ValueError("Không thể đổi steps sau khi đã qua giai đoạn curriculum đầu.")
            print(f"Đổi tổng số bước {saved['steps']} → {config.steps}.", flush=True)
        model = MaskablePPO.load(Path(output) / LATEST, env=env, device="cpu", n_steps=n_steps)
    elif resume:
        from .inference import load_compatible
        model, stored = load_compatible(
            Path(resume), env_config, env=env, learning_rate=config.learning_rate,
            n_steps=n_steps, batch_size=config.batch_size, n_epochs=config.epochs,
            gae_lambda=config.gae_lambda, ent_coef=config.entropy, clip_range=config.clip, seed=config.seed,
        )
        expected_policy = "shared_scorer" if config.shared_scorer else "mlp_ablation"
        if stored["policy"] != expected_policy:
            raise ValueError("Kiến trúc policy phải khớp checkpoint khi tiếp tục huấn luyện.")
    else:
        policy = OpticalPolicy if config.shared_scorer else "MlpPolicy"
        kwargs = dict(d_max=config.d_max, k=config.k, actor_width=config.actor_width,
                      critic_width=config.critic_width) if config.shared_scorer else {}
        model = MaskablePPO(policy, env, learning_rate=config.learning_rate, n_steps=n_steps,
                            batch_size=config.batch_size, n_epochs=config.epochs, gamma=1, gae_lambda=config.gae_lambda,
                            ent_coef=config.entropy, clip_range=config.clip, policy_kwargs=kwargs,
                            seed=config.seed, device="cpu")
    base_steps = saved["base_steps"] if saved else model.num_timesteps
    if config.n_envs == 1:
        env.reset(seed=config.seed + model.num_timesteps)
    else:
        env.seed(config.seed + model.num_timesteps)
    raw_config = asdict(config) | {"budget": asdict(budget), "resume": str(resume) if resume else None}
    if not saved:
        (output / "training_config.yaml").write_text(yaml.safe_dump(raw_config, allow_unicode=True), encoding="utf-8")
    save_json(output / "feature_schema.json", FEATURE_SCHEMA)
    logger = TrainingLogger(progress, cancelled, output, base_steps, config)
    run = {"completed": 0, "best": None, "evaluation": []}
    if saved:
        run = {key: saved[key] for key in run}
        logger.rows, logger.invalid, logger.sample_count = saved["rows"], saved["invalid"], saved["sample_count"]
        logger.last_checkpoint = model.num_timesteps
        print(f"Tiếp tục từ bước {model.num_timesteps}, giai đoạn {run['completed'] + 1}.", flush=True)

    def checkpoint():
        save_checkpoint(model, output / LATEST)
        state = run | {"base_steps": base_steps, "num_timesteps": model.num_timesteps, "rows": logger.rows,
                       "invalid": logger.invalid, "sample_count": logger.sample_count,
                       "n_envs": config.n_envs, "steps": config.steps}
        temp = state_path.with_suffix(".tmp")
        temp.write_text(json.dumps(state, ensure_ascii=False, default=float), encoding="utf-8")
        temp.replace(state_path)
        print(f"Đã lưu checkpoint ở bước {model.num_timesteps}.", flush=True)
    if checkpoint_every:
        logger.on_checkpoint, logger.checkpoint_every = checkpoint, checkpoint_every
    evaluation = run["evaluation"]
    best_score = float("-inf") if run["best"] is None else run["best"]
    for stage_index in range(run["completed"], len(stages)):
        if cancelled and cancelled():
            break
        if config.n_envs > 1:
            env.set_attr("source", stage_source(stage_index))
        # SB3 collects complete rollouts. Keep the first curriculum stage on a rollout boundary.
        boundary = int(config.steps * (stage_index+1) / len(stages))
        if stage_index < len(stages)-1:
            boundary = max(config.rollout, (boundary // config.rollout) * config.rollout)
        remaining = boundary - (model.num_timesteps - base_steps)
        if remaining > 0:
            model.learn(remaining, callback=logger, reset_num_timesteps=False, use_masking=config.use_masking)
        stage_rows = []
        for level in config.evaluation_levels:
            seed = -100000 - level
            initial = initial_at(level, seed)
            stage_rows.append({"split": "validation", "stage": stage_index+1, "demands": level, "seed": seed,
                               **run_episode(model, initial, env_config, budget, True, config.use_masking)})
        evaluation.extend(stage_rows)
        score = sum((row["initial"]-row["best"])/max(row["initial"], 1) for row in stage_rows) / len(stage_rows)
        if score > best_score:
            best_score = score
            save_checkpoint(model, output / "best_model.zip")
        run.update(completed=stage_index + 1, best=best_score)
        if checkpoint_every:
            checkpoint()
        if cancelled and cancelled():
            break
    if not (output / "best_model.zip").exists():
        save_checkpoint(model, output / "best_model.zip")
    save_checkpoint(model, output / "final_model.zip")
    if not (cancelled and cancelled()):
        selected = MaskablePPO.load(output / "best_model.zip", device="cpu")
        for level in config.evaluation_levels:
            seed = -200000 - level
            initial = initial_at(level, seed)
            evaluation.append({"split": "test", "demands": level, "seed": seed,
                               **run_episode(selected, initial, env_config, budget, True, config.use_masking)})
    write_csv(output / "evaluation_metrics.csv", evaluation)
    metadata = {
        "feature_version": FEATURE_SCHEMA["version"], "d_max": config.d_max, "k": config.k, "profile": config.profile,
        "env": asdict(env_config), "budget": asdict(budget), "seed": config.seed,
        "total_steps": model.num_timesteps, "steps_this_run": model.num_timesteps-base_steps,
        "runtime": perf_counter()-started, "cancelled": bool(cancelled and cancelled()),
        "policy": "shared_scorer" if config.shared_scorer else "mlp_ablation", "masking": config.use_masking,
    }
    if config.n_envs > 1:
        env.close()
    save_json(output / "metadata.json", metadata)
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["smoke", "demo", "full"], nargs="?", default="smoke")
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--steps", type=int)
    parser.add_argument("--n-envs", type=int, default=1)
    parser.add_argument("--checkpoint-every", type=int, default=0, help="Lưu để tiếp tục sau mỗi N bước (0 = tắt).")
    parser.add_argument("--continue", dest="continue_run", action="store_true",
                        help="Tiếp tục lần chạy đã lưu trong --output.")
    args = parser.parse_args()
    config, budget = training_profile(args.mode)
    if args.steps is not None:
        config = replace(config, steps=args.steps)
    config = replace(config, n_envs=args.n_envs)
    print(json.dumps(train(config, budget, args.output or ROOT / "artifacts/models" / args.mode,
                           resume=args.resume, progress=lambda row: print(row, flush=True),
                           checkpoint_every=args.checkpoint_every, continue_run=args.continue_run),
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
