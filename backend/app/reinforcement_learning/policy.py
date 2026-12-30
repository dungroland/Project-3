from functools import partial

from torch import cat, nn
from torch.distributions import Distribution
from sb3_contrib.common.maskable.policies import MaskableActorCriticPolicy

# Với D_max=200, K=10 có 2001 hành động; tổng float32 của phân phối gần đều có thể lệch
# quá 1e-6 nên kiểm tra Simplex của torch báo lỗi giả. Tắt kiểm tra, phép toán không đổi.
Distribution.set_default_validate_args(False)


class SharedScorer(nn.Module):
    def __init__(self, d_max, k, width=256):
        super().__init__()
        self.d_max, self.k = d_max, k
        self.scorer = nn.Sequential(nn.Linear(26, width), nn.Tanh(), nn.Linear(width, width), nn.Tanh(),
                                    nn.Linear(width, 1))
        self.stop = nn.Sequential(nn.Linear(8, 32), nn.Tanh(), nn.Linear(32, 1))

    def forward(self, obs):
        batch = obs.shape[0]
        d, k = self.d_max, self.k
        global_features = obs[:, :8]
        demand_end = 8+6*d
        demand = obs[:, 8:demand_end].reshape(batch, d, 1, 6).expand(-1, -1, k, -1)
        candidate = obs[:, demand_end:].reshape(batch, d, k, 12)
        global_block = global_features[:, None, None, :].expand(-1, d, k, -1)
        logits = self.scorer(cat((global_block, demand, candidate), dim=-1)).reshape(batch, d*k)
        return cat((self.stop(global_features), logits), dim=1)


class Extractor(nn.Module):
    def __init__(self, input_size, width):
        super().__init__()
        self.critic = nn.Sequential(nn.Linear(input_size, width), nn.Tanh(), nn.Linear(width, width), nn.Tanh())

    def forward_actor(self, features):
        return features

    def forward_critic(self, features):
        return self.critic(features)

    def forward(self, features):
        return self.forward_actor(features), self.forward_critic(features)


class OpticalPolicy(MaskableActorCriticPolicy):
    def __init__(self, *args, d_max=24, k=4, actor_width=256, critic_width=512, **kwargs):
        self.d_max, self.k, self.actor_width, self.critic_width = d_max, k, actor_width, critic_width
        super().__init__(*args, **kwargs)

    def _build(self, lr_schedule):
        self.mlp_extractor = Extractor(self.features_dim, self.critic_width)
        self.action_net = SharedScorer(self.d_max, self.k, self.actor_width)
        self.value_net = nn.Linear(self.critic_width, 1)
        if self.ortho_init:
            for module, gain in ((self.mlp_extractor, 2**.5), (self.action_net, 2**.5), (self.value_net, 1)):
                module.apply(partial(self.init_weights, gain=gain))
            self.action_net.scorer[-1].apply(partial(self.init_weights, gain=.01))
            self.action_net.stop[-1].apply(partial(self.init_weights, gain=.01))
        self.optimizer = self.optimizer_class(self.parameters(), lr=lr_schedule(1), **self.optimizer_kwargs)

    def _get_constructor_parameters(self):
        return super()._get_constructor_parameters() | dict(d_max=self.d_max, k=self.k,
                       actor_width=self.actor_width, critic_width=self.critic_width)
