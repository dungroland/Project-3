GROUPS = {
    "flow": {"flow", "single_path", "routing_cycle"},
    "capacity": {"capacity"},
    "spectrum": {"wavelength_continuity", "wavelength_conflict", "fiber_capacity"},
    "consistency": {"consistency"},
    "non_disruptive": {"budget", "mbb"},
}
DEFAULT = {"flow": 20, "capacity": 0.15, "spectrum": 25, "consistency": 20, "non_disruptive": 20}


def component(violations, group):
    return sum(issue.magnitude for issue in violations if issue.constraint in GROUPS[group])


def p_flow(issues):
    return component(issues, "flow")


def p_capacity(issues):
    return component(issues, "capacity")


def p_spectrum(issues):
    return component(issues, "spectrum")


def p_consistency(issues):
    return component(issues, "consistency")


def p_non_disruptive(issues):
    return component(issues, "non_disruptive")


def penalties(issues, coefficients):
    measures = (p_flow, p_capacity, p_spectrum, p_consistency, p_non_disruptive)
    return {group: measure(issues) * coefficients[group] for group, measure in zip(GROUPS, measures)}
