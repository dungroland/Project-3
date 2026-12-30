from dataclasses import replace

import pytest

from app.metrics.network import event_views, metrics, spectrum
from app.simulation.constraints import Budget, budget_usage, validate_all, validate_mbb_transition
from app.simulation.initializer import AllocationError, initialize
from app.simulation.lightpath import Lightpath
from app.simulation.mbb import strict_transition
from app.simulation.network_state import required
from app.simulation.repair import finish_grace, reroute
from app.simulation.traffic import Demand, generate_demands, import_demands, traffic_at, traffic_matrix
from app.simulation.wavelength import available, first_fit, fragmentation, occupancy


@pytest.mark.parametrize("factor,count", [(1.0,2),(.8,3)])
def test_capacity_rounding(triangle, factor, count):
    topology = replace(triangle, utilization_factor=factor)
    s = initialize(topology,(Demand("D","A","B",150),),17)
    assert required(150,topology.effective_capacity) == count
    assert len(s.lightpaths) == count
    assert validate_all(s).is_feasible


def test_collision_and_reuse(initial_chain):
    assert validate_all(initial_chain).is_feasible
    collision = Lightpath(("A","C"),("A","B","C"),1)
    trial = replace(initial_chain,lightpaths=initial_chain.lightpaths+(collision,))
    issues=validate_all(trial).violations
    assert sum(v.constraint=="wavelength_conflict" for v in issues)==2


def test_no_continuous_slot(initial_chain):
    topology = replace(initial_chain.topology,fibers=tuple(replace(f,wavelengths=2) for f in initial_chain.topology.fibers))
    slots = occupancy((initial_chain.lightpaths[0],replace(initial_chain.lightpaths[1],wavelength=2)))
    assert available(topology,("A","B"),slots)=={2}
    assert available(topology,("B","C"),slots)=={1}
    assert first_fit(topology,("A","C"),(("A","B","C"),),slots) is None


def test_capacity_deficit_and_cycles(initial_chain):
    missing=replace(initial_chain,lightpaths=())
    assert any(v.constraint=="capacity" and v.magnitude==55 for v in validate_all(missing).violations)
    loop=replace(initial_chain,routes=(("A","C","A","B","C"),))
    assert any(v.constraint=="routing_cycle" for v in validate_all(loop).violations)


def test_strict_log_and_replay(initial_chain):
    new=replace(initial_chain,routes=(("A","C"),),lightpaths=(Lightpath(("A","C"),("A","C"),1),))
    transition = strict_transition(initial_chain,new,Budget(strict=3))
    assert transition.accepted
    frames=event_views(transition.events,initial_chain)
    labels=[e["kind"] for e in frames]
    assert labels.index("new_lightpath_ready") < labels.index("traffic_migrated") < labels.index("old_lightpath_released")
    assert frames[-1]["state"]["hash"]==new.digest
    assert [e["sequence"] for e in frames]==list(range(1,len(frames)+1))
    assert all(e["state"]["metrics"]["is_feasible"] for e in frames)
    assert frames[labels.index("traffic_migrated")]["state"]["metrics"]["lightpath_count"]==3


def test_mbb_cannot_reuse_slots_before_break(exhausted):
    invalid=replace(exhausted,routes=(("A","C"),),lightpaths=(Lightpath(("A","C"),("A","B","C"),1),))
    assert validate_all(invalid).is_feasible
    assert tuple(validate_mbb_transition(exhausted,invalid))
    strict=strict_transition(exhausted,invalid)
    seq=reroute(exhausted,exhausted,0,("A","C"))
    for transition in (strict,seq):
        assert not transition.accepted and transition.state is exhausted
        assert transition.events[-1].kind=="rollback_triggered"
        assert transition.state.digest==exhausted.digest


def test_budget_from_s0(initial_chain):
    new=replace(initial_chain,routes=(("A","C"),),lightpaths=(Lightpath(("A","C"),("A","C"),1),))
    assert budget_usage(initial_chain,new)==dict(strict=3,connectivity=3,capacity=1,optical=2,changed_links=3)
    assert not strict_transition(initial_chain,new,Budget(strict=2)).accepted
    assert not validate_all(new,initial_chain,Budget(optical_fraction=.5)).is_feasible


def test_grace_reuse_and_release(initial_chain):
    change=reroute(initial_chain,initial_chain,0,("A","C"),grace=2)
    assert change.accepted
    assert len(change.state.lightpaths)==3
    assert [lp.release_at for lp in change.state.lightpaths].count(3)==2
    reused=reroute(change.state,initial_chain,0,("A","B","C"),grace=2)
    assert reused.accepted
    assert all(lp.release_at is None for lp in reused.state.lightpaths if lp.ip_link!=("A","C"))
    assert any(e.kind=="grace_period_cancelled" for e in reused.events)
    done=finish_grace(change.state,initial_chain,grace=2)
    assert done.accepted and len(done.state.lightpaths)==1 and done.state.step==3


def test_deterministic_initialization_and_traffic(triangle):
    ds=generate_demands(triangle,8,88,10,18)
    assert ds==generate_demands(triangle,8,88,10,18)
    assert traffic_at(ds,2)[0].bandwidth==2*ds[0].bandwidth
    assert sum(sum(row.values()) for row in traffic_matrix(ds).values())==pytest.approx(sum(d.bandwidth for d in ds))
    assert initialize(triangle,ds,88).digest==initialize(triangle,ds,88).digest
    explicit=import_demands("id,source,destination,bandwidth\nD,A,B,150","csv")
    assert explicit==(Demand("D","A","B",150.0),)
    with pytest.raises(AllocationError):
        initialize(triangle,(Demand("X","A","C",1000),),seed=17,attempts=3)


def test_metric_fiber_direction_and_frag(initial_chain):
    rows=spectrum(initial_chain)
    outcome=metrics(initial_chain)
    assert outcome["total_slots"]==16
    assert outcome["used_slots"]==sum(len(r["occupied"]) for r in rows)==2
    assert outcome["network_load_percent"]==12.5
    assert fragmentation([1,3,4,7])==.5
    assert fragmentation([])==1
