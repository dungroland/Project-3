from dataclasses import dataclass, field, replace
from datetime import datetime, timezone

from .constraints import Budget, validate_all
from .network_state import NetworkState, lightpath_changes
from .wavelength import occupancy


@dataclass(frozen=True)
class Event:
    kind: str
    state: NetworkState
    detail: str = ""
    lightpath_id: str | None = None
    demand_id: str | None = None
    conflicts: tuple[tuple[str, int], ...] = ()
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass(frozen=True)
class Transition:
    accepted: bool
    state: NetworkState
    events: tuple[Event, ...]
    reason: str = ""


def rejected(old, events, reason):
    return Transition(False, old, (*events, Event("rollback_triggered", old, reason)), reason)


def strict_transition(old, target, budget=Budget()):
    events = [Event("reconfiguration_started", old)]
    if old.routes != target.routes:
        changed = [d.id for d, a, b in zip(old.demands, old.routes, target.routes) if a != b]
        events.append(Event("candidate_route_selected", old, ", ".join(changed)))
    validation = validate_all(target, old, budget, strict=True)
    if not validation.is_feasible:
        issue = validation.violations[0]
        detail = f"{issue.location} · {issue.message}"
        added, _ = lightpath_changes(old, target)
        combined = occupancy((*old.lightpaths, *added))
        conflicts = tuple((old.topology.fiber_map[edge].id, slot) for edge, entries in combined.items()
                          if edge in old.topology.fiber_map
                          for slot, users in entries.items() if len(users) > 1 and type(slot) is int)
        if conflicts:
            events.append(Event("conflict_preview", old, detail, conflicts=conflicts))
        return rejected(old, events, detail)
    added, removed = lightpath_changes(old, target)
    frame = old
    for lp in added:
        events.append(Event("lightpath_provisioning", frame, lightpath_id=lp.id))
        frame = replace(frame, lightpaths=(*frame.lightpaths, lp))
        events.extend([Event("wavelength_allocated", frame, lightpath_id=lp.id),
                       Event("new_lightpath_ready", frame, lightpath_id=lp.id)])
    frame = replace(frame, routes=target.routes)
    events.append(Event("traffic_migrated", frame))
    for lp in removed:
        frame = replace(frame, lightpaths=tuple(p for p in frame.lightpaths if p.key != lp.key))
        events.append(Event("old_lightpath_released", frame, lightpath_id=lp.id))
    events.extend([Event("validation_passed", target), Event("reconfiguration_committed", target)])
    return Transition(True, target, tuple(events))
