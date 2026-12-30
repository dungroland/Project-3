from dataclasses import dataclass, replace
import math

from .network_state import EPS, installed, lightpath_changes, loads
from .topology import edges
from .wavelength import occupancy, state_occupancy


@dataclass(frozen=True)
class Violation:
    constraint: str
    magnitude: float
    location: str
    message: str
    severity: str = "error"


@dataclass(frozen=True)
class Validation:
    is_feasible: bool
    violations: tuple[Violation, ...]


@dataclass(frozen=True)
class Budget:
    strict: int | None = None
    connectivity: int | None = None
    capacity: int | None = None
    optical: int | None = None
    changed_links: int | None = None
    optical_fraction: float | None = None

    def limits(self, initial):
        optical = self.optical
        if self.optical_fraction is not None:
            fractional = math.floor(len(initial.lightpaths) * self.optical_fraction)
            optical = fractional if optical is None else min(optical, fractional)
        return {"strict": self.strict, "connectivity": self.connectivity, "capacity": self.capacity,
                "optical": optical, "changed_links": self.changed_links}


def budget_usage(initial, state):
    base, current = installed(initial), installed(state)
    adds, removes = lightpath_changes(initial, state)
    diffs = [abs(base[link] - current[link]) for link in initial.topology.ip_links]
    active = lambda counts: {tuple(sorted(link)) for link, n in counts.items() if n}
    return {
        "strict": len(adds) + len(removes),
        "connectivity": len(active(base) ^ active(current)),
        "capacity": max(diffs, default=0),
        "optical": len(removes),
        "changed_links": sum(diff > 0 for diff in diffs),
    }


def validate_flow_conservation(state):
    if len(state.routes) != len(state.demands):
        yield Violation("flow", abs(len(state.routes) - len(state.demands)), "demands", "Thiếu hoặc thừa tuyến IP.")
    if len({d.id for d in state.demands}) != len(state.demands):
        yield Violation("flow", 1, "demands", "ID demand bị trùng.")
    graph = state.topology.ip_graph
    for demand, path in zip(state.demands, state.routes):
        if len(path) < 2 or path[0] != demand.source or path[-1] != demand.destination:
            yield Violation("flow", 1, demand.id, "Tuyến IP không nối đúng nguồn và đích.")
        for u, v in edges(path):
            if not graph.has_edge(u, v):
                yield Violation("flow", 1, demand.id, f"Thiếu cung IP {u} → {v}.")


def validate_single_path(state):
    for demand, path in zip(state.demands, state.routes):
        if len(set(path[:-1])) != len(path[:-1]):
            yield Violation("single_path", 1, demand.id, "Tuyến có router với nhiều lượt đi ra.")


def validate_no_routing_cycle(state):
    for demand, path in zip(state.demands, state.routes):
        if len(set(path)) != len(path):
            yield Violation("routing_cycle", len(path) - len(set(path)), demand.id, "Tuyến IP chứa chu trình.")


def validate_ip_capacity(state):
    counts = installed(state)
    for link, load in loads(state).items():
        deficit = load - counts[link] * state.topology.effective_capacity
        if deficit > EPS:
            yield Violation("capacity", deficit, " → ".join(link), "Lưu lượng vượt dung lượng IP (Gbps).")


def _static_cache(topology):
    # Kết quả kiểm tra tĩnh của một lightpath chỉ phụ thuộc topology và chính lightpath đó, nên được
    # nhớ trên đối tượng topology (dataclass frozen: ghi thẳng vào __dict__, không ảnh hưởng eq/hash).
    cache = topology.__dict__.get("_lightpath_checks")
    if cache is None:
        cache = topology.__dict__["_lightpath_checks"] = {}
    return cache


def _lightpath_checks(topology, lp, cache):
    key = (lp.key, type(lp.wavelength))
    result = cache.get(key)
    if result is None:
        path = lp.optical_path
        mapping = topology.mapping
        inconsistent = (lp.ip_link not in topology.__dict__.setdefault("_known_links", set(topology.ip_links))
                        or len(path) < 2 or len(path) != len(set(path))
                        or path[0] != mapping.get(lp.ip_link[0]) or path[-1] != mapping.get(lp.ip_link[1])
                        or any(edge not in topology.fiber_map for edge in edges(path)))
        discontinuous = type(lp.wavelength) is not int or not 1 <= lp.wavelength or any(
            lp.wavelength > topology.fiber_map[e].wavelengths
            for e in edges(path) if e in topology.fiber_map
        )
        result = cache[key] = (inconsistent, discontinuous)
    return result


def validate_lightpath_consistency(state):
    topology = state.topology
    cache = _static_cache(topology)
    seen = set()
    for lp in state.lightpaths:
        if _lightpath_checks(topology, lp, cache)[0] or lp.key in seen:
            yield Violation("consistency", 1, lp.id, "Sai tuyến quang, ánh xạ IP–quang hoặc định danh trùng.")
        seen.add(lp.key)


def validate_wavelength_continuity(state):
    topology = state.topology
    cache = _static_cache(topology)
    for lp in state.lightpaths:
        if _lightpath_checks(topology, lp, cache)[1]:
            yield Violation("wavelength_continuity", 1, lp.id, "Chỉ số bước sóng không dùng được trên toàn tuyến.")


def validate_wavelength_conflict(state, slots=None):
    for fiber, entries in (occupancy(state.lightpaths) if slots is None else slots).items():
        for wavelength, paths in entries.items():
            if len(paths) > 1:
                yield Violation("wavelength_conflict", len(paths) - 1, f"{fiber} λ{wavelength}",
                                "Nhiều lightpath dùng cùng bước sóng trên một cung sợi.")


def validate_fiber_capacity(state, slots=None):
    for fiber, entries in (occupancy(state.lightpaths) if slots is None else slots).items():
        if fiber not in state.topology.fiber_map:
            continue
        count = sum(map(len, entries.values()))
        deficit = count - state.topology.fiber_map[fiber].wavelengths
        if deficit > 0:
            yield Violation("fiber_capacity", deficit, str(fiber), "Số lightpath vượt số bước sóng trên cung sợi.")


def validate_reconfiguration_budget(initial, state, budget):
    usage = budget_usage(initial, state)
    for key, limit in budget.limits(initial).items():
        if limit is not None and usage[key] > limit:
            yield Violation("budget", usage[key] - limit, key, "Vượt ngân sách tái cấu hình so với S0.")


def validate_mbb_transition(old, new):
    if old.topology != new.topology or old.demands != new.demands:
        yield Violation("mbb", 1, "topology", "MBB yêu cầu cùng topology và tập demand.")
        return
    additions, _ = lightpath_changes(old, new)
    temporary = old.lightpaths + additions
    for phase, state in (("trước chuyển tải", old), ("sau chuyển tải", new)):
        frame = replace(state, lightpaths=temporary)
        for issue in validate_all(frame).violations:
            yield Violation("mbb", issue.magnitude, issue.location, f"{phase}: {issue.message}")


def validate_all(state, initial=None, budget=None, strict=False):
    slots = state_occupancy(state)
    violations = tuple(v for check in (
        validate_flow_conservation, validate_single_path, validate_no_routing_cycle, validate_ip_capacity,
        validate_lightpath_consistency, validate_wavelength_continuity,
    ) for v in check(state)) + tuple(validate_wavelength_conflict(state, slots)) + tuple(validate_fiber_capacity(state, slots))
    if initial is not None and budget is not None:
        violations += tuple(validate_reconfiguration_budget(initial, state, budget))
    if initial is not None and strict:
        violations += tuple(validate_mbb_transition(initial, state))
    return Validation(not violations, violations)
