from dataclasses import dataclass

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from app.metrics.network import metrics
from app.simulation.constraints import Budget, validate_all
from app.simulation.repair import finish_grace, reroute
from app.simulation.routing import optical_candidates
from app.simulation.mbb import Event

from .action_mask import build_mask
from .candidates import generate_candidates
from .observations import observe, shape
from .reward import reward


@dataclass(frozen=True)
class EnvConfig:
    d_max: int = 24
    k: int = 4
    pool: int = 5
    max_steps: int = 16
    grace: int = 2
    optical_k: int = 4
    b_max: float = 100
    dynamic: bool = True
    physical_mask: bool = False
    step_cost: float = 0.01


class OpticalNetworkEnv(gym.Env):
    def __init__(self, source, config=EnvConfig(), budget=Budget(), record_events=True):
        if min(config.d_max, config.k, config.max_steps, config.optical_k, config.b_max) <= 0 or (
            config.grace < 0 or config.pool < config.k
        ):
            raise ValueError("Cấu hình Gymnasium ngoài miền hợp lệ.")
        self.source = source
        self.config = config
        self.budget = budget
        self.record_events = record_events
        self.observation_space = spaces.Box(-1, 1, shape=(shape(config.d_max, config.k),), dtype=np.float32)
        self.action_space = spaces.Discrete(1 + config.d_max * config.k)
        self.optical_cache = {}

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.initial = self.source(self.np_random) if callable(self.source) else self.source
        if len(self.initial.demands) > self.config.d_max or not validate_all(self.initial).is_feasible:
            raise ValueError("S0 không khả thi hoặc có nhiều demand hơn D_max.")
        self.state = self.best = self.initial
        self.steps = self.invalid = self.successful = self.best_events = 0
        self.events = []
        self.finished = False
        topology = self.initial.topology
        if topology not in self.optical_cache:
            self.optical_cache[topology] = {edge: optical_candidates(topology, edge, self.config.optical_k)
                                            for edge in topology.ip_links}
        self.optical_pool = self.optical_cache[topology]
        self.generate_candidates()
        return self.get_observation(), {}

    def generate_candidates(self):
        self.candidates = generate_candidates(self.state, self.initial, self.config, self.budget, self.optical_pool)
        return self.candidates

    def get_observation(self):
        return observe(self)

    def action_masks(self):
        return build_mask(self.candidates, self.state.routes, self.config.d_max, self.config.k,
                          self.config.physical_mask)

    def repair_state(self, i, path):
        return reroute(self.state, self.initial, i, path, budget=self.budget, grace=self.config.grace,
                       optical_pool=self.optical_pool, record=self.record_events)

    def apply_reroute(self, i, k):
        return self.repair_state(i, self.candidates[i][k].path)

    def compute_reward(self, before, valid):
        return reward(before, len(self.state.lightpaths), len(self.initial.lightpaths), valid, self.config.step_cost)

    def validate_state(self):
        return validate_all(self.state, self.initial, self.budget)

    def get_metrics(self):
        return metrics(self.state, self.initial)

    def record_best(self):
        if len(self.state.lightpaths) < len(self.best.lightpaths):
            self.best, self.best_events = self.state, len(self.events)

    def step(self, action):
        if self.finished:
            raise RuntimeError("Episode đã hết. Gọi reset trước bước tiếp theo.")
        action = int(action)
        before = len(self.state.lightpaths)
        terminated = action == 0
        valid = self.action_space.contains(action) and self.action_masks()[action]
        self.steps += 1
        truncated = self.steps >= self.config.max_steps and not terminated
        if valid and not terminated:
            i, k = divmod(action - 1, self.config.k)
            transition = self.apply_reroute(i, k)
            self.events.extend(transition.events if self.record_events else ())
            valid = transition.accepted
            if valid:
                self.state = transition.state
                self.successful += 1
                self.record_best()
                if not truncated:
                    self.generate_candidates()
        elif not valid and self.record_events:
            self.events.append(Event("rollback_triggered", self.state, "Hành động bị mask hoặc ngoài miền."))
        if not valid:
            self.invalid += 1
        value = self.compute_reward(before, valid)
        if terminated or truncated:
            stop_before = len(self.state.lightpaths)
            transition = finish_grace(self.state, self.initial, budget=self.budget, grace=self.config.grace,
                                      optical_pool=self.optical_pool, record=self.record_events)
            self.events.extend(transition.events if self.record_events else ())
            self.state = transition.state
            self.record_best()
            if valid:
                value = self.compute_reward(before, True)
            elif stop_before != len(self.state.lightpaths):
                value += 10 * (stop_before - len(self.state.lightpaths)) / max(1, len(self.initial.lightpaths))
        self.finished = terminated or truncated
        return self.get_observation(), float(value), terminated, truncated, {
            "valid": bool(valid), "invalid_action_rate": self.invalid / self.steps,
            "feasible_action_rate": 1 - self.invalid / self.steps, "best": len(self.best.lightpaths),
            "objective": len(self.state.lightpaths),
        }
