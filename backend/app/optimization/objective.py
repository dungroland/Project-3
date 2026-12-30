from dataclasses import dataclass, field

from app.simulation.mbb import Event
from app.simulation.network_state import NetworkState


def objective(state, transponder_cost=1.0):
    return len(state.lightpaths) * transponder_cost


@dataclass
class Result:
    algorithm: str
    state: NetworkState | None
    status: str
    runtime: float
    mode: str
    events: tuple[Event, ...] = ()
    history: list[dict] = field(default_factory=list)
    solver: dict = field(default_factory=dict)
