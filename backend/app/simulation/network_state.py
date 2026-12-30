from collections import Counter
from dataclasses import asdict, dataclass
import hashlib
import json
import math

from .lightpath import Lightpath
from .topology import Path, Topology, edges
from .traffic import Demand

EPS = 1e-9


@dataclass(frozen=True)
class NetworkState:
    topology: Topology
    demands: tuple[Demand, ...]
    routes: tuple[Path, ...]
    lightpaths: tuple[Lightpath, ...]
    seed: int = 0
    step: int = 0

    @property
    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    @classmethod
    def from_dict(cls, data):
        return cls(
            Topology.from_dict(data["topology"]),
            tuple(Demand(**d) for d in data["demands"]),
            tuple(map(tuple, data["routes"])),
            tuple(Lightpath.from_dict(lp) for lp in data["lightpaths"]),
            data.get("seed", 0),
            data.get("step", 0),
        )


def loads(state):
    result = Counter()
    for demand, path in zip(state.demands, state.routes):
        for edge in edges(path):
            result[edge] += demand.bandwidth
    return result


def installed(state):
    return Counter(lp.ip_link for lp in state.lightpaths)


def required(load, capacity):
    return max(1, math.ceil(load / capacity - EPS)) if load > 0 else 0


def lightpath_changes(initial, state):
    before = {lp.key: lp for lp in initial.lightpaths}
    after = {lp.key: lp for lp in state.lightpaths}
    return tuple(after[k] for k in sorted(after.keys() - before.keys())), tuple(
        before[k] for k in sorted(before.keys() - after.keys())
    )
