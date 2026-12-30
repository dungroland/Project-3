from collections import defaultdict

from .lightpath import Lightpath
from .topology import edges


def occupancy(lightpaths):
    result = defaultdict(lambda: defaultdict(list))
    for lp in lightpaths:
        for fiber in edges(lp.optical_path):
            result[fiber][lp.wavelength].append(lp)
    return result


def state_occupancy(state):
    """occupancy(state.lightpaths) chỉ để đọc, nhớ trên đối tượng trạng thái (bất biến).

    Dạng dict thường (pickle được). Không được sửa kết quả; muốn thêm lightpath thì bọc bằng SlotOverlay.
    """
    cached = state.__dict__.get("_occupancy")
    if cached is None:
        cached = state.__dict__["_occupancy"] = {fiber: dict(entries)
                                                 for fiber, entries in occupancy(state.lightpaths).items()}
    return cached


class SlotOverlay:
    """Lớp ghi đè lên bảng chiếm dụng dùng chung: sao chép một cung sợi khi lần đầu bị ghi."""

    def __init__(self, base):
        self.base = base
        self.own = {}

    def get(self, edge, default=None):
        if edge in self.own:
            return self.own[edge]
        return self.base.get(edge, default)

    def __getitem__(self, edge):
        if edge not in self.own:
            inner = defaultdict(list)
            for wavelength, paths in self.base.get(edge, {}).items():
                inner[wavelength] = list(paths)
            self.own[edge] = inner
        return self.own[edge]


def available(topology, path, slots):
    free = None
    for edge in edges(path):
        fiber = topology.fiber_map.get(edge)
        if fiber is None:
            return set()
        edge_free = set(range(1, fiber.wavelengths + 1)) - slots.get(edge, {}).keys()
        free = edge_free if free is None else free & edge_free
        if not free:
            break
    return free or set()


def first_fit(topology, link, paths, slots, step=0):
    for path in paths:
        free = available(topology, path, slots)
        if free:
            lp = Lightpath(link, path, min(free), step)
            for fiber in edges(path):
                slots[fiber][lp.wavelength].append(lp)
            return lp
    return None


def fragmentation(free):
    if not free:
        return 1.0
    longest = run = 0
    last = -2
    for slot in sorted(free):
        run = run + 1 if slot == last + 1 else 1
        longest = max(longest, run)
        last = slot
    return 1 - longest / len(free)
