from collections import defaultdict
from dataclasses import replace

from .constraints import Budget, validate_all, validate_mbb_transition
from .mbb import Event, Transition, rejected
from .network_state import loads, required
from .routing import optical_candidates
from .wavelength import SlotOverlay, first_fit, state_occupancy


def repair_state(old, initial, routes, budget=Budget(), grace=2, optical_k=4, demand_id=None,
                 optical_pool=None, record=True):
    events = []
    def emit(kind, state, lightpath_id=None):
        if record:
            events.append(Event(kind, state, lightpath_id=lightpath_id, demand_id=demand_id))

    emit("reconfiguration_started", old)
    if demand_id is not None:
        emit("candidate_route_selected", old)
    step = old.step + 1
    moved = replace(old, routes=routes, step=step)
    needed = {link: required(load, old.topology.effective_capacity) for link, load in loads(moved).items()}
    per_link = defaultdict(list)
    for lp in old.lightpaths:
        per_link[lp.ip_link].append(lp)
    slots = SlotOverlay(state_occupancy(old))
    frame = replace(old, step=step)
    for link, count in sorted(needed.items()):
        for _ in range(max(0, count - len(per_link[link]))):
            emit("lightpath_provisioning", frame)
            paths = optical_candidates(old.topology, link, optical_k) if optical_pool is None else optical_pool[link]
            lp = first_fit(old.topology, link, paths, slots, step)
            if lp is None:
                return rejected(old, events, f"Hết bước sóng liên tục cho {link[0]} → {link[1]}.")
            per_link[link].append(lp)
            frame = replace(frame, lightpaths=(*frame.lightpaths, lp))
            emit("wavelength_allocated", frame, lp.id)
            emit("new_lightpath_ready", frame, lp.id)
    frame = replace(frame, routes=routes)
    if routes != old.routes:
        emit("traffic_migrated", frame)
    for link, paths in sorted(per_link.items()):
        priority = sorted(paths, key=lambda lp: (lp.release_at is not None, -(lp.release_at or 0), lp.key))
        kept = {lp.key for lp in priority[:needed.get(link, 0)]}
        for lp in priority:
            updated = lp
            if lp.key in kept:
                updated = replace(lp, release_at=None)
            elif lp.release_at is None:
                updated = replace(lp, release_at=step + grace)
            if updated != lp:
                frame = replace(frame, lightpaths=tuple(updated if p.key == lp.key else p for p in frame.lightpaths))
                emit("grace_period_cancelled" if updated.release_at is None else "grace_period_started",
                     frame, lp.id)
            if updated.release_at is not None and updated.release_at <= step:
                frame = replace(frame, lightpaths=tuple(p for p in frame.lightpaths if p.key != lp.key))
                emit("old_lightpath_released", frame, lp.id)
    transition_issues = tuple(validate_mbb_transition(old, frame))
    validation = validate_all(frame, initial, budget)
    if transition_issues or not validation.is_feasible:
        return rejected(old, events, (transition_issues + validation.violations)[0].message)
    emit("validation_passed", frame)
    emit("reconfiguration_committed", frame)
    return Transition(True, frame, tuple(events))


def reroute(old, initial, index, path, **options):
    routes = old.routes[:index] + (path,) + old.routes[index+1:]
    return repair_state(old, initial, routes, demand_id=old.demands[index].id, **options)


def finish_grace(old, initial, **options):
    state = old
    events = []
    while any(lp.release_at is not None for lp in state.lightpaths):
        transition = repair_state(state, initial, state.routes, **options)
        events.extend(transition.events)
        if not transition.accepted:
            return Transition(False, state, tuple(events), transition.reason)
        state = transition.state
    return Transition(True, state, tuple(events))
