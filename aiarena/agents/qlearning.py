# Ai-Arena - attacker and defender AI agents battling on a simulated network
# Copyright (c) 2026 Riyadh Alotaibi (https://github.com/RiyadhAlotaibi)
# Licensed under the MIT License. See LICENSE in the project root.

"""Reinforcement learning agent (tabular Q-learning over abstract features).

The state and the actions are compressed into small feature tuples, so what the agent
learns on one network carries over to hosts it has never seen with the same shape.
"""

from __future__ import annotations

import json
from pathlib import Path

from aiarena.agents.base import Agent
from aiarena.env import ATTACKER, NONE, ROOT, USER, Action, Arena

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"


def _bucket(value: float, edges: tuple[float, ...]) -> int:
    return sum(value >= edge for edge in edges)


def attacker_state(arena: Arena) -> tuple:
    privs = arena.footholds.values()
    return (
        min(len(arena.footholds), 3),
        int(ROOT in privs),
        int(bool(arena.creds - set(arena.footholds))),
        int(arena.crown in arena.discovered),
        arena.footholds.get(arena.crown, NONE),
        _bucket(arena.exfil, (0.25, 0.75)),
        int(bool(arena.isolated)),
    )


def attacker_action(arena: Arena, a: Action) -> tuple:
    if not a.target:
        return (a.kind,)
    host = arena.hosts[a.target]
    zone = "crown" if host.crown else host.zone
    if a.kind == "exploit":
        vuln = arena.scenario.vulns[a.vuln]
        return (a.kind, zone, _bucket(vuln.chance, (0.4, 0.55)), _bucket(vuln.noise, (0.4, 0.6)), vuln.grants)
    if a.kind == "dump_creds":
        return (a.kind, zone, int(any(arena.hosts[t].crown or arena.hosts[t].zone == "crown" for t in host.creds_for)))
    return (a.kind, zone)


def defender_state(arena: Arena) -> tuple:
    live = [h for h in arena.hosts if h not in arena.isolated]
    top = max((arena.suspicion[h] for h in live), default=0.0)
    return (
        _bucket(top, (0.5, 1.0, 2.0)),
        int(any(h not in arena.isolated for h in arena.confirmed)),
        min(len(arena.isolated), 2),
        int(arena.rotate_needed),
        int(any(arena.patchable_vulns(h.name) for h in arena.scenario.hosts if h.entry)),
        int(arena.crown in arena.monitored),
    )


def defender_action(arena: Arena, a: Action) -> tuple:
    if not a.target:
        return (a.kind,)
    host = arena.hosts[a.target]
    zone = "crown" if host.crown else host.zone
    if a.kind == "patch":
        vuln = arena.scenario.vulns[a.vuln]
        return (a.kind, zone, int(host.entry), _bucket(vuln.chance, (0.4, 0.55)), vuln.grants,
                int(a.target in arena.isolated))
    if a.kind == "restore":
        return (a.kind, int(bool(arena.patchable_vulns(a.target))), min(arena.tick - arena.isolated[a.target], 3))
    return (a.kind, zone, _bucket(arena.suspicion[a.target], (0.5, 1.0, 2.0)), int(a.target in arena.confirmed))


class QLearningAgent(Agent):
    name = "q"

    def __init__(self, side: str, seed: int | None = None, epsilon: float = 0.02,
                 alpha: float = 0.15, gamma: float = 0.95) -> None:
        super().__init__(side, seed)
        self.q: dict[str, float] = {}
        self.epsilon, self.alpha, self.gamma = epsilon, alpha, gamma
        self.episodes = 0
        self._state = self._action = None
        self._features = (attacker_state, attacker_action) if side == ATTACKER else (defender_state, defender_action)

    def _key(self, state: tuple, action_features: tuple) -> str:
        return repr((state, action_features))

    def value(self, arena: Arena, state: tuple, a: Action) -> float:
        return self.q.get(self._key(state, self._features[1](arena, a)), 0.0)

    def choose(self, arena: Arena, actions: list[Action]) -> Action:
        state = self._features[0](arena)
        if self.rng.random() < self.epsilon:
            choice = self.rng.choice(actions)
            self.last_reason = "exploring"
        else:
            scored = [(self.value(arena, state, a) + self.rng.random() * 1e-6, a) for a in actions]
            best_value, choice = max(scored, key=lambda pair: pair[0])
            self.last_reason = f"learned value {best_value:.1f}"
        self._state, self._action = state, self._features[1](arena, choice)
        return choice

    def _update(self, reward: float, future: float) -> None:
        if self._state is None:
            return
        key = self._key(self._state, self._action)
        old = self.q.get(key, 0.0)
        self.q[key] = old + self.alpha * (reward + self.gamma * future - old)

    def learn(self, arena: Arena, reward: float) -> None:
        state = self._features[0](arena)
        actions = arena.legal_actions(self.side)
        future = max((self.value(arena, state, a) for a in actions), default=0.0)
        self._update(reward, future)

    def finish(self, arena: Arena, reward: float) -> None:
        self._update(reward, 0.0)
        self._state = self._action = None
        self.episodes += 1

    # ------------------------------------------------------------ persistence
    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"side": self.side, "episodes": self.episodes, "q": {k: round(v, 4) for k, v in self.q.items()}}
        path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")

    @classmethod
    def load(cls, path: Path, side: str, seed: int | None = None, epsilon: float = 0.0) -> "QLearningAgent":
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["side"] != side:
            raise ValueError(f"{path} holds a {data['side']} model, not {side}")
        agent = cls(side, seed, epsilon=epsilon)
        agent.q = data["q"]
        agent.episodes = data["episodes"]
        return agent


def model_path(side: str) -> Path:
    return MODEL_DIR / f"{side}.json"


__all__ = ["QLearningAgent", "model_path", "USER"]
