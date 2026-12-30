from collections import defaultdict
from dataclasses import dataclass, replace
from math import inf, isfinite
from time import perf_counter

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_array

from app.simulation.constraints import Budget, validate_all
from app.simulation.lightpath import Lightpath
from app.simulation.mbb import strict_transition
from app.simulation.routing import ip_candidates, optical_candidates
from app.simulation.topology import edges

from .objective import Result


@dataclass(frozen=True)
class MILPConfig:
    solver: str = "highs"
    time_limit: float = 20
    mip_gap: float = 0
    ip_k: int = 5
    optical_k: int = 4
    strict: bool = True
    log: bool = False


class Matrix:
    def __init__(self):
        self.cost = []
        self.low = []
        self.high = []
        self.row = []
        self.col = []
        self.value = []

    def binary(self, cost=0):
        self.cost.append(cost)
        return len(self.cost)-1

    def constraint(self, terms, low=-inf, high=inf):
        for index, coefficient in terms:
            self.row.append(len(self.low))
            self.col.append(index)
            self.value.append(coefficient)
        self.low.append(low)
        self.high.append(high)

    def array(self):
        return coo_array((self.value, (np.asarray(self.row, dtype=np.int32), np.asarray(self.col, dtype=np.int32))),
                         shape=(len(self.low), len(self.cost))).tocsc()


def build_model(initial, budget, config):
    topology = initial.topology
    demand_vars = []
    carry = defaultdict(list)
    provisioning = defaultdict(list)
    slots = defaultdict(list)
    existing_slots = defaultdict(int)
    existing = {lp.key: lp for lp in initial.lightpaths}
    old_counts = defaultdict(int)
    z_vars = {}
    model = Matrix()
    for demand, old_route in zip(initial.demands, initial.routes):
        routes = tuple(dict.fromkeys((*ip_candidates(topology, demand, config.ip_k), old_route)))
        choices = [(path, model.binary()) for path in routes]
        demand_vars.append(choices)
        model.constraint(((index, 1) for path, index in choices), low=1, high=1)
        for path, index in choices:
            for link in edges(path):
                carry[link].append((index, demand.bandwidth))
    for lp in initial.lightpaths:
        old_counts[lp.ip_link] += 1
        for fiber in edges(lp.optical_path):
            existing_slots[fiber, lp.wavelength] += 1
    for link in topology.ip_links:
        paths = tuple(dict.fromkeys((*optical_candidates(topology, link, config.optical_k),
                                    *(lp.optical_path for lp in initial.lightpaths if lp.ip_link == link))))
        for path in paths:
            max_w = min(topology.fiber_map[fiber].wavelengths for fiber in edges(path))
            for w in range(1, max_w+1):
                key = link, path, w
                index = model.binary(1)
                z_vars[key] = index
                provisioning[link].append(index)
                for fiber in edges(path):
                    slots[fiber, w].append((index, key in existing))
        model.constraint([*carry[link], *((i, -topology.effective_capacity) for i in provisioning[link])], high=0)
    for slot, users in slots.items():
        model.constraint(((i, 1) for i, _ in users), high=1)
        if config.strict:
            model.constraint(((i, 1) for i, is_old in users if not is_old), high=1-existing_slots[slot])
    limits = budget.limits(initial)
    retained = [(i, -1) for k, i in z_vars.items() if k in existing]
    if limits["strict"] is not None:
        model.constraint([(i, -1 if k in existing else 1) for k, i in z_vars.items()],
                         high=limits["strict"] - len(existing))
    if limits["optical"] is not None:
        model.constraint(retained, high=limits["optical"] - len(existing))
    if limits["capacity"] is not None:
        for link, variables in provisioning.items():
            model.constraint(((i, 1) for i in variables), old_counts[link]-limits["capacity"],
                             old_counts[link]+limits["capacity"])
    if limits["changed_links"] is not None:
        changed = []
        for link, variables in provisioning.items():
            flag = model.binary()
            changed.append((flag, 1))
            big_m = max(len(variables), 1)
            model.constraint([*((i, 1) for i in variables), (flag, -big_m)], high=old_counts[link])
            model.constraint([*((i, 1) for i in variables), (flag, big_m)], low=old_counts[link])
        model.constraint(changed, high=limits["changed_links"])
    if limits["connectivity"] is not None:
        undirected = defaultdict(list)
        old_active = set()
        for link in topology.ip_links:
            pair = tuple(sorted(link))
            undirected[pair].extend(provisioning[link])
            if old_counts[link]:
                old_active.add(pair)
        toggles = []
        for pair, variables in undirected.items():
            flag = model.binary()
            count = [(i, 1) for i in variables]
            model.constraint([*count, (flag, -len(variables))], high=0)
            model.constraint([*count, (flag, -1)], low=0)
            toggles.append((flag, -1 if pair in old_active else 1))
        model.constraint(toggles, high=limits["connectivity"]-len(old_active))
    return model, demand_vars, z_vars, existing


def optional_float(value):
    return float(value) if value is not None and isfinite(value) else None


def run_solver(model, config):
    matrix = model.array()
    if config.solver == "highs":
        solved = milp(model.cost, integrality=np.ones(len(model.cost)),
                      bounds=Bounds(0, 1), constraints=LinearConstraint(matrix, model.low, model.high),
                      options={"time_limit": config.time_limit, "mip_rel_gap": config.mip_gap, "disp": config.log})
        names = {0: "optimal", 1: "timeout", 2: "infeasible", 3: "unbounded", 4: "error"}
        return solved.x, names.get(solved.status, "error"), {
            "termination": solved.message, "best_bound": optional_float(getattr(solved, "mip_dual_bound", None)),
            "mip_gap": optional_float(getattr(solved, "mip_gap", None)),
            "incumbent_objective": optional_float(solved.fun), "nodes": getattr(solved, "mip_node_count", None),
        }
    if config.solver != "gurobi":
        raise ValueError("Solver phải là highs hoặc gurobi.")
    try:
        import gurobipy as gp
    except ImportError as exc:
        raise ValueError("Cần cài gurobipy và cấu hình giấy phép để dùng Gurobi.") from exc
    with gp.Model("optinet") as solver:
        solver.Params.OutputFlag = int(config.log)
        solver.Params.TimeLimit = config.time_limit
        solver.Params.MIPGap = config.mip_gap
        x = solver.addMVar(len(model.cost), vtype=gp.GRB.BINARY, obj=model.cost)
        for bounds, relation in [(model.low, ">"), (model.high, "<")]:
            mask = np.isfinite(bounds)
            if mask.any():
                solver.addMConstr(matrix.tocsr()[mask], x, relation, np.asarray(bounds)[mask])
        solver.optimize()
        names = {gp.GRB.OPTIMAL: "optimal", gp.GRB.TIME_LIMIT: "timeout", gp.GRB.INFEASIBLE: "infeasible",
                 gp.GRB.UNBOUNDED: "unbounded", gp.GRB.INTERRUPTED: "cancelled"}
        status = names.get(solver.Status, "error")
        return x.X if solver.SolCount else None, status, {
            "termination": status, "best_bound": optional_float(solver.ObjBound),
            "mip_gap": optional_float(solver.MIPGap) if solver.SolCount else None,
            "incumbent_objective": optional_float(solver.ObjVal) if solver.SolCount else None,
            "nodes": int(solver.NodeCount),
        }


def solve(initial, budget=Budget(strict=35), config=MILPConfig(), seed=None, progress=None, cancelled=None):
    started = perf_counter()
    mode = "strict" if config.strict else "final_state_bound"
    if not validate_all(initial).is_feasible:
        raise ValueError("S0 không khả thi.")
    if not config.time_limit > 0 or not 0 <= config.mip_gap < 1 or min(config.ip_k, config.optical_k) < 1:
        raise ValueError("Cấu hình MILP ngoài miền hợp lệ.")
    model, demand_vars, z_vars, existing = build_model(initial, budget, config)
    if not model.cost:
        return Result("milp", initial, "optimal", perf_counter()-started, mode,
                      solver={"name": config.solver, "best_bound": 0, "mip_gap": 0, "incumbent_objective": 0})
    if progress:
        progress({"progress": 0.25, "phase": "solver", "variables": len(model.cost), "constraints": len(model.low)})
    if cancelled and cancelled():
        return Result("milp", initial, "cancelled", perf_counter()-started, mode)
    vector, status, info = run_solver(model, config)
    info.update(name=config.solver, variables=len(model.cost), constraints=len(model.low),
                scope="candidate_ip_and_optical_paths", solver_status=status)
    if status == "optimal" and info["mip_gap"] is not None and info["mip_gap"] > 1e-8:
        status = "gap_limit_feasible"
    state = None
    events = ()
    if vector is not None:
        routes = tuple(max(group, key=lambda pair: vector[pair[1]])[0] for group in demand_vars)
        lightpaths = tuple(existing.get(key) or Lightpath(*key) for key, i in z_vars.items() if vector[i] >= .5)
        state = replace(initial, routes=routes, lightpaths=lightpaths)
        if not validate_all(state, initial, budget, strict=config.strict).is_feasible:
            raise RuntimeError("Nghiệm solver không qua kiểm tra độc lập.")
        if config.strict:
            transition = strict_transition(initial, state, budget)
            if not transition.accepted:
                raise RuntimeError("Nghiệm MILP không qua kiểm tra MBB.")
            events = transition.events
            info["transition_verified"] = True
        else:
            info["transition_verified"] = False
        if status == "timeout":
            status = "timeout_feasible"
    elif status == "timeout":
        status = "timeout_no_incumbent"
    if cancelled and cancelled():
        status = "cancelled"
    return Result("milp", state, status, perf_counter()-started, mode, events, solver=info)
