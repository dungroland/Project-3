from dataclasses import dataclass
import math

import networkx as nx

from app.simulation.constraints import budget_usage
from app.simulation.network_state import installed, loads, lightpath_changes
from app.simulation.repair import reroute
from app.simulation.routing import candidate_paths
from app.simulation.topology import edges
from app.simulation.wavelength import fragmentation, occupancy, state_occupancy


@dataclass(frozen=True)
class Candidate:
    path: tuple[str, ...]
    features: tuple[float, ...]
    feasible: bool


def utilization(topology, slots):
    return {fiber.edge: len(slots.get(fiber.edge, {})) / fiber.wavelengths for fiber in topology.fibers}


def fragmentation_by_fiber(topology, slots):
    return {fiber.edge: fragmentation(set(range(1, fiber.wavelengths + 1)) - slots.get(fiber.edge, {}).keys())
            for fiber in topology.fibers}


def max_budget_ratio(initial, state, budget, keys=("connectivity", "capacity", "optical")):
    limits = budget.limits(initial)
    usage = budget_usage(initial, state)
    return min(1.0, max((usage[key] / max(limits[key], 1) for key in keys if limits[key] is not None), default=0))


def dynamic_ip_weights(state):
    slots = state_occupancy(state)
    usage = utilization(state.topology, slots)
    frag = fragmentation_by_fiber(state.topology, slots)
    weights = {f.edge: f.length * (1 + usage[f.edge] + frag[f.edge]) for f in state.topology.fibers}
    distances = {u: nx.single_source_dijkstra_path_length(state.topology.optical_graph, optical,
                 weight=lambda a, b, _: weights[a, b]) for u, optical in state.topology.mapping.items()}
    return {(u, v): distances[u].get(state.topology.mapping[v], math.inf) for u, v in state.topology.ip_links}


def generate_candidates(state, initial, config, budget, optical_pool):
    topology = state.topology
    if config.dynamic:
        weights = dynamic_ip_weights(state)
    else:
        weights = {e: 1.0 for e in topology.ip_links}
    weighted = topology.ip_graph.edge_subgraph(link for link, value in weights.items() if math.isfinite(value))
    diameter_scale = max(1, len(topology.routers)-1)
    weight_scale = max(1.0, 3 * sum(f.length for f in topology.fibers))
    count_scale = max(1, len(initial.lightpaths))
    result = []
    for i, demand in enumerate(state.demands):
        group = []
        for path in candidate_paths(weighted, demand.source, demand.destination, config.pool, weight=lambda u, v, data: weights[u, v]):
            path_edges = tuple(edges(path))
            if any(not weighted.has_edge(*e) for e in path_edges):
                continue
            transition = reroute(state, initial, i, path, budget=budget, grace=config.grace,
                                 optical_pool=optical_pool, record=False)
            candidate = transition.state
            added, removed = lightpath_changes(state, candidate)
            in_use = installed(candidate)
            traffic = loads(candidate)
            link_use = [traffic[e] / max(topology.effective_capacity * in_use[e], 1) for e in path_edges]
            affected = set(path_edges) | set(edges(state.routes[i]))
            fibers = {edge for lp in (*state.lightpaths, *candidate.lightpaths)
                      if lp.ip_link in affected for edge in edges(lp.optical_path)}
            # Chỉ cần tỉ lệ dùng và độ phân mảnh trên các sợi bị ảnh hưởng (giá trị giống hệt bản tính toàn mạng).
            slots = state_occupancy(candidate)
            fiber_map = topology.fiber_map
            use = {e: len(slots.get(e, {})) / fiber_map[e].wavelengths for e in fibers}
            frag = {e: fragmentation(set(range(1, fiber_map[e].wavelengths + 1)) - slots.get(e, {}).keys())
                    for e in fibers}
            delta = len(added) - len(removed)
            features = (1, len(path_edges) / diameter_scale, sum(weights[e] for e in path_edges) / weight_scale,
                        min(1, len(added) / count_scale), min(1, len(removed) / count_scale),
                        max(-1, min(1, delta / count_scale)), max(link_use, default=0),
                        sum(link_use) / max(1, len(link_use)), max((use[e] for e in fibers), default=0),
                        sum(frag[e] for e in fibers) / max(1, len(fibers)), float(transition.accepted),
                        max_budget_ratio(initial, candidate, budget,
                                         ("strict", "connectivity", "capacity", "optical", "changed_links")))
            group.append((not transition.accepted, delta, features[2], path,
                          Candidate(path, features, transition.accepted)))
        group.sort(key=lambda item: item[:4])
        result.append(tuple(row[-1] for row in group[:config.k]))
    return tuple(result)
