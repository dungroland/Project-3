import numpy as np


def build_mask(candidates, routes, d_max, k, physical=False):
    mask = np.zeros(1 + d_max * k, dtype=bool)
    mask[0] = True
    for i, group in enumerate(candidates):
        for j, candidate in enumerate(group):
            mask[1 + i * k + j] = candidate.path != routes[i] and (candidate.feasible or not physical)
    return mask
