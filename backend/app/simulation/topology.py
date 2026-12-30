from dataclasses import dataclass
from functools import cached_property
from math import isfinite

import networkx as nx

Edge = tuple[str, str]
Path = tuple[str, ...]


def edges(path: Path):
    return zip(path, path[1:])


@dataclass(frozen=True)
class OpticalNode:
    id: str
    x: float
    y: float


@dataclass(frozen=True)
class Router:
    id: str
    optical: str


@dataclass(frozen=True)
class Fiber:
    id: str
    source: str
    target: str
    length: float
    wavelengths: int

    @property
    def edge(self) -> Edge:
        return self.source, self.target


@dataclass(frozen=True)
class Topology:
    id: str
    name: str
    optical_nodes: tuple[OpticalNode, ...]
    routers: tuple[Router, ...]
    fibers: tuple[Fiber, ...]
    ip_links: tuple[Edge, ...]
    nominal_capacity: float = 80
    utilization_factor: float = 1
    topology_seed: int = 0

    def __post_init__(self):
        nodes = {n.id for n in self.optical_nodes}
        routers = {r.id for r in self.routers}
        if not self.id or not nodes or len(routers) < 2:
            raise ValueError("Topology cần ID, nút quang và ít nhất hai router.")
        if len(nodes) != len(self.optical_nodes) or len(routers) != len(self.routers):
            raise ValueError("ID router và nút quang phải duy nhất trong mỗi tầng.")
        if any(not n.id or not all(map(isfinite, (n.x, n.y))) for n in self.optical_nodes):
            raise ValueError("ID hoặc tọa độ nút quang không hợp lệ.")
        if any(not r.id or r.optical not in nodes for r in self.routers):
            raise ValueError("Ánh xạ router xuống nút quang không hợp lệ.")
        if len({f.id for f in self.fibers}) != len(self.fibers) or len(self.fiber_map) != len(self.fibers):
            raise ValueError("ID fiber và cung fiber phải duy nhất.")
        for f in self.fibers:
            if (not f.id or f.source == f.target or set(f.edge) - nodes
                    or not isfinite(f.length) or f.length <= 0
                    or type(f.wavelengths) is not int or f.wavelengths < 1):
                raise ValueError(f"Fiber không hợp lệ: {f.id}.")
        if len(set(self.ip_links)) != len(self.ip_links):
            raise ValueError("Cung IP bị trùng.")
        for link in self.ip_links:
            if len(link) != 2 or set(link) - routers or self.mapping[link[0]] == self.mapping[link[1]]:
                raise ValueError(f"Cung IP không hợp lệ: {link}.")
        if not isfinite(self.nominal_capacity) or self.nominal_capacity <= 0 or not 0 < self.utilization_factor <= 1:
            raise ValueError("Dung lượng hoặc hệ số sử dụng nằm ngoài miền hợp lệ.")

    @property
    def effective_capacity(self):
        return self.nominal_capacity * self.utilization_factor

    @cached_property
    def mapping(self):
        return {r.id: r.optical for r in self.routers}

    @cached_property
    def fiber_map(self):
        return {f.edge: f for f in self.fibers}

    @cached_property
    def ip_graph(self):
        graph = nx.DiGraph()
        graph.add_nodes_from(self.mapping)
        graph.add_edges_from(self.ip_links)
        return nx.freeze(graph)

    @cached_property
    def optical_graph(self):
        graph = nx.DiGraph()
        graph.add_nodes_from(n.id for n in self.optical_nodes)
        graph.add_weighted_edges_from((f.source, f.target, f.length) for f in self.fibers)
        return nx.freeze(graph)

    @classmethod
    def from_dict(cls, data):
        return cls(**{
            **data,
            "optical_nodes": tuple(OpticalNode(**n) for n in data["optical_nodes"]),
            "routers": tuple(Router(**r) for r in data["routers"]),
            "fibers": tuple(Fiber(**f) for f in data["fibers"]),
            "ip_links": tuple(map(tuple, data["ip_links"])),
        })
