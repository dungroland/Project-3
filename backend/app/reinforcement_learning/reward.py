STEP_COST = 0.01
INVALID_REWARD = -0.25


def reward(before, after, initial, valid=True, step_cost=STEP_COST):
    return 10 * (before - after) / max(initial, 1) - step_cost if valid else INVALID_REWARD
