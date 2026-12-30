from dataclasses import replace
import random
from time import perf_counter

from .constraints import validate_all
from .network_state import NetworkState, loads, required
from .routing import ip_candidates, optical_candidates
from .wavelength import first_fit, occupancy


class AllocationError(ValueError):
    pass


def initialize(topology, demands, seed, ip_k=5, optical_k=4, attempts=40, randomize=True):
    if min(ip_k, optical_k, attempts) < 1:
        raise ValueError("Số tuyến ứng viên và số lần thử phải dương.")
    pool = [ip_candidates(topology, d, ip_k) for d in demands]
    for demand, candidates in zip(demands, pool):
        if not candidates:
            raise AllocationError(f"Không có tuyến IP cho {demand.id}.")
    candidates = {link: optical_candidates(topology, link, optical_k) for link in topology.ip_links}
    rng = random.Random(seed)
    for attempt in range(attempts):
        chosen = tuple(rng.choice(paths) if randomize or attempt else paths[0] for paths in pool)
        state = NetworkState(topology, tuple(demands), chosen, (), seed)
        slots = occupancy(())
        result = []
        failed = False
        for link, load in sorted(loads(state).items(), key=lambda p: (-p[1], p[0])):
            paths = list(candidates[link])
            for _ in range(required(load, topology.effective_capacity)):
                if randomize or attempt:
                    rng.shuffle(paths)
                lightpath = first_fit(topology, link, paths, slots)
                if lightpath is None:
                    failed = True
                    break
                result.append(lightpath)
            if failed:
                break
        if not failed:
            result_state = replace(state, lightpaths=tuple(result))
            if validate_all(result_state).is_feasible:
                return result_state
    raise AllocationError(f"Không thể khởi tạo đầy đủ demand sau {attempts} lần thử. Kiểm tra tuyến quang và bước sóng.")
