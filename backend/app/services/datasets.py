from dataclasses import asdict, replace
from pathlib import Path
import json
import math
import random

from app.simulation.topology import Fiber, OpticalNode, Router, Topology
from app.simulation.traffic import generate_demands

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"


def build_demo(wavelengths=12, factor=1):
    xy = [(-5, -2.1), (-2.4, -3.7), (1.4, -3.3), (5.0, -1.65), (4.8, 2.4),
          (1.9, 3.95), (-2, 3.55), (-5, 1.6), (0, 0.15)]
    nodes = tuple(OpticalNode(f"O{i+1:02}", x, y) for i, (x, y) in enumerate(xy))
    pairs = [(i, (i+1)%8) for i in range(8)] + [(i, 8) for i in range(0, 8, 2)] + [(1, 8), (5, 8)]
    routers = tuple(Router(f"R{i+1:02}", nodes[j].id) for i, j in enumerate([0, 1, 3, 4, 5, 7, 8]))
    ip = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (0, 6), (2, 6), (4, 6), (1, 6), (3, 6)]
    return build("demo", "Mạng thực nghiệm 09", nodes, routers, pairs, ip, wavelengths, factor, 0)


def build(label, name, nodes, routers, physical, logical, wavelengths, factor, seed):
    arcs = [(a, b) for u, v in physical for a, b in [(u, v), (v, u)]]
    fibers = tuple(Fiber(f"F{i+1:03}", nodes[u].id, nodes[v].id,
                         round(math.hypot(nodes[u].x - nodes[v].x, nodes[u].y - nodes[v].y) * 30 + 15, 2),
                         wavelengths) for i, (u, v) in enumerate(arcs))
    links = tuple((routers[a].id, routers[b].id) for u, v in logical for a, b in [(u, v), (v, u)])
    return Topology(label, name, nodes, routers, fibers, links, 80, factor, seed)


def reconstructed(label):
    n, f, r, e, w, factor, seed = (10, 14, 6, 8, 70, 1.0, 17) if label == "paper_sa" else (
        40, 80, 20, 50, 70, 0.8, 41)
    rng = random.Random(seed)
    def pairs(size, count):
        ring = {tuple(sorted((i, (i+1)%size))) for i in range(size)}
        chords = [(u, v) for u in range(size) for v in range(u+1, size) if (u, v) not in ring]
        return sorted(ring | set(rng.sample(chords, count-size)))
    nodes = tuple(OpticalNode(f"O{i+1:02}", round(5*math.cos(2*math.pi*i/n), 5),
                              round(5*math.sin(2*math.pi*i/n), 5)) for i in range(n))
    routers = tuple(Router(f"R{i+1:02}", nodes[i*n//r].id) for i in range(r))
    return build(label, "Topology tái dựng " + label.removeprefix("paper_").upper(), nodes, routers,
                 pairs(n, f), pairs(r, e), w, factor, seed)


def builtin_topologies():
    return (build_demo(), reconstructed("paper_sa"), reconstructed("paper_drl"))


def write_datasets():
    from app.simulation.traffic import Demand
    presets = {
        "normal": (12, 18, 2026, 10, 75),
        "high": (12, 26, 23, 40, 96),
        "congested": (12, 20, 41, 65, 100),
        "exhaustion": (1, 28, 21, 70, 100),
        "fragmentation": (6, 20, 878, 10, 65),
        "restricted": (12, 12, 44, 20, 65),
        "rollback": (1, 18, 13, 70, 100),
    }
    for topology in builtin_topologies():
        save_json(DATA / "topologies" / f"{topology.id}.json", asdict(topology))
    for name, (w, count, seed, low, high) in presets.items():
        topology = replace(build_demo(w), id=name)
        demands = generate_demands(topology, count, seed, low, high)
        if name == "congested":
            demands = tuple(Demand(d.id, "R01", "R02", d.bandwidth) if i < 6 else d
                            for i, d in enumerate(demands))
        save_json(DATA / "demo" / f"{name}.json", {
            "seed": seed, "topology": asdict(topology), "demands": [asdict(d) for d in demands],
            "budget": {"strict": 0 if name == "restricted" else 35},
        })
    save_json(DATA / "traffic" / "demo.json", {"seed": 2026, "demands": [
        asdict(d) for d in generate_demands(build_demo(), 18, 2026, 10, 75)]})


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
