from dataclasses import replace
import pytest

from app.simulation.topology import Fiber, OpticalNode, Router, Topology
from app.simulation.traffic import Demand
from app.simulation.lightpath import Lightpath
from app.simulation.network_state import NetworkState


@pytest.fixture
def triangle():
    nodes = tuple(OpticalNode(i, float(x), float(y)) for i, x, y in [("A",0,0),("B",1,0),("C",2,1)])
    routers = tuple(Router(i, i) for i in "ABC")
    fibers = tuple(Fiber(f"{u}{v}", u, v, 1, 4) for u, v in [("A","B"),("B","C"),("A","C"),("C","A")])
    return Topology("triangle", "Tam giác", nodes, routers, fibers, (("A","B"),("B","C"),("A","C"),("C","A")))


@pytest.fixture
def initial_chain(triangle):
    demand = Demand("D", "A", "C", 55)
    return NetworkState(triangle, (demand,), (("A","B","C"),), (
        Lightpath(("A","B"),("A","B"),1), Lightpath(("B","C"),("B","C"),1),
    ), 17)


@pytest.fixture
def exhausted(initial_chain):
    topo = initial_chain.topology
    fibers = tuple(replace(f, wavelengths=1) for f in topo.fibers if f.edge in (("A","B"),("B","C")))
    return replace(initial_chain, topology=replace(topo, fibers=fibers))
