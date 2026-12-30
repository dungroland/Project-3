import numpy as np

from app.simulation.constraints import validate_all
from app.simulation.network_state import loads, required
from app.simulation.topology import edges

from .candidates import max_budget_ratio

FEATURE_SCHEMA = {
    "version": 1, "global": ["demand_ratio", "offered_traffic", "current_improvement", "best_improvement",
                             "episode_progress", "budget_peak", "ip_activity", "feasible"],
    "demand": ["present", "bandwidth", "source_index", "destination_index", "hops", "release_potential"],
    "candidate": ["present", "hops", "dynamic_weight", "added", "released", "net_change", "peak_ip_use",
                  "mean_ip_use", "peak_fiber_use", "mean_fragmentation", "trial_feasible", "budget_peak"],
}


def shape(d_max, k):
    return 8 + 6 * d_max + 12 * d_max * k


def observe(env):
    state, initial, config = env.state, env.initial, env.config
    layers = state.topology
    index = {r.id: i for i, r in enumerate(layers.routers)}
    d_scale = max(1, len(index)-1)
    base = max(1, len(initial.lightpaths))
    use = loads(state)
    global_features = (
        len(state.demands) / config.d_max,
        min(1, sum(d.bandwidth for d in state.demands) / (config.b_max * config.d_max)),
        np.clip((len(initial.lightpaths) - len(state.lightpaths)) / base, -1, 1),
        (len(initial.lightpaths) - len(env.best.lightpaths)) / base,
        min(1, env.steps / config.max_steps),
        max_budget_ratio(initial, state, env.budget),
        len(use) / max(1, len(layers.ip_links)),
        float(validate_all(state, initial, env.budget).is_feasible),
    )
    per_demand = np.zeros((config.d_max, 6), dtype=np.float32)
    per_candidate = np.zeros((config.d_max, config.k, 12), dtype=np.float32)
    for i, (demand, route) in enumerate(zip(state.demands, state.routes)):
        hops = len(route)-1
        release = sum(required(use[e], layers.effective_capacity) -
                      required(use[e]-demand.bandwidth, layers.effective_capacity) for e in edges(route))
        per_demand[i] = (1, min(1, demand.bandwidth / config.b_max), index[demand.source] / d_scale,
                         index[demand.destination] / d_scale, hops / d_scale, min(1, release / max(1, hops)))
        for j, candidate in enumerate(env.candidates[i]):
            per_candidate[i, j] = candidate.features
    output = np.concatenate((np.asarray(global_features, dtype=np.float32), per_demand.ravel(),
                             per_candidate.ravel()))
    return np.clip(output, -1, 1)
