from itertools import islice

import networkx as nx


def candidate_paths(graph, source, target, k, weight=None):
    if k < 1 or source == target:
        return ()
    try:
        return tuple(map(tuple, islice(nx.shortest_simple_paths(graph, source, target, weight=weight), k)))
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return ()


def ip_candidates(topology, demand, k, weight=None):
    return candidate_paths(topology.ip_graph, demand.source, demand.destination, k, weight)


def optical_candidates(topology, link, k):
    u, v = link
    return candidate_paths(topology.optical_graph, topology.mapping[u], topology.mapping[v], k, "weight")
