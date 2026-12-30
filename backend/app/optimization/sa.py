from dataclasses import dataclass, field, replace
import math
import random
from time import perf_counter

from app.simulation.constraints import Budget, validate_all
from app.simulation.mbb import strict_transition
from app.simulation.network_state import installed, lightpath_changes, loads
from app.simulation.routing import ip_candidates, optical_candidates
from app.simulation.wavelength import first_fit, occupancy

from .objective import Result, objective
from .penalties import DEFAULT, penalties


@dataclass(frozen=True)
class SAConfig:
    initial_temperature: float = 1000
    minimum_temperature: float = 1
    cooling: float = 0.95
    iterations_per_temperature: int = 80
    max_iterations: int | None = None
    ip_k: int = 5
    optical_k: int = 4
    coefficients: dict = field(default_factory=lambda: DEFAULT.copy())


def neighbor(state, rng, ip_pool, optical_pool):
    operation = rng.randrange(3)
    if operation == 0 and state.demands:
        index = rng.randrange(len(state.demands))
        choices = [p for p in ip_pool[index] if p != state.routes[index]]
        if choices:
            return replace(state, routes=state.routes[:index] + (rng.choice(choices),) + state.routes[index+1:])
    elif operation == 1 and optical_pool:
        traffic, counts = loads(state), installed(state)
        links = list(optical_pool)
        rng.shuffle(links)
        if rng.random() < 0.85:
            links.sort(key=lambda link: traffic[link] - counts[link] * state.topology.effective_capacity, reverse=True)
        slots = occupancy(state.lightpaths)
        for link in links:
            paths = list(optical_pool[link])
            rng.shuffle(paths)
            lp = first_fit(state.topology, link, paths, slots)
            if lp:
                return replace(state, lightpaths=(*state.lightpaths, lp))
    elif operation == 2 and state.lightpaths:
        counts, traffic = installed(state), loads(state)
        surplus = [i for i, lp in enumerate(state.lightpaths)
                   if (counts[lp.ip_link] - 1) * state.topology.effective_capacity >= traffic[lp.ip_link]]
        index = rng.choice(surplus) if surplus and rng.random() < 0.85 else rng.randrange(len(state.lightpaths))
        return replace(state, lightpaths=state.lightpaths[:index] + state.lightpaths[index+1:])
    return state


def solve(initial, budget=Budget(strict=35), config=SAConfig(), seed=None, progress=None, cancelled=None):
    started = perf_counter()
    if not 0 < config.cooling < 1 or not 0 < config.minimum_temperature < config.initial_temperature:
        raise ValueError("Lịch nhiệt SA không hợp lệ.")
    if config.iterations_per_temperature < 1 or (config.max_iterations is not None and config.max_iterations < 1):
        raise ValueError("Số vòng SA phải dương.")
    coefficients = DEFAULT | config.coefficients
    if any(not math.isfinite(value) or value <= 0 for value in coefficients.values()):
        raise ValueError("Hệ số phạt SA phải dương và hữu hạn.")
    if not validate_all(initial).is_feasible:
        raise ValueError("S0 không khả thi.")
    rng = random.Random(initial.seed if seed is None else seed)
    ip_pool = [ip_candidates(initial.topology, d, config.ip_k) for d in initial.demands]
    optical_pool = {link: optical_candidates(initial.topology, link, config.optical_k)
                    for link in initial.topology.ip_links}
    levels = math.ceil(math.log(config.minimum_temperature / config.initial_temperature) / math.log(config.cooling))
    total = levels * config.iterations_per_temperature
    if config.max_iterations is not None:
        total = min(total, config.max_iterations)
    current = best = initial
    temperature = config.initial_temperature
    cost = objective(current)
    history = []
    accepted = 0
    for i in range(1, total + 1):
        if cancelled and cancelled():
            break
        trial = neighbor(current, rng, ip_pool, optical_pool)
        check = validate_all(trial, initial, budget, strict=True)
        scores = penalties(check.violations, coefficients)
        new_cost = objective(trial) + sum(scores.values())
        delta = new_cost - cost
        if delta <= 0 or rng.random() < math.exp(-delta / temperature):
            accepted += 1
            current, cost = trial, new_cost
            if check.is_feasible and objective(current) < objective(best):
                best = current
        current_check = check if current is trial else validate_all(current, initial, budget, strict=True)
        current_scores = scores if current is trial else penalties(current_check.violations, coefficients)
        add, remove = lightpath_changes(initial, current)
        row = {"iteration": i, "temperature": temperature, "current_objective": objective(current),
               "penalized_cost": cost, "best_feasible_objective": objective(best), "acceptance_rate": accepted / i,
               "penalties": current_scores, "is_feasible": current_check.is_feasible,
               "candidate_feasible": check.is_feasible,
               "violations": len(current_check.violations), "added": len(add), "removed": len(remove),
               "elapsed": perf_counter()-started, "progress": i / total}
        history.append(row)
        if progress and (i == 1 or i == total or i % max(1, total // 120) == 0):
            progress(row)
        if i % config.iterations_per_temperature == 0:
            temperature *= config.cooling
    transition = strict_transition(initial, best, budget)
    if not transition.accepted:
        raise RuntimeError("Kiểm tra độc lập trạng thái tốt nhất của SA thất bại.")
    status = "cancelled" if cancelled and cancelled() else "feasible"
    return Result("sa", best, status, perf_counter()-started, "strict", transition.events, history)
