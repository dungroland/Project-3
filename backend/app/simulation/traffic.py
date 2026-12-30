import csv
import io
import json
import random
from dataclasses import dataclass, replace
from math import isfinite

import networkx as nx


@dataclass(frozen=True)
class Demand:
    id: str
    source: str
    destination: str
    bandwidth: float

    def __post_init__(self):
        if not self.id or self.source == self.destination or not isfinite(self.bandwidth) or self.bandwidth <= 0:
            raise ValueError(f"Demand không hợp lệ: {self.id}.")


def generate_demands(topology, count, seed, low=10, high=100):
    if count < 0 or not 0 < low <= high or not isfinite(high):
        raise ValueError("Số demand hoặc khoảng băng thông không hợp lệ.")
    pairs = [(u, v) for u in topology.ip_graph for v in sorted(nx.descendants(topology.ip_graph, u))]
    if count and not pairs:
        raise ValueError("Không có cặp router kết nối.")
    rng = random.Random(seed)
    return tuple(Demand(f"D{i+1:03}", *rng.choice(pairs), round(rng.uniform(low, high), 3)) for i in range(count))


def import_demands(data, fmt):
    if fmt not in ("csv", "json"):
        raise ValueError("Định dạng demand phải là CSV hoặc JSON.")
    rows = csv.DictReader(io.StringIO(data.removeprefix("\ufeff"))) if fmt == "csv" else json.loads(data)
    if fmt == "json" and not isinstance(rows, list):
        raise ValueError("JSON phải là một danh sách demand.")
    demands = tuple(Demand(row["id"], row["source"], row["destination"], float(row["bandwidth"])) for row in rows)
    if len(demands) != len({d.id for d in demands}):
        raise ValueError("ID demand bị trùng.")
    return demands


def traffic_matrix(demands):
    matrix = {}
    for demand in demands:
        row = matrix.setdefault(demand.source, {})
        row[demand.destination] = row.get(demand.destination, 0) + demand.bandwidth
    return matrix


def traffic_at(demands, factor=1.0, spike_router=None, spike_factor=1.0):
    return tuple(replace(d, bandwidth=d.bandwidth * factor * (
        spike_factor if spike_router in (d.source, d.destination) else 1
    )) for d in demands)
