from dataclasses import replace
from itertools import combinations

import numpy as np
import pytest

from app.optimization.milp import MILPConfig, solve as milp
from app.optimization.sa import SAConfig, solve as sa
from app.reinforcement_learning.environment import EnvConfig, OpticalNetworkEnv
from app.reinforcement_learning.inference import load_compatible, solve as infer
from app.reinforcement_learning.reward import reward
from app.reinforcement_learning.train import TrainingConfig, train
from app.simulation.constraints import Budget, validate_all
from app.simulation.lightpath import Lightpath


def test_sa_best_feasible_and_reproducible(initial_chain):
    digest=initial_chain.digest
    cfg=SAConfig(1,.01,.85,40,300,coefficients={"capacity":.4})
    first=sa(initial_chain,Budget(strict=3),cfg,seed=17)
    other=sa(initial_chain,Budget(strict=3),cfg,seed=17)
    assert first.state==other.state and first.state is not None
    assert validate_all(first.state,initial_chain,Budget(strict=3),strict=True).is_feasible
    assert len(first.state.lightpaths)<=len(initial_chain.lightpaths)
    assert initial_chain.digest==digest
    assert any(not point["candidate_feasible"] for point in first.history)


@pytest.mark.parametrize("rho",[0,2,3,8])
def test_milp_vs_brute_force(initial_chain,rho):
    old=initial_chain.lightpaths
    candidates=old+(Lightpath(("A","C"),("A","C"),1),Lightpath(("A","C"),("A","B","C"),2))
    best=100
    budget=Budget(strict=rho)
    for route in (("A","C"),("A","B","C")):
        for n in range(len(candidates)+1):
            for lp in combinations(candidates,n):
                s=replace(initial_chain,routes=(route,),lightpaths=lp)
                if validate_all(s,initial_chain,budget,strict=True).is_feasible:
                    best=min(best,n)
    digest=initial_chain.digest
    found=milp(initial_chain,budget,MILPConfig(time_limit=5))
    assert found.status=="optimal"
    assert len(found.state.lightpaths)==best
    assert found.solver["transition_verified"]
    assert initial_chain.digest==digest


def test_milp_final_only_vs_strict(exhausted):
    assert len(milp(exhausted,Budget(strict=3)).state.lightpaths)==2
    final=milp(exhausted,Budget(strict=3),MILPConfig(strict=False))
    assert len(final.state.lightpaths)==1
    assert not final.solver["transition_verified"] and not final.events


def test_milp_drl_budgets(initial_chain):
    fixed=milp(initial_chain,Budget(connectivity=0,capacity=0,optical=0,changed_links=0))
    open_=milp(initial_chain,Budget(connectivity=3,capacity=1,optical_fraction=1,changed_links=3))
    assert len(fixed.state.lightpaths)==2
    assert len(open_.state.lightpaths)==1


def test_observation_and_padding(initial_chain):
    env=OpticalNetworkEnv(initial_chain,EnvConfig(d_max=200,k=10,pool=10))
    obs,_=env.reset(seed=17)
    assert obs.shape==(25208,) and obs.dtype==np.float32 and np.isfinite(obs).all()
    assert not obs[14:1208].any()
    mask=env.action_masks()
    assert mask.shape==(2001,) and mask[0] and not mask[11:].any()
    assert mask.sum()==2
    assert env.observation_space.contains(obs)


def test_reward_stop_and_truncated(initial_chain):
    assert reward(5,3,10)==pytest.approx(1.99)
    assert reward(1,1,1,False)==-.25
    env=OpticalNetworkEnv(initial_chain,EnvConfig(d_max=3,k=2,pool=2,max_steps=1,grace=2))
    env.reset()
    action=int(np.flatnonzero(env.action_masks())[1])
    _, r, terminated, truncated, _=env.step(action)
    assert not terminated and truncated
    assert r==pytest.approx(4.99)
    assert len(env.state.lightpaths)==1
    env.reset()
    assert env.step(0)[2:4]==(True,False)


def test_structural_mask_keeps_physical_failure(exhausted):
    env=OpticalNetworkEnv(exhausted,EnvConfig(d_max=3,k=2,pool=2,max_steps=4))
    env.reset()
    action=int(np.flatnonzero(env.action_masks())[1])
    _, r, terminated, truncated, info=env.step(action)
    assert r==-.25 and not info["valid"] and not terminated and not truncated
    assert env.state.digest==exhausted.digest


def test_checkpoint_training_loading_and_mask(tmp_path, initial_chain):
    cfg=TrainingConfig(steps=16, rollout=8, batch_size=4, epochs=1, d_max=6,k=2,pool=2,
                       curriculum=((4,),(5,)), evaluation_levels=(4,), actor_width=32, critic_width=32, max_episode_steps=3)
    metadata=train(cfg,Budget(strict=35),tmp_path)
    assert metadata["total_steps"]==16
    assert (tmp_path/"training_metrics.csv").is_file()
    env=OpticalNetworkEnv(initial_chain,cfg.env_config())
    obs,_=env.reset()
    model,_=load_compatible(tmp_path/"best_model.zip",cfg.env_config())
    mask=env.action_masks()
    assert all(mask[int(model.predict(obs,deterministic=False,action_masks=mask)[0])] for _ in range(60))
    replay=infer(initial_chain,tmp_path/"best_model.zip")
    assert validate_all(replay.state).is_feasible
    with pytest.raises(ValueError,match="tương thích"):
        load_compatible(tmp_path/"best_model.zip",replace(cfg.env_config(),k=3))
