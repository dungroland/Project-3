import json
from pathlib import Path
from time import perf_counter

import torch
from sb3_contrib import MaskablePPO

from app.optimization.objective import Result
from app.simulation.constraints import Budget, validate_all
from app.simulation.mbb import Event

from .environment import EnvConfig, OpticalNetworkEnv
from .observations import FEATURE_SCHEMA, shape


def load_compatible(path, config, env=None, **overrides):
    path = Path(path)
    metadata = json.loads((path.parent / "metadata.json").read_text(encoding="utf-8"))
    expected = (metadata["d_max"], metadata["k"], metadata["feature_version"])
    if expected != (config.d_max, config.k, FEATURE_SCHEMA["version"]):
        raise ValueError("Checkpoint không tương thích với D_max, K hoặc phiên bản đặc trưng.")
    model = MaskablePPO.load(path, env=env, device="cpu", **overrides)
    if model.observation_space.shape != (shape(config.d_max, config.k),) or model.action_space.n != 1 + config.d_max * config.k:
        raise ValueError("Không gian observation/action của checkpoint không khớp metadata.")
    return model, metadata


def solve(initial, checkpoint, budget=None, config=None, progress=None, cancelled=None, deterministic=True, samples=1):
    """deterministic=False: lấy mẫu theo policy `samples` lần (seed cố định), giữ cấu hình tốt nhất."""
    if not deterministic:
        torch.manual_seed(initial.seed)
        results = [_solve(initial, checkpoint, budget, config, progress, cancelled, False) for _ in range(samples)]
        best = min(results, key=lambda r: len(r.state.lightpaths))
        best.solver["samples"] = samples
        best.solver["total_runtime_all_samples"] = sum(r.runtime for r in results)
        return best
    return _solve(initial, checkpoint, budget, config, progress, cancelled, True)


def _solve(initial, checkpoint, budget, config, progress, cancelled, deterministic):
    started = perf_counter()
    torch.set_num_threads(1)
    checkpoint = Path(checkpoint)
    metadata = json.loads((checkpoint.parent / "metadata.json").read_text(encoding="utf-8"))
    config = config or EnvConfig(**metadata["env"])
    budget = budget or Budget(**metadata["budget"])
    model, metadata = load_compatible(checkpoint, config)
    loading = perf_counter()-started
    online = perf_counter()
    env = OpticalNetworkEnv(initial, config, budget)
    observation, _ = env.reset(seed=initial.seed % (2**32))
    history = []
    total_reward = 0.0
    while not env.finished and not (cancelled and cancelled()):
        action, _ = model.predict(observation, deterministic=deterministic, action_masks=env.action_masks())
        observation, reward, _, _, info = env.step(int(action))
        total_reward += reward
        row = {"iteration": env.steps, "action": int(action), "reward": reward,
               "best_feasible_objective": info["best"], "current_objective": info["objective"],
               "invalid_action_rate": info["invalid_action_rate"],
               "progress": 1.0 if env.finished else env.steps / config.max_steps}
        history.append(row)
        if progress:
            progress(row)
    elapsed = perf_counter()-online
    if not validate_all(env.best, initial, budget).is_feasible:
        raise RuntimeError("Nghiệm DRL không qua kiểm tra độc lập.")
    status = "cancelled" if cancelled and cancelled() else "feasible"
    events = tuple(env.events[:env.best_events]) or (Event("reconfiguration_committed", initial, "Giữ nguyên S0."),)
    return Result("drl", env.best, status, elapsed, "sequential", events, history,
                  {"model_loading_seconds": loading, "checkpoint_steps": metadata["total_steps"], "reward": total_reward,
                   "episode_final_objective": len(env.state.lightpaths), "episode_event_count": len(env.events)})
