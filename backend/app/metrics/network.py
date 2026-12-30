from dataclasses import asdict

from app.simulation.constraints import budget_usage, validate_all
from app.simulation.network_state import installed, lightpath_changes, loads
from app.simulation.topology import edges
from app.simulation.wavelength import fragmentation, occupancy


def spectrum(state):
    slots = occupancy(state.lightpaths)
    result = []
    for fiber in state.topology.fibers:
        occupied = slots.get(fiber.edge, {})
        free = sorted(set(range(1, fiber.wavelengths + 1)) - occupied.keys())
        result.append({
            **asdict(fiber), "available": free,
            "occupied": {index: [lp.id for lp in paths] for index, paths in occupied.items()},
            "utilization": len(occupied) / fiber.wavelengths, "fragmentation": fragmentation(free),
        })
    return result


def metrics(state, initial=None):
    initial = state if initial is None else initial
    links = loads(state)
    active = installed(state)
    original = len(initial.lightpaths)
    count = len(state.lightpaths)
    slots = occupancy(state.lightpaths)
    total = sum(f.wavelengths for f in state.topology.fibers)
    used = sum(len(entries) for edge, entries in slots.items() if edge in state.topology.fiber_map)
    added, removed = lightpath_changes(initial, state)
    return {
        "ip_routers": len(state.topology.routers), "optical_nodes": len(state.topology.optical_nodes),
        "ip_arcs": len(state.topology.ip_links), "fiber_arcs": len(state.topology.fibers),
        "demand_count": len(state.demands), "bandwidth": sum(d.bandwidth for d in state.demands),
        "lightpath_count": count, "resource_cost": count, "initial_lightpaths": original,
        "improvement_percent": (original - count) * 100 / original if original else None,
        "normalized_cost": count / original if original else None,
        "network_load_percent": used / total * 100 if total else 0,
        "used_slots": used, "total_slots": total,
        "ip_active_arcs": sum(load > 0 for load in links.values()),
        "peak_ip_utilization": max((load / (active[link] * state.topology.effective_capacity)
                                    for link, load in links.items() if active[link]), default=0),
        "added": len(added), "removed": len(removed), "retained": original - len(removed),
        "net_change": count - original, "budget_usage": budget_usage(initial, state),
        "is_feasible": validate_all(state).is_feasible,
    }


def view(state, initial=None):
    counts, traffic = installed(state), loads(state)
    base = state if initial is None else initial
    added, removed = lightpath_changes(base, state)
    new_ids = {lp.id for lp in added}
    return {
        **asdict(state), "hash": state.digest, "metrics": metrics(state, initial), "spectrum": spectrum(state),
        "lightpaths": [{**asdict(lp), "id": lp.id, "status": lp.status, "new": lp.id in new_ids,
                        "source": lp.optical_source, "target": lp.optical_destination,
                        "nominal_capacity": state.topology.nominal_capacity,
                        "effective_capacity": state.topology.effective_capacity} for lp in state.lightpaths],
        "removed_ids": [lp.id for lp in removed],
        "ip_status": [{
            "source": u, "target": v, "load": traffic[u, v],
            "capacity": counts[u, v] * state.topology.effective_capacity,
            "remaining": counts[u, v] * state.topology.effective_capacity - traffic[u, v],
            "lightpaths": counts[u, v],
            "demands": [d.id for d, path in zip(state.demands, state.routes) if (u, v) in edges(path)],
        } for u, v in state.topology.ip_links],
    }


def event_views(events, initial):
    return [{
        "sequence": i, "simulation_time": event.state.step, "timestamp": event.timestamp,
        "kind": event.kind, "detail": event.detail, "lightpath_id": event.lightpath_id,
        "demand_id": event.demand_id, "conflicts": event.conflicts, "state": view(event.state, initial),
    } for i, event in enumerate(events, 1)]
